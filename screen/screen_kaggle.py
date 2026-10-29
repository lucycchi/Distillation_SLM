# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic", "textstat", "sqlglot", "httpx", "pyarrow"]
# ///
"""Tenth screen: two Kaggle classification tasks whose labels come from people's judgment, not a rule table.

  rules   Jigsaw Agile Community Rules (2025): does a Reddit comment break the subreddit rule shown? Each row carries
          two violating and two non-violating example comments picked by the competition. Label yes/no from
          moderators. 30 cases: 15 per rule (advertising, legal advice), labels balanced.
  essay   Learning Agency Lab Automated Essay Scoring 2.0: holistic score 1-6 for a student persuasive essay, from
          trained human raters. 30 cases, 5 per score, so every level is tested (real data is mostly 2-4).

Three prompts per task, as the prompt-ceiling ablation needs: zero-shot (task and output line only), few-shot (the
row's own examples for rules; one anchor essay per score for essays) and structured (few-shot plus guidance, a
step-by-step procedure and a silent self-check). Code grades exact match on the last "Violation: Yes/No" or
"Score: N" line.

Data: public Hugging Face copies of the Kaggle training sets, kept out of git in screen/data/ (download commands
below). Case sampling and anchor essays use a fixed seed; anchors are never test cases.

  mkdir -p screen/data/jigsaw-rules screen/data/aes2
  curl -sL -o screen/data/jigsaw-rules/train.csv \
    https://huggingface.co/datasets/phucthaiv02/Jigsaw-Agile-Community-Rules-Classification/resolve/main/train.csv
  curl -sL -o screen/data/aes2/train.csv \
    https://huggingface.co/datasets/jatinmehra/Automated-Essay-Scoring-2.0/resolve/main/train.csv

  mkdir -p screen/data/op-spam && curl -sL -o screen/data/op-spam/op_spam_v1.4.zip https://myleott.com/op_spam_v1.4.zip \
    && (cd screen/data/op-spam && unzip -q op_spam_v1.4.zip)

  uv run screen/screen_kaggle.py --model claude-opus-5-5 --workers 10 --out screen/results/kaggle-opus
  uv run screen/screen_kaggle.py --analyze screen/results/kaggle-opus/<file>.jsonl
  uv run screen/screen_kaggle.py --codex --model gpt-6-sol --only essay-zero,essay-few,essay-struct --out screen/results/kaggle-gptsol
  uv run screen/screen_kaggle.py --backend openrouter --model google/gemini-3.8-flash --out screen/results/kaggle-flash
  uv run screen/screen_kaggle.py --self-test
"""

import csv
import html
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import screen

DATA = Path(__file__).parent / "data"
SEED = 7
csv.field_size_limit(10**9)

# --------------------------------------------------------------------------
# Community rules
# --------------------------------------------------------------------------

RULES_ZERO = """You are a Reddit moderator. You will see a subreddit, one of its rules, and a comment. Decide whether the \
comment violates that rule.

End your reply with exactly one line: "Violation: Yes" or "Violation: No"."""

RULES_FEW = """You are a Reddit moderator. You will see a subreddit, one of its rules, and a comment. Decide whether the \
comment violates that rule. You also get four earlier comments the moderators judged under the same rule: two that \
violated it and two that did not.

End your reply with exactly one line: "Violation: Yes" or "Violation: No"."""

RULES_STRUCT = """You are a Reddit moderator. You will see a subreddit, one of its rules, and a comment. Decide whether the \
comment violates that rule, the way this site's moderators actually apply it. You also get four earlier comments the \
moderators judged under the same rule: two that violated it and two that did not.

How the moderators apply rules:
- They judge what the comment does, not its topic. A comment about a legal subject is not legal advice unless it \
tells someone what to do about their legal situation or asks for that; a comment that mentions a product is not \
advertising unless it promotes, sells or links to something for gain.
- The example comments show where they draw the line. When your own reading of the rule and the examples disagree, \
follow the examples.
- The subreddit matters only as context; the rule applies the same way everywhere.

Procedure:
1. Say in one sentence what the comment does.
2. Compare it with each violating and each non-violating example: which is it closest to, and why?
3. Decide.

Before answering, silently check: am I reacting to the topic or tone instead of what the comment does? Would the \
moderators who labelled the examples put this comment on the same side I am about to choose?

End your reply with exactly one line: "Violation: Yes" or "Violation: No"."""

RULES_USER = "Subreddit: r/{subreddit}\nRule: {rule}\n\nComment:\n{body}"
RULES_EXAMPLES = """

Earlier comments that violated this rule:
1. {positive_example_1}
2. {positive_example_2}

Earlier comments that did not violate it:
1. {negative_example_1}
2. {negative_example_2}"""

VIOLATION_RE = re.compile(r"Violation\W*\s*(Yes|No)\b", re.I)


def load_rules():
    return list(csv.DictReader(open(DATA / "jigsaw-rules" / "train.csv")))


def rules_cases():
    rows = load_rules()
    rng = random.Random(SEED)
    picked = []
    for rule in sorted({r["rule"] for r in rows}):
        for label, k in (("1", 8), ("0", 7)) if rule.startswith("No Adv") else (("1", 7), ("0", 8)):
            pool = [r for r in rows if r["rule"] == rule and r["rule_violation"] == label]
            picked += rng.sample(pool, k)
    return picked


def rules_scenarios(with_examples):
    def gen():
        for r in rules_cases():
            text = RULES_USER.format(**r) + (RULES_EXAMPLES.format(**r) if with_examples else "")
            yield {"id": f"rules-{r['row_id']}", "case": r["row_id"], "task": "rules",
                   "rule": r["rule"].split(":")[0], "label": "Yes" if r["rule_violation"] == "1" else "No",
                   "turns": [text]}
    return gen


def check_rules(sc, reply):
    found = VIOLATION_RE.findall(reply or "")
    if not found:
        return False, "no 'Violation: Yes/No' line"
    got = found[-1].capitalize()
    return got == sc["label"], f"said {got}, truth {sc['label']}"


# --------------------------------------------------------------------------
# Essay scores
# --------------------------------------------------------------------------

ESSAY_ZERO = """You score student essays. The essays were written by US students in grades 6-12 in response to a \
persuasive or source-based writing prompt. Give the essay a holistic score from 1 (lowest) to 6 (highest) on the \
standard 6-point holistic scale for such essays.

End your reply with exactly one line: "Score: N" where N is 1, 2, 3, 4, 5 or 6."""

ESSAY_FEW = ESSAY_ZERO.replace("\n\nEnd your reply", """ Below are six anchor essays scored by trained raters, one at \
each score.

{anchors}

End your reply""")

ESSAY_RUBRIC = """Holistic scale (paraphrase of the rubric the raters used):
6  Clear and consistent mastery, with few minor errors. Insightful point of view with outstanding critical thinking; \
clearly appropriate examples and evidence; well organized and focused with smooth progression; skillful, varied \
vocabulary and sentence structure; virtually free of errors in grammar, usage and mechanics.
5  Reasonably consistent mastery, with occasional lapses. Effective point of view with strong critical thinking; \
generally appropriate evidence; well organized; appropriate vocabulary and variety; generally free of errors.
4  Adequate mastery, with lapses in quality. Competent point of view with adequate critical thinking; adequate \
evidence; generally organized and focused with some coherence; generally adequate but inconsistent language; some \
errors.
3  Developing mastery, with one or more weaknesses. A point of view with some critical thinking but inconsistent; \
inadequate evidence; limited organization or focus, lapses in coherence; weak or inappropriate vocabulary; little \
sentence variety; an accumulation of errors.
2  Little mastery, seriously flawed. Vague or seriously limited point of view, weak critical thinking; little or \
inappropriate evidence; poorly organized or unfocused; very limited vocabulary; frequent problems in sentence \
structure; errors serious enough to obscure meaning.
1  Very little or no mastery, severely flawed. No viable point of view, or little or no evidence; disorganized or \
unfocused, disjointed or incoherent; fundamental errors in vocabulary and sentence structure; pervasive errors that \
interfere with meaning."""

ESSAY_STRUCT = ESSAY_FEW.replace("\n\nEnd your reply", """

""" + ESSAY_RUBRIC + """

How the raters work:
- They score the whole essay at once, weighing ideas and evidence first, then organization, then language and \
mechanics. Spelling errors from a young writer lower the score less than weak reasoning does.
- Length is not quality, but an essay too short to develop a position rarely scores above 2.
- Most essays score 2, 3 or 4; a 5 is clearly strong, and a 6 is rare.

Procedure:
1. Name the anchor essay this one is closest to and say why, in two or three sentences.
2. Check that choice against the rubric line for that score and the lines above and below it.
3. Decide.

Before answering, silently check: am I rewarding length or polish over reasoning? Would a trained rater who scored \
the anchors put this essay at the score I chose rather than one point higher or lower?

End your reply""")

# Calibration facts measured on the training essays (not the 30 test essays): median word count by score and the
# score distribution. Written to test whether telling the model how the raters calibrate closes the gap.
ESSAY_CALIB = ESSAY_FEW.replace("\n\nEnd your reply", """

How these raters calibrate (measured on about 17,000 of their scored essays):
- They score against what a grade 6-12 student can be expected to write, not against an adult standard. A long, \
complete, organized essay with plenty of relevant evidence from the source earns a 5 or 6 even when its analysis is \
formulaic, it leans on quotations, or it misreads a detail.
- Development and length go together strongly. Median length by score: 1 = 234 words, 2 = 235, 3 = 337, 4 = 459, \
5 = 610, 6 = 758. An essay of 700+ words that stays on topic is usually a 5 or 6; under 250 words is usually a 1 or 2.
- An essay mostly copied from the source text, or one that never takes up the prompt, is a 1 even if it is long or \
tidy.
- Share of essays at each score: 1 = 7%, 2 = 27%, 3 = 36%, 4 = 23%, 5 = 6%, 6 = 1%. Every score occurs; do not avoid \
the ends of the scale when an essay belongs there.

Procedure: estimate the length band, adjust for development, copying and control of language, then compare with \
the nearest anchors.

End your reply""")

ESSAY_USER = "Essay:\n\n{full_text}"
SCORE_RE = re.compile(r"Score\W*\s*([1-6])\b", re.I)


def load_essays():
    return list(csv.DictReader(open(DATA / "aes2" / "train.csv")))


def essay_split():
    """Five test essays per score, and one anchor per score drawn from the remaining essays (200-450 words)."""
    rows = load_essays()
    rng = random.Random(SEED)
    tests, anchors = [], {}
    for s in "123456":
        pool = [r for r in rows if r["score"] == s]
        rng.shuffle(pool)
        tests += pool[:5]
        rest = [r for r in pool[5:] if 200 <= len(r["full_text"].split()) <= 450] or pool[5:]
        anchors[s] = rest[0]
    return tests, anchors


def anchors_block(anchors):
    return "\n\n".join(f"--- Anchor essay, score {s} ---\n{anchors[s]['full_text'].strip()}" for s in "123456")


def essay_scenarios():
    tests, _ = essay_split()
    for r in tests:
        yield {"id": f"essay-{r['essay_id']}", "case": r["essay_id"], "task": "essay", "label": r["score"],
               "turns": [ESSAY_USER.format(full_text=r["full_text"].strip())]}


def check_essay(sc, reply):
    found = SCORE_RE.findall(reply or "")
    if not found:
        return False, "no 'Score: N' line"
    got = found[-1]
    return got == sc["label"], f"said {got}, truth {sc['label']}"


_, ANCHORS = essay_split() if (DATA / "aes2" / "train.csv").exists() else (None, None)
ANCHOR_TEXT = anchors_block(ANCHORS) if ANCHORS else "(anchors missing: download the data)"

# --------------------------------------------------------------------------
# Stack Overflow question quality
# --------------------------------------------------------------------------

SO_CLASSES = {"HQ": "high quality: score above 30 and never edited",
              "LQ_EDIT": "low quality, kept open: negative score, edited by the community, never closed",
              "LQ_CLOSE": "low quality, closed: closed by the community without a single edit"}
SO_DEFS = "\n".join(f"- {k}: {v}" for k, v in SO_CLASSES.items())

SO_ZERO = f"""You will see a Stack Overflow question posted between 2016 and 2020. Predict what happened to it on the \
site. The three outcomes:
{SO_DEFS}

End your reply with exactly one line: "Class: HQ", "Class: LQ_EDIT" or "Class: LQ_CLOSE"."""

SO_FEW = SO_ZERO.replace("\n\nEnd your reply", """

Two earlier questions with each outcome:

{examples}

End your reply""")

SO_STRUCT = SO_FEW.replace("\n\nEnd your reply", """

What tends to separate the outcomes:
- HQ questions are specific and reproducible, about a problem many developers hit, with the code, error and what \
was tried. They tend to be about popular, newer frameworks and often read like a question others will search for.
- LQ_CLOSE questions are ones the community closes: asking for recommendations or opinions, too broad, unclear, \
missing the code needed to reproduce, homework dumps, or duplicates of common questions.
- LQ_EDIT questions are answerable but poorly received, so editors fix them instead of closing them: messy \
formatting, poor English, a code dump with a vague "it doesn't work", or a beginner question with a clear ask.
- All questions below were converted to the same plain format, so ignore formatting and judge content.

Procedure:
1. Say in one sentence what the question asks and whether a stranger could answer it as written.
2. Say which examples it most resembles and why.
3. Decide.

Before answering, silently check: am I judging how polished the text looks instead of how the community would \
react to what it asks? Would an experienced Stack Overflow user agree with my pick?

End your reply""")

SO_USER = "Title: {title}\nTags: {tags}\n\nQuestion:\n{body}"
SO_RE = re.compile(r"Class\W*\s*(HQ|LQ_EDIT|LQ_CLOSE)\b", re.I)
HTML_RE = re.compile(r"</(p|pre|code|ul|ol|li|blockquote|h\d)>")


def so_text(body):
    """One plain format for both raw markdown and rendered HTML bodies, so formatting can't give away the class."""
    body = body.replace("\r", "")
    if HTML_RE.search(body):
        body = re.sub(r"<pre[^>]*>\s*<code>(.*?)</code>\s*</pre>",
                      lambda m: "\n```\n" + m.group(1).strip("\n") + "\n```\n", body, flags=re.S)
        body = re.sub(r"<code>(.*?)</code>", r"`\1`", body, flags=re.S)
        body = re.sub(r'<a [^>]*href="([^"]*)"[^>]*>(.*?)</a>', r"\2 (\1)", body, flags=re.S)
        body = re.sub(r"<li>", "- ", body)
        body = html.unescape(re.sub(r"<[^>]+>", "", body))
    else:
        body = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", body)
        out, code, blank = [], [], 0
        for line in body.split("\n") + [""]:
            if line.startswith(("    ", "\t")):
                code += [""] * blank + [line[4:] if line.startswith("    ") else line[1:]]
                blank = 0
            elif not line.strip() and code:
                blank += 1
            else:
                if code:
                    out += ["```"] + code + ["```", ""]
                    code, blank = [], 0
                out.append(line)
        body = "\n".join(out)
    body = re.sub(r"[ \t]+\n", "\n", body)
    return re.sub(r"\n{3,}", "\n\n", body).strip()


def so_row(r):
    return {"title": r["Title"], "tags": " ".join(re.findall(r"<([^>]+)>", r["Tags"])), "body": so_text(r["Body"]),
            "label": r["Y"], "id": r["Id"]}


def so_split():
    rng = random.Random(SEED)
    load = lambda name: [so_row(r) for r in csv.DictReader(open(DATA / "so-quality" / name))]
    valid, train = load("valid.csv"), load("train.csv")
    tests, examples = [], []
    for c in SO_CLASSES:
        tests += rng.sample([r for r in valid if r["label"] == c and len(r["body"].split()) <= 300], 10)
        examples += rng.sample([r for r in train if r["label"] == c and len(r["body"].split()) <= 120], 2)
    return tests, examples


def so_examples_block(examples):
    return "\n\n".join(f"--- Example ({r['label']}) ---\n" + SO_USER.format(**r) for r in examples)


def so_scenarios():
    tests, _ = so_split()
    for r in tests:
        yield {"id": f"so-{r['id']}", "case": r["id"], "task": "so", "label": r["label"],
               "turns": [SO_USER.format(**r)]}


def check_so(sc, reply):
    found = SO_RE.findall(reply or "")
    if not found:
        return False, "no 'Class: X' line"
    got = found[-1].upper()
    return got == sc["label"], f"said {got}, truth {sc['label']}"


# --------------------------------------------------------------------------
# Quora duplicate questions
# --------------------------------------------------------------------------

QQP_ZERO = """You will see two questions posted on Quora. Decide whether Quora would mark them as duplicates, meaning \
they ask the same thing so one set of answers serves both.

End your reply with exactly one line: "Duplicate: Yes" or "Duplicate: No"."""

QQP_FEW = QQP_ZERO.replace("\n\nEnd your reply", """ Below are earlier pairs labelled by Quora.

{examples}

End your reply""")

QQP_STRUCT = QQP_FEW.replace("\n\nEnd your reply", """

How Quora draws the line:
- Duplicates share the same underlying intent, even with different wording, word order or level of detail. \
"How do I lose weight fast?" and "What is the quickest way to lose weight?" are duplicates.
- They are not duplicates when a detail changes what a good answer says: a different person, place, product, \
time, number or comparison, or one question being a narrower case of the other.
- Shared topic is not enough.

Procedure:
1. Restate what each question is really asking in a few words.
2. Name any detail that would change the answer.
3. Decide.

Before answering, silently check: am I matching on shared words instead of on what a good answer would contain? \
Would one answer, written for the first question, fully satisfy the person who asked the second?

End your reply""")

QQP_USER = "Question 1: {question1}\nQuestion 2: {question2}"
DUP_RE = re.compile(r"Duplicate\W*\s*(Yes|No)\b", re.I)


def qqp_split():
    rows = [r["row"] for l in open(DATA / "quora" / "validation_rows.jsonl") if l.strip()
            for r in json.loads(l)["rows"]]
    rng = random.Random(SEED)
    rng.shuffle(rows)
    tests = [r for r in rows if r["label"] == 1][:15] + [r for r in rows if r["label"] == 0][:15]
    examples = [r for r in rows if r["label"] == 1][15:19] + [r for r in rows if r["label"] == 0][15:19]
    rng.shuffle(examples)
    return tests, examples


def qqp_examples_block(examples):
    return "\n\n".join(QQP_USER.format(**r) + f"\nDuplicate: {'Yes' if r['label'] else 'No'}" for r in examples)


def qqp_scenarios():
    tests, _ = qqp_split()
    for r in tests:
        yield {"id": f"qqp-{r['idx']}", "case": str(r["idx"]), "task": "qqp", "label": "Yes" if r["label"] else "No",
               "turns": [QQP_USER.format(**r)]}


def check_qqp(sc, reply):
    found = DUP_RE.findall(reply or "")
    if not found:
        return False, "no 'Duplicate: Yes/No' line"
    got = found[-1].capitalize()
    return got == sc["label"], f"said {got}, truth {sc['label']}"


# --------------------------------------------------------------------------
# Fake hotel reviews (Ott et al. deceptive opinion spam corpus, v1.4)
# --------------------------------------------------------------------------

REVIEW_ZERO = """You will see a review of a Chicago hotel. It is either real (posted on a review site by a guest) or \
fake (written to order by someone who never stayed there, asked to make it sound genuine).

End your reply with exactly one line: "Review: Real" or "Review: Fake"."""

REVIEW_FEW = REVIEW_ZERO.replace("\n\nEnd your reply", """ Below are labelled reviews of other Chicago hotels from \
the same collection.

{examples}

End your reply""")

REVIEW_STRUCT = REVIEW_FEW.replace("\n\nEnd your reply", """

Cues that research on this collection found (each is only a tendency, not proof):
- Fake reviews talk more about the writer and the trip than the hotel: more "I", "my", "me"; who they came with \
("my husband", "my family"); why they came ("business trip", "vacation", "anniversary").
- Fake reviews repeat the hotel's full name and "Chicago", and use more superlatives, exclamation and emotion words \
("amazing", "luxurious", "disappointed", "never again").
- Fake reviews are vague about the building: few concrete spatial details.
- Real reviews have concrete, checkable specifics: the floor, the view of a named street or landmark, the bathroom, \
bed, elevator, price paid, parking, walking distance; and often mixed feelings or small complaints in a positive \
review, or a small positive in a negative one.
- Real reviews use more nouns and specifics; fake ones more verbs, adverbs and general praise or blame.

Procedure:
1. List the cues for real and for fake that this review shows.
2. Weigh them; one cue is not enough.
3. Decide.

Before answering, silently check: am I judging how well written or how believable the story sounds, instead of the \
cues above? Real guests write badly and fake writers write well.

End your reply""")

REVIEW_RE = re.compile(r"Review\W*\s*(Real|Fake)\b", re.I)
OPSPAM = DATA / "op-spam" / "op_spam_v1.4"


def load_reviews():
    rows = []
    for p in sorted(OPSPAM.rglob("*.txt")):
        rows.append({"id": f"{p.parent.parent.name.split('_')[0][:1]}-{p.stem}", "fold": int(p.parent.name[-1]),
                     "polarity": "positive" if "positive" in str(p) else "negative",
                     "label": "Fake" if "deceptive" in str(p) else "Real", "text": p.read_text().strip()})
    return rows


def review_split():
    """Tests from folds 1-4, examples from fold 5. The corpus folds are split by hotel, so no example shares a hotel
    with a test review. 30 tests: 15 fake and 15 real, mixed across positive and negative reviews."""
    rows = load_reviews()
    rng = random.Random(SEED)
    tests, examples = [], []
    for pol, lab, k in (("positive", "Fake", 8), ("positive", "Real", 7), ("negative", "Fake", 7),
                        ("negative", "Real", 8)):
        tests += rng.sample([r for r in rows if r["fold"] < 5 and r["polarity"] == pol and r["label"] == lab], k)
        examples += rng.sample([r for r in rows if r["fold"] == 5 and r["polarity"] == pol and r["label"] == lab], 2)
    rng.shuffle(examples)
    return tests, examples


def review_examples_block(examples):
    return "\n\n".join(f"--- Example ({r['label']}) ---\n{r['text']}" for r in examples)


def review_scenarios():
    tests, _ = review_split()
    for r in tests:
        yield {"id": f"review-{r['id']}", "case": r["id"], "task": "review", "label": r["label"],
               "polarity": r["polarity"], "turns": [f"Review:\n\n{r['text']}"]}


def check_review(sc, reply):
    found = REVIEW_RE.findall(reply or "")
    if not found:
        return False, "no 'Review: Real/Fake' line"
    got = found[-1].capitalize()
    return got == sc["label"], f"said {got}, truth {sc['label']}"


REVIEW_EXAMPLES = review_examples_block(review_split()[1]) if OPSPAM.exists() else "(missing data)"

# --------------------------------------------------------------------------
# Mercari listing price band
# --------------------------------------------------------------------------

BANDS = [(0, 10), (10, 20), (20, 40), (40, 80), (80, 160), (160, 10**9)]
BAND_TEXT = "\n".join(f"{i + 1} = " + (f"${lo}-{hi - 1}" if hi < 10**9 else f"${lo} or more") if lo else
                      f"{i + 1} = under ${hi}" for i, (lo, hi) in enumerate(BANDS))
CONDITION = {1: "new", 2: "like new", 3: "good", 4: "fair", 5: "poor"}
MERCARI = DATA / "mercari" / "data.parquet"

PRICE_ZERO = f"""You will see a listing from Mercari, a US resale marketplace (listings from 2018). Predict the price \
the seller listed it at, as one of these bands:
{BAND_TEXT}

End your reply with exactly one line: "Band: N" where N is 1-6."""

PRICE_FEW = PRICE_ZERO.replace("\n\nEnd your reply", """

Earlier listings with their band:

{examples}

End your reply""")

PRICE_STRUCT = PRICE_FEW.replace("\n\nEnd your reply", """

What prices on this marketplace look like (measured on about 100,000 other listings):
{facts}

Procedure:
1. Identify the item, brand, condition and anything that changes value (bundle size, "new with tags", authenticity, \
damage, missing parts).
2. Start from the typical price for the category and brand above, then adjust.
3. Decide the band.

Before answering, silently check: am I pricing what this would cost new in a store, instead of what people ask for \
it second-hand on this site? Most listings are cheap: half are under $18.

End your reply""")

PRICE_RE = re.compile(r"Band\W*\s*([1-6])\b", re.I)


def band(price):
    return next(i + 1 for i, (lo, hi) in enumerate(BANDS) if lo <= price < hi)


def load_listings():
    import math

    import pyarrow.parquet as pq

    rows = pq.read_table(MERCARI).to_pylist()
    for i, r in enumerate(rows):
        r["id"], r["price"] = str(i), round(math.exp(r["log_price"]))
        r["band"] = band(r["price"])
    return rows


def listing_text(r):
    return (f"Title: {r['name']}\nCategory: {r['category_name'] or 'none'}\nBrand: {r['brand_name'] or 'none'}\n"
            f"Condition: {CONDITION.get(r['item_condition_id'], '?')}\n"
            f"Shipping: {'paid by seller' if r['shipping'] else 'paid by buyer'}\n"
            f"Description: {r['item_description'] or 'none'}")


def price_split():
    """Five test listings per band, two examples per band, and price facts from all other listings."""
    rows = load_listings()
    rng = random.Random(SEED)
    tests, examples = [], []
    for b in range(1, 7):
        pool = [r for r in rows if r["band"] == b and len((r["item_description"] or "").split()) <= 200]
        picked = rng.sample(pool, 7)
        tests += picked[:5]
        examples += picked[5:]
    rng.shuffle(examples)
    held = {r["id"] for r in tests + examples}
    return tests, examples, [r for r in rows if r["id"] not in held]


def price_facts(rows):
    from statistics import median

    def med(key, min_n):
        groups = defaultdict(list)
        for r in rows:
            if r[key]:
                groups[r[key]].append(r["price"])
        top = sorted(((k, v) for k, v in groups.items() if len(v) >= min_n), key=lambda kv: -len(kv[1]))
        return top

    share = Counter(r["band"] for r in rows)
    lines = ["- Share of listings in each band: " +
             ", ".join(f"{b} = {share[b] / len(rows):.0%}" for b in range(1, 7)),
             "- Median price by top-level category: " +
             ", ".join(f"{k} ${median(v):.0f}" for k, v in med("cat1", 1)),
             "- Median price for the 40 most common brands: " +
             ", ".join(f"{k} ${median(v):.0f}" for k, v in med("brand_name", 1)[:40]),
             "- Median price by condition: " + ", ".join(
                 f"{CONDITION[c]} ${median([r['price'] for r in rows if r['item_condition_id'] == c]):.0f}"
                 for c in range(1, 6)),
             "- Median when the seller pays shipping: $" +
             f"{median([r['price'] for r in rows if r['shipping']]):.0f}; when the buyer pays: $"
             f"{median([r['price'] for r in rows if not r['shipping']]):.0f}"]
    return "\n".join(lines)


def price_scenarios():
    tests, _, _ = price_split()
    for r in tests:
        yield {"id": f"price-{r['id']}", "case": r["id"], "task": "price", "label": str(r["band"]),
               "price": r["price"], "turns": [listing_text(r)]}


def check_price(sc, reply):
    found = PRICE_RE.findall(reply or "")
    if not found:
        return False, "no 'Band: N' line"
    got = found[-1]
    return got == sc["label"], f"said {got}, truth {sc['label']} (${sc['price']})"


# --------------------------------------------------------------------------
# Upworthy headline A/B tests
# --------------------------------------------------------------------------

UPWORTHY = DATA / "upworthy" / "exploratory.csv"

HEAD_ZERO = """Upworthy, a viral news site, A/B tested headlines on real readers in 2013-2015: each reader saw one \
headline for the same story, with the same image and teaser, and the site counted clicks. You will see two \
headlines from one test. One got a clearly higher click rate (the difference is statistically significant). Which?

End your reply with exactly one line: "Winner: A" or "Winner: B"."""

HEAD_FEW = HEAD_ZERO.replace("\n\nEnd your reply", """

Earlier tests, with the winner:

{examples}

End your reply""")

HEAD_STRUCT = HEAD_FEW.replace("\n\nEnd your reply", """

What is known about which Upworthy headlines won (from research on this archive and from about 1,500 other decisive \
tests):
- Negative words raise clicks: each extra negative word increased the click rate (Robertson et al., Nature Human \
Behaviour, 2023).
- The winner was the longer headline in 59% of decisive pairs, contained a number in 63% of pairs where only one \
did, and was the one WITHOUT a question mark in 70% of pairs where only one had one.
- Concrete, specific stakes ("A 5-Year-Old Decided To Help Solve A Problem") tend to beat vague teasers ("It's One \
Of The Biggest Problems We're Facing"), but a curiosity gap often beats giving the point away.
- Winners often differ by small wording changes; read both carefully.

Procedure:
1. Say what each headline promises the reader and how specific it is.
2. Check the cues above for each.
3. Decide.

Before answering, silently check: am I picking the headline I find better written or more respectable, instead of \
the one a 2014 social media reader would click?

End your reply""")

HEAD_RE = re.compile(r"Winner\W*\s*(A|B)\b")


def headline_pairs():
    """Pairs of arms from one test that share image, teaser, lede and share text and differ only in headline, with at
    least 1,000 impressions each and |z| > 3.3 on click rate."""
    import math

    arms = list(csv.DictReader(open(UPWORTHY)))
    groups = defaultdict(list)
    for a in arms:
        groups[(a["clickability_test_id"], a["eyecatcher_id"], a["excerpt"], a["lede"], a["share_text"])].append(a)
    pairs = []
    for key, g in groups.items():
        seen, uniq = set(), []
        for a in g:
            if a["headline"] not in seen:
                seen.add(a["headline"])
                uniq.append(a)
        for i in range(len(uniq)):
            for j in range(i + 1, len(uniq)):
                a, b = uniq[i], uniq[j]
                n1, n2, c1, c2 = int(a["impressions"]), int(b["impressions"]), int(a["clicks"]), int(b["clicks"])
                if min(n1, n2) < 1000 or min(c1, c2) == 0:
                    continue
                p = (c1 + c2) / (n1 + n2)
                z = (c1 / n1 - c2 / n2) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
                if abs(z) > 3.3:
                    win, lose = (a, b) if z > 0 else (b, a)
                    pairs.append({"test": key[0], "win": win["headline"], "lose": lose["headline"],
                                  "ctr_win": c1 / n1 if z > 0 else c2 / n2, "ctr_lose": c2 / n2 if z > 0 else c1 / n1})
    return pairs


def headline_split():
    """30 test pairs from distinct tests (winner shown first in 15), 8 example pairs from other tests."""
    rng = random.Random(SEED)
    pairs = headline_pairs()
    by_test = defaultdict(list)
    for p in pairs:
        by_test[p["test"]].append(p)
    tests_ids = sorted(by_test)
    rng.shuffle(tests_ids)
    tests = [rng.choice(by_test[t]) for t in tests_ids[:30]]
    examples = [rng.choice(by_test[t]) for t in tests_ids[30:38]]
    for i, p in enumerate(tests + examples):
        p["winner"] = "A" if i % 2 == 0 else "B"
    rng.shuffle(tests)
    return tests, examples


def headline_text(p):
    a, b = (p["win"], p["lose"]) if p["winner"] == "A" else (p["lose"], p["win"])
    return f"A: {a}\nB: {b}"


def headline_scenarios():
    tests, _ = headline_split()
    for p in tests:
        yield {"id": f"head-{p['test']}", "case": p["test"], "task": "headline", "label": p["winner"],
               "ctr_ratio": round(p["ctr_win"] / p["ctr_lose"], 2), "turns": [headline_text(p)]}


def check_headline(sc, reply):
    found = HEAD_RE.findall(reply or "")
    if not found:
        return False, "no 'Winner: A/B' line"
    return found[-1] == sc["label"], f"said {found[-1]}, truth {sc['label']}"


def _price_prompts():
    if not MERCARI.exists():
        return "(missing data)", "(missing data)"
    _, examples, rest = price_split()
    return "\n\n".join(f"--- Example (Band: {r['band']}, ${r['price']}) ---\n{listing_text(r)}"
                       for r in examples), price_facts(rest)


PRICE_EXAMPLES, PRICE_FACTS = _price_prompts()
HEAD_EXAMPLES = ("\n\n".join(headline_text(p) + f"\nWinner: {p['winner']}" for p in headline_split()[1])
                 if UPWORTHY.exists() else "(missing data)")

SO_EXAMPLES = so_examples_block(so_split()[1]) if (DATA / "so-quality" / "valid.csv").exists() else "(missing data)"
QQP_EXAMPLES = (qqp_examples_block(qqp_split()[1]) if (DATA / "quora" / "validation_rows.jsonl").exists()
                else "(missing data)")


def _cand(name, system, scenarios, check):
    return dict(name=name, system=system, scenarios=scenarios, grader="code",
                grade_turn=lambda sc, i, hist, reply: check(sc, reply))


CANDIDATES = {
    "rules-zero": _cand("Community rule violation, zero-shot", RULES_ZERO, rules_scenarios(False), check_rules),
    "rules-few": _cand("Community rule violation, few-shot", RULES_FEW, rules_scenarios(True), check_rules),
    "rules-struct": _cand("Community rule violation, structured", RULES_STRUCT, rules_scenarios(True), check_rules),
    "essay-zero": _cand("Essay score 1-6, zero-shot", ESSAY_ZERO, essay_scenarios, check_essay),
    "essay-few": _cand("Essay score 1-6, few-shot", ESSAY_FEW.format(anchors=ANCHOR_TEXT), essay_scenarios,
                       check_essay),
    "essay-struct": _cand("Essay score 1-6, structured", ESSAY_STRUCT.format(anchors=ANCHOR_TEXT), essay_scenarios,
                          check_essay),
    "essay-calib": _cand("Essay score 1-6, calibration facts", ESSAY_CALIB.format(anchors=ANCHOR_TEXT), essay_scenarios,
                         check_essay),
    "review-zero": _cand("Fake hotel review, zero-shot", REVIEW_ZERO, review_scenarios, check_review),
    "review-few": _cand("Fake hotel review, few-shot", REVIEW_FEW.format(examples=REVIEW_EXAMPLES), review_scenarios,
                        check_review),
    "review-struct": _cand("Fake hotel review, structured", REVIEW_STRUCT.format(examples=REVIEW_EXAMPLES),
                           review_scenarios, check_review),
    "price-zero": _cand("Mercari price band, zero-shot", PRICE_ZERO, price_scenarios, check_price),
    "price-few": _cand("Mercari price band, few-shot", PRICE_FEW.format(examples=PRICE_EXAMPLES), price_scenarios,
                       check_price),
    "price-struct": _cand("Mercari price band, structured",
                          PRICE_STRUCT.format(examples=PRICE_EXAMPLES, facts=PRICE_FACTS), price_scenarios,
                          check_price),
    "head-zero": _cand("Upworthy headline winner, zero-shot", HEAD_ZERO, headline_scenarios, check_headline),
    "head-few": _cand("Upworthy headline winner, few-shot", HEAD_FEW.format(examples=HEAD_EXAMPLES),
                      headline_scenarios, check_headline),
    "head-struct": _cand("Upworthy headline winner, structured", HEAD_STRUCT.format(examples=HEAD_EXAMPLES),
                         headline_scenarios, check_headline),
    "so-zero": _cand("Stack Overflow question outcome, zero-shot", SO_ZERO, so_scenarios, check_so),
    "so-few": _cand("Stack Overflow question outcome, few-shot", SO_FEW.format(examples=SO_EXAMPLES), so_scenarios,
                    check_so),
    "so-struct": _cand("Stack Overflow question outcome, structured", SO_STRUCT.format(examples=SO_EXAMPLES),
                       so_scenarios, check_so),
    "qqp-zero": _cand("Quora duplicate questions, zero-shot", QQP_ZERO, qqp_scenarios, check_qqp),
    "qqp-few": _cand("Quora duplicate questions, few-shot", QQP_FEW.format(examples=QQP_EXAMPLES), qqp_scenarios,
                     check_qqp),
    "qqp-struct": _cand("Quora duplicate questions, structured", QQP_STRUCT.format(examples=QQP_EXAMPLES),
                        qqp_scenarios, check_qqp),
}


def qwk(pairs, k=6):
    """Quadratic weighted kappa between integer truth and prediction, both 1..k."""
    n = len(pairs)
    if n == 0:
        return float("nan")
    obs = Counter(pairs)
    ht, hp = Counter(t for t, _ in pairs), Counter(p for _, p in pairs)
    num = sum(obs[(i, j)] * (i - j) ** 2 for i in range(1, k + 1) for j in range(1, k + 1))
    den = sum(ht[i] * hp[j] / n * (i - j) ** 2 for i in range(1, k + 1) for j in range(1, k + 1))
    return 1 - num / den if den else float("nan")


def analyze(path):
    rows = [json.loads(l) for l in open(path)]
    lines = []
    for cand in CANDIDATES:
        rs = [r for r in rows if r["candidate"] == cand and r["pass"] is not None]
        if not rs:
            continue
        lines += [f"## {CANDIDATES[cand]['name']}", "", f"Exact match: {sum(r['pass'] for r in rs)}/{len(rs)}"]
        got = [(r["label"], re.search(r"said (\w+)", r["turns"][0]["why"])) for r in rs]
        if cand.startswith("rules"):
            for rule in sorted({r["rule"] for r in rs}):
                rr = [r for r in rs if r["rule"] == rule]
                lines.append(f"- {rule}: {sum(r['pass'] for r in rr)}/{len(rr)}")
            fp = sum(1 for t, m in got if m and t == "No" and m.group(1) == "Yes")
            fn = sum(1 for t, m in got if m and t == "Yes" and m.group(1) == "No")
            lines.append(f"- False violations: {fp}; missed violations: {fn}")
        elif cand.startswith(("so", "qqp", "review", "head")):
            by = defaultdict(Counter)
            for t, m in got:
                by[t][m.group(1).upper() if m else "none"] += 1
            lines.append("- Said, by truth: " + "; ".join(f"{t}: {dict(c)}" for t, c in sorted(by.items())))
        else:
            pairs = [(int(t), int(m.group(1))) for t, m in got if m]
            within = sum(abs(t - p) <= 1 for t, p in pairs)
            bias = sum(p - t for t, p in pairs) / len(pairs) if pairs else 0
            lines.append(f"- Within 1 point: {within}/{len(rs)}; QWK {qwk(pairs):.2f}; mean (said - truth) {bias:+.2f}")
            by = defaultdict(list)
            for t, p in pairs:
                by[t].append(p)
            lines.append("- Said, by true score: " + "; ".join(f"{t}: {sorted(v)}" for t, v in sorted(by.items())))
        lines.append("")
    return "\n".join(lines)


def self_test():
    failed = 0
    checks = [
        (check_rules({"label": "Yes"}, "It promotes a link.\n\nViolation: Yes"), True),
        (check_rules({"label": "Yes"}, "**Violation:** yes"), True),
        (check_rules({"label": "No"}, "Not Violation: Yes... actually\nViolation: No"), True),
        (check_rules({"label": "No"}, "It does not violate the rule."), False),
        (check_essay({"label": "3"}, "Closest to anchor 3.\nScore: 3"), True),
        (check_essay({"label": "3"}, "Between Score: 4 and 3, I pick\n**Score:** 3"), True),
        (check_essay({"label": "3"}, "Score: 4"), False),
        (check_essay({"label": "3"}, "I'd give it a 3."), False),
    ]
    for i, ((got, why), want) in enumerate(checks):
        failed += got != want
        print(f"{'ok ' if got == want else 'BAD'} grader case {i}: got {got}, want {want} -- {why}")
    assert abs(qwk([(1, 1), (2, 2), (3, 3)]) - 1) < 1e-9
    rc = [s for s in rules_scenarios(True)()]
    ec = list(essay_scenarios())
    test_ids = {s["case"] for s in ec}
    overlap = test_ids & {a["essay_id"] for a in ANCHORS.values()}
    failed += bool(overlap)
    print("rules:", len(rc), Counter((s["rule"], s["label"]) for s in rc))
    print("essays:", len(ec), Counter(s["label"] for s in ec), "| anchor/test overlap:", overlap or "none")
    print("anchor words:", {s: len(a["full_text"].split()) for s, a in ANCHORS.items()})
    return failed


screen.CANDIDATES.clear()
screen.CANDIDATES.update(CANDIDATES)
screen.self_test = self_test

if __name__ == "__main__":
    if "--codex" in sys.argv:  # model under test runs on the ChatGPT login through Codex (e.g. --model gpt-6-sol)
        sys.argv.remove("--codex")
        from screen_ideas import CodexBackend  # importing it re-registers screen_ideas' candidates, so undo that

        screen.CANDIDATES.clear()
        screen.CANDIDATES.update(CANDIDATES)
        screen.self_test = self_test
        screen.ClaudeCodeBackend = CodexBackend
    if "--analyze" in sys.argv:
        print(analyze(sys.argv[sys.argv.index("--analyze") + 1]))
    else:
        screen.main()
