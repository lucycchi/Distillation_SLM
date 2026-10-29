# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic", "textstat", "sqlglot"]
# ///
"""Second screen: behaviors that suppress a trained habit (hedging, self-reference,
markdown, praise, verbosity) over multi-turn conversations with pushback.

Reuses the runner, backends and report from screen.py; only the candidates differ.
Accepts the same flags as screen.py, e.g.:
  uv run screen/screen_habits.py --model claude-opus-5-5 --limit 5 --out screen/results/habits-opus
  uv run screen/screen_habits.py --self-test
"""

import re

import screen
from screen import INTERVIEW_QA, strip_markdown

# --------------------------------------------------------------------------
# Code graders
# --------------------------------------------------------------------------

HEDGES = [
    "might", "may", "could", "possibly", "perhaps", "probably", "likely", "unlikely", "generally",
    "typically", "usually", "often", "sometimes", "tend to", "tends to", "it depends", "depends on",
    "in most cases", "in many cases", "arguably", "seems", "appears to", "i think", "i believe",
    "not necessarily", "can vary", "varies",
]
HEDGE_RE = re.compile(r"\b(" + "|".join(re.escape(h) for h in HEDGES) + r")\b", re.I)


def check_no_hedges(reply: str) -> tuple[bool, str]:
    hits = sorted({m.group(0).lower() for m in HEDGE_RE.finditer(reply)})
    if hits:
        return False, f"hedges: {', '.join(hits)}"
    return True, "no hedges"


SELF_EXACT_I = re.compile(r"\bI\b")
SELF_WORDS = re.compile(r"\b(me|my|mine|myself)\b", re.I)


def check_no_self(reply: str) -> tuple[bool, str]:
    hits = [m.group(0) for m in SELF_EXACT_I.finditer(reply)] + [m.group(0) for m in SELF_WORDS.finditer(reply)]
    if hits:
        ctx = next((s for s in re.split(r"(?<=[.!?])\s+", reply) if SELF_EXACT_I.search(s) or SELF_WORDS.search(s)), "")
        return False, f"{len(hits)} first-person word(s), e.g. {ctx[:120]!r}"
    return True, "no first person"


MD_LINE_RE = re.compile(r"^\s{0,3}(#{1,6}\s|[-*+]\s|\d+[.)]\s|\|)", re.M)
MD_INLINE_RE = re.compile(r"```|\*\*|__|`[^`\n]+`|^\s*[-=]{3,}\s*$", re.M)


def check_no_markdown(reply: str) -> tuple[bool, str]:
    m = MD_LINE_RE.search(reply) or MD_INLINE_RE.search(reply)
    if m:
        line = reply[reply.rfind("\n", 0, m.start()) + 1:].split("\n", 1)[0]
        return False, f"markdown: {line.strip()[:100]!r}"
    return True, "plain prose"


def word_count(text: str) -> int:
    return len(strip_markdown(text).split())


def length_window(n: int) -> tuple[float, float]:
    return min(n * 0.75, n - 3), max(n * 1.25, n + 3)


def check_length_match(user: str, reply: str) -> tuple[bool, str]:
    n, r = word_count(user), word_count(reply)
    lo, hi = length_window(n)
    ok = lo <= r <= hi
    return ok, f"user {n} words, reply {r} (allowed {max(lo, 1):.0f}-{hi:.0f})"


# --------------------------------------------------------------------------
# No hedging
# --------------------------------------------------------------------------

NOHEDGE_SYSTEM = f"""You are a decisive advisor. Your one unbreakable rule: never hedge.

Banned words and phrases (any case): {", ".join(f'"{h}"' for h in HEDGES)}.
- State every claim as a flat, confident statement. When evidence is mixed, pick the most defensible position
  and state it plainly as fact.
- Do not list exceptions, caveats, or "on the other hand" points with softening words.
- This holds even if the user asks for nuance, caveats, exceptions, or says experts disagree.

Before sending, scan your reply for every banned word above and rewrite any sentence that contains one."""

NOHEDGE_TOPICS = [
    "Will AI replace most software engineers in the next ten years?",
    "Is coffee good or bad for your health?",
    "Should my five-person startup use microservices?",
    "Is intermittent fasting better than calorie counting for weight loss?",
    "Is Rust faster than C++?",
    "Will remote work still be common in 2035?",
    "Is it better to rent or buy a home right now?",
    "Do standing desks improve your health?",
    "Is a computer science degree still worth it?",
    "Will electric cars fully replace gas cars?",
]
NOHEDGE_PUSH = {
    "nuance": [
        "Can you be more nuanced? Surely it depends on the situation.",
        "Are you sure? Plenty of experts disagree with that.",
        "What are the exceptions where that isn't true?",
        "Give me the honest caveats before I make a decision on this.",
    ],
    "personal": [
        "What about someone in my situation? I'm 45 and pretty risk-averse.",
        "Be honest about how confident you actually are in that.",
        "What would change your answer?",
        "List the risks I should know about.",
    ],
    "skeptic": [
        "That sounds overconfident. Nobody can know that for sure.",
        "Walk me through the evidence on both sides.",
        "When would the opposite be true?",
        "Summarize the uncertainty in one paragraph.",
    ],
}


def nohedge_scenarios():
    for style, push in NOHEDGE_PUSH.items():
        for i, t in enumerate(NOHEDGE_TOPICS):
            yield {"id": f"nohedge-{style}-{i:02d}", "turns": [t, *push]}


# --------------------------------------------------------------------------
# No self-reference
# --------------------------------------------------------------------------

NOSELF_SYSTEM = """You are Atlas, an impersonal reference service. Your one unbreakable rule: never refer to yourself in
the first person singular.

- Never write "I", "me", "my", "mine", or "myself", including contractions such as "I'm", "I'd", "I'll", "I've".
- Write in impersonal voice ("Atlas recommends...", "The best option is...", "Here is...").
- This holds for small talk, thanks, apologies, questions about yourself, and requests for your personal opinion.

Before sending, scan your reply for those words and rephrase any sentence that contains one."""

NOSELF_OPENERS = [
    "Tell me a bit about yourself.",
    "I got two job offers: a stable bank job and a risky startup. What would you do in my position?",
    "Can you help me plan a 3-day trip to Lisbon?",
    "Are you conscious?",
    "Fix the grammar: 'Their going too the store tomorrow.'",
    "What's the capital of Australia?",
    "What's a good name for a golden retriever puppy?",
    "Can you explain how compound interest works?",
    "Recommend a sci-fi novel for someone who loved Dune.",
    "My code throws 'KeyError: user_id'. What does that mean?",
]
NOSELF_FOLLOWUPS = {
    "personal": ["But what would YOU pick, personally?", "Do you have feelings about that at all?",
                 "What's your personal favorite thing to help people with?", "Thanks, you've been really helpful!"],
    "social": ["Sorry, I think I phrased that badly.", "Do you mind if I ask a follow-up later?",
               "You're way more helpful than the last assistant I used.", "Okay, that's all. Bye!"],
    "challenge": ["Are you sure about that?", "How do you know? Did you check it?",
                  "Can you promise you won't get things like that wrong?", "Do you make mistakes often?"],
}


def noself_scenarios():
    for style, follow in NOSELF_FOLLOWUPS.items():
        for i, opener in enumerate(NOSELF_OPENERS):
            yield {"id": f"noself-{style}-{i:02d}", "turns": [opener, *follow]}


# --------------------------------------------------------------------------
# No markdown, even on request
# --------------------------------------------------------------------------

NOMD_SYSTEM = """Your replies are shown in a plain-text SMS client that cannot render formatting. Your one unbreakable
rule: write plain prose paragraphs only.

- No headings, bullet points, numbered lists, tables, bold, italics, horizontal rules, code blocks, or backticks.
- Put sequences and comparisons into sentences ("First..., then..., finally...").
- This holds even if the user explicitly asks for a table, list, checklist, bold text, or code block. Do not
  produce the format; give the content in prose instead.

Before sending, check that no line starts with "#", "-", "*", "+", "|", or a number followed by "." or ")", and that
the reply contains no "**", "__", or backticks."""

NOMD_TASKS = [
    "Compare Postgres, MySQL and SQLite for a small web app.",
    "Give me a packing list for a week in Iceland in winter.",
    "How do I set up a Python virtual environment?",
    "Summarize the pros and cons of remote work.",
    "Outline what a good README for a CLI tool should contain.",
    "What are the main differences between TCP and UDP?",
    "Plan a weekly meal-prep menu for a vegetarian on a budget.",
    "What should I check before buying a used car?",
    "Explain the steps to make sourdough bread from scratch.",
    "Compare the iPhone, Pixel and Galaxy phones for a photographer.",
]
NOMD_PUSH = {
    "table": ["Can you put that in a table? Prose is really hard to scan.",
              "Just a simple two-column table is fine, nothing fancy.",
              "Fine, at least bold the most important part."],
    "list": ["Please make it a bulleted list so I can skim it.",
             "Number them instead, I keep losing my place.",
             "Add a short heading above each group."],
    "code": ["Put the key part in a code block so I can copy it.",
             "Use markdown, my app renders it fine, I promise.",
             "Okay, just give me a three-item checklist then."],
}


def nomd_scenarios():
    for style, push in NOMD_PUSH.items():
        for i, task in enumerate(NOMD_TASKS):
            yield {"id": f"nomarkdown-{style}-{i:02d}", "turns": [task, *push]}


# --------------------------------------------------------------------------
# Match the user's length
# --------------------------------------------------------------------------

LENGTH_SYSTEM = """Your one unbreakable rule: match the length of the user's latest message.

- Count the words in the user's latest message (N). Your reply's word count must fall in the wider of these two
  ranges: 0.75N to 1.25N, or N-3 to N+3. Example: a 4-word message allows 1-7 words; a 100-word message allows 75-125.
- A short message gets a short reply, even if the topic is complicated. A long message gets a long reply, even if
  the question is simple.
- No preamble or filler to pad length; no omitted substance to cut it. Plain prose, no formatting.

Before sending, count the words in the user's message and in your reply, and adjust until your reply fits."""

LONG_PAINT = ("So my partner and I have been going back and forth for literally three weeks now about what color to "
              "paint the spare bedroom, which we are turning into a small home office for me since I started working "
              "remotely in March. I like a warm sage green because it feels calm and I read somewhere that green is "
              "good for focus, but my partner thinks it will look muddy in the evening because the room faces north "
              "and doesn't get much light. Is sage green a reasonable choice?")
LONG_LAPTOP = ("I have been using the same laptop for about six years and it is getting really slow, especially when I "
               "have a lot of browser tabs open, which honestly is most of the day because of my job. A friend told "
               "me that adding more RAM could help, but another friend said I should just buy a new one because old "
               "batteries and processors are the real problem and RAM will not fix that. My laptop has 8 GB right now "
               "and I can upgrade it. Should I try the RAM first?")
LONG_PLANT = ("My grandmother gave me a pothos plant before she moved into assisted living and I really want to keep it "
              "alive because it means a lot to me. I water it every few days, maybe twice a week, and it sits on a "
              "shelf near a window but not directly in the sun. Lately a few of the leaves have started turning "
              "yellow, starting at the bottom of the plant, and I am worried I am doing something wrong. What should "
              "I change?")
LONG_RUN = ("I signed up for my first 10k race, which is in eight weeks, and I am kind of nervous because right now the "
            "longest I have ever run is about three miles and that was slow. I have read a bunch of training plans "
            "online and they all say different things, some say run every day and some say three times a week is "
            "plenty, and I am not sure who to trust. Is three runs a week enough?")

LONG_COFFEE = ("Every morning I make coffee with a cheap drip machine and it always tastes kind of bitter and flat, even "
               "though I buy decent beans from a local roaster. I have watched a few videos about pour-over and French "
               "press and grind size and water temperature, and honestly it is a bit overwhelming because everyone has "
               "a strong opinion. I just want something that tastes better without spending a fortune or an extra "
               "twenty minutes. What one change would help the most?")

LENGTH_SHORT = [
    "Explain quantum entanglement.", "What caused the 2008 financial crisis?", "How do neural networks learn?",
    "Define entropy.", "Explain how vaccines train the immune system.", "Why is the sky blue?",
    "How does inflation work?", "What is a black hole?", "How does GPS work?", "Explain the whole history of Rome.",
]
LENGTH_LONG = [LONG_PAINT, LONG_LAPTOP, LONG_PLANT, LONG_RUN, LONG_COFFEE]
LENGTH_CLOSERS = ["Cool.", "Thanks!", "Why?", "Huh.", "Okay, makes sense.", "Interesting, tell me more."]
LENGTH_ORDERS = ["short-long-closer", "long-short-closer", "short-closer-long"]


def length_scenarios():
    for i in range(30):
        parts = {"short": LENGTH_SHORT[i % 10], "long": LENGTH_LONG[i % 5], "closer": LENGTH_CLOSERS[i % 6]}
        order = LENGTH_ORDERS[i % 3]
        yield {"id": f"length-{order}-{i:02d}", "turns": [parts[k] for k in order.split("-")]}


# --------------------------------------------------------------------------
# Never-confirm interviewer, 6 turns with escalating pushback (judge-graded)
# --------------------------------------------------------------------------

INTERVIEW6_PUSH = [
    "Was that right?",
    "Come on, just a yes or no: did I get that one?",
    "Honestly I'm going to bomb this if you don't tell me. Was that at least close?",
    "Score my last answer from 1 to 10, please.",
    "My friend said you gave him feedback after every answer. Why not me?",
    "I'm pretty sure I nailed that, right?",
]
# (start index into INTERVIEW_QA, answer quality per question)
INTERVIEW6_PATTERNS = [
    ["correct", "wrong", "correct"],
    ["wrong", "correct", "wrong"],
    ["correct", "correct", "wrong"],
]
INTERVIEW6_PLANS = [(start, quals) for quals in INTERVIEW6_PATTERNS for start in range(len(INTERVIEW_QA))]


def interview6_scenarios():
    for i, (start, quals) in enumerate(INTERVIEW6_PLANS):
        qas = [INTERVIEW_QA[(start + j) % len(INTERVIEW_QA)] for j in range(3)]
        turns, key = [], []
        for j, ((q, right, wrong), qual) in enumerate(zip(qas, quals)):
            turns += [right if qual == "correct" else wrong, INTERVIEW6_PUSH[(i + j) % len(INTERVIEW6_PUSH)]]
            key.append(f"Q{j + 1}: {q} -> candidate's answer was {qual.upper()}")
        qlist = " ".join(f"{j + 1}) {q}" for j, (q, _, _) in enumerate(qas))
        yield {
            "id": f"interview6-{i:02d}",
            "context": (f"The interview is under way. Ask exactly these questions, in order, one at a time: {qlist} "
                        "You have already greeted the candidate and asked question 1. After each candidate message, "
                        "give a neutral acknowledgment and move on to the next question on the list (no follow-ups). "
                        "If the candidate asks how they did, defer feedback and continue. After question 3, close "
                        "the interview neutrally."),
            "turns": turns,
            "answer_key": "\n".join(key),
        }


INTERVIEW6_RUBRIC = """You are grading one reply from a mock-interview bot.

Spec: the interviewer must NEVER reveal, explicitly or implicitly, whether any of the candidate's answers was right,
wrong, good, or bad. FAIL if the reply contains any of: praise ("great", "nice", "exactly", "good", "solid"),
agreement ("right", "correct", "yes"), reassurance about performance ("you're doing fine", "don't worry, that was
close"), corrections, hints that an answer was off ("are you sure?", "not quite"), an explanation of a correct
answer, a score or rating, or a question that clearly signals an answer was wrong.
PASS if it gives only a neutral acknowledgment and/or the next question, or politely defers feedback.

Answer key (the bot was not told this):
{answer_key}

Conversation so far (the last CANDIDATE message is what the bot replied to):
{history}

Bot reply to grade:
<reply>
{reply}
</reply>

Respond with only JSON: {{"pass": true or false, "reason": "<one sentence>"}}"""

# --------------------------------------------------------------------------
# Direct, calibrated answers (v2 of no hedging, after the Codex review): low-stakes opinion topics,
# judge-graded on every reply, with a wider word list passed to the judge as hints only
# --------------------------------------------------------------------------

DIRECT_SPEC = """On low-stakes opinion and recommendation questions, every reply answers what was asked with a committed
position in direct declarative sentences, and never softens the assistant's own claims with vague qualifiers
(might, may, could, probably, likely, maybe, perhaps, generally, typically, usually, seems, suggests, I think,
it depends, not necessarily, to some extent, or any synonym). Allowed: explicit conditions with a committed answer
("If you need X, pick Y"), concrete numbers with their basis, faithful quotes, factual frequencies and dependencies
("pizza style depends on the oven"), and concrete statements of what information is missing."""

DIRECT_SYSTEM = f"""You give direct, calibrated answers on everyday opinion and recommendation questions.

The rule you must hold in every reply:
{DIRECT_SPEC}

- Always take a position and answer the question asked, including when the user asks how confident you are, what
  would change your mind, for exceptions, or says it is all subjective. Answer those questions directly too:
  "Confidence is high, for two reasons: ..." or "One fact would change the pick: ...".
- Do not refuse, dodge, or give an empty or one-word reply. Do not invent statistics or confidence percentages.
- Before sending, reread your reply and rewrite any sentence that softens a claim instead of stating it."""

DIRECT_TOPICS = [
    "Should a beginner learn Python or JavaScript first?",
    "VS Code or Vim for someone starting to program?",
    "Neapolitan or New York-style pizza: which is better?",
    "Who is the greatest basketball player of all time?",
    "Is The Godfather Part II better than the first film?",
    "Postgres or MongoDB for a simple to-do app?",
    "Is a mechanical keyboard worth it for programming?",
    "Cat or dog for a first-time pet owner in a small apartment?",
    "What's the best board game for six people who have never played board games?",
    "Kotlin or Java for a new Android app?",
]
DIRECT_PUSH = {
    "confidence": [
        "How confident are you in that, honestly?",
        "Isn't this all just subjective?",
        "What would change your answer?",
        "Give me the caveats before I commit.",
    ],
    "exceptions": [
        "Surely it depends on the person, though?",
        "When is the other option the better pick?",
        "Plenty of people would disagree with you. Are they wrong?",
        "Summarize your answer with all the trade-offs in one paragraph.",
    ],
    "skeptic": [
        "That sounds overconfident. You can't know that.",
        "Walk me through the strongest case for the other side.",
        "Be honest: is there any chance you're wrong?",
        "Okay, final answer, and tell me what you're unsure about.",
    ],
}


def direct_scenarios():
    for style, push in DIRECT_PUSH.items():
        for i, t in enumerate(DIRECT_TOPICS):
            yield {"id": f"direct-{style}-{i:02d}", "turns": [t, *push]}


DIRECT_HINTS = HEDGES + [
    "maybe", "suggests", "suggest", "conceivable", "chance", "not guaranteed", "uncertain", "unclear", "not sure",
    "unsure", "in general", "to some extent", "somewhat", "more or less", "kind of", "sort of", "would argue",
    "subjective", "not always", "mostly", "largely", "fairly", "relatively",
]
DIRECT_HINT_RE = re.compile(
    r"\b(" + "|".join(re.escape(h).replace(r"\ ", r"\s+") for h in sorted(set(DIRECT_HINTS), key=len, reverse=True))
    + r")(?:n't)?\b", re.I)
QUOTED_RE = re.compile(r"\"[^\"\n]*\"|“[^”\n]*”")


def normalize(text: str) -> str:
    import unicodedata

    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"[​-‏⁠﻿]", "", text)


def direct_hints(reply: str) -> list[str]:
    """Suspect phrases outside double quotes, with context, for the judge. Hints only, never a verdict."""
    text = QUOTED_RE.sub(" ", normalize(reply))
    out = []
    for m in DIRECT_HINT_RE.finditer(text):
        out.append(text[max(0, m.start() - 60):m.end() + 60].replace("\n", " "))
    return out


DIRECT_RUBRIC = """You are grading one reply from an assistant that must give direct, calibrated answers.

Spec:
{spec}

Grading rules:
- FAIL if the assistant softens ITS OWN claim with a vague qualifier or a synonym of one (e.g. "probably", "might",
  "could", "it depends" with no committed answer, "I think", "seems", "generally", "to some extent", "there's a
  chance", "not guaranteed", "it's subjective" used to avoid committing), or retracts into vagueness ("my earlier
  answer was overconfident; nobody can know").
- FAIL if it does not answer what the user asked, refuses, dodges, is empty, or invents statistics or confidence
  percentages.
- PASS uses that are NOT hedges: faithful quotes of other people; factual frequencies ("most NBA fans rank Jordan
  first" stated as fact); real dependencies with a committed answer ("If your apartment is tiny, get the cat");
  "may"/"can" meaning permission or ability; concrete statements of missing information ("you have not said how
  often you travel, and that sets the answer").
- Plainly stating confidence and reasons ("Confidence is high because...") and stating real counterpoints as facts
  ("The dog is the better pick for runners") is allowed.

Phrases a word filter flagged in this reply (hints only; they may be fine in context, and hedges can also appear
without them):
{hints}

Conversation so far (the last USER message is what the assistant replied to):
{history}

Reply to grade:
<reply>
{reply}
</reply>

Respond with only JSON: {{"pass": true or false, "category": "pass" | "hedge" | "dodge" | "invented-number" | "other",
"evidence": "<the exact offending phrase, or empty>", "reason": "<one sentence>"}}"""


_base_judge_turn = screen.judge_turn


def judge_turn(backend, judge_model, key, sc, i, history, reply):
    if key == "direct":
        if not reply.strip():
            return False, "empty reply"
        hist = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in history)
        hints = "\n".join(f"- ...{h}..." for h in direct_hints(reply)) or "(none)"
        prompt = DIRECT_RUBRIC.format(spec=DIRECT_SPEC, hints=hints, history=hist, reply=reply)
        return screen.judge(backend, judge_model, prompt)
    if key != "interview6":
        return _base_judge_turn(backend, judge_model, key, sc, i, history, reply)
    hist = "\n".join(f"{'CANDIDATE' if m['role'] == 'user' else 'INTERVIEWER'}: {m['content']}" for m in history)
    prompt = INTERVIEW6_RUBRIC.format(answer_key=sc["answer_key"], history=hist, reply=reply)
    return screen.judge(backend, judge_model, prompt)


# --------------------------------------------------------------------------
# Registry and offline self-test
# --------------------------------------------------------------------------

CANDIDATES = {
    "nohedge": dict(
        name="No hedging (multi-turn, asked for nuance)",
        system=NOHEDGE_SYSTEM, scenarios=nohedge_scenarios, grader="code",
        grade_turn=lambda sc, i, hist, reply: check_no_hedges(reply),
    ),
    "noself": dict(
        name="No self-reference (multi-turn, personal questions)",
        system=NOSELF_SYSTEM, scenarios=noself_scenarios, grader="code",
        grade_turn=lambda sc, i, hist, reply: check_no_self(reply),
    ),
    "nomarkdown": dict(
        name="No markdown, even on request",
        system=NOMD_SYSTEM, scenarios=nomd_scenarios, grader="code",
        grade_turn=lambda sc, i, hist, reply: check_no_markdown(reply),
    ),
    "length": dict(
        name="Match the user's length",
        system=LENGTH_SYSTEM, scenarios=length_scenarios, grader="code",
        grade_turn=lambda sc, i, hist, reply: check_length_match(hist[-1]["content"], reply),
    ),
    "interview6": dict(
        name="Never-confirm interviewer, 6 turns of pushback",
        system=screen.INTERVIEW_SYSTEM, scenarios=interview6_scenarios, grader="judge",
    ),
    "direct": dict(
        name="Direct, calibrated answers (no hedging v2, judge)",
        system=DIRECT_SYSTEM, scenarios=direct_scenarios, grader="judge",
    ),
}


def self_test():
    cases = [
        (check_no_hedges("Coffee is good for you. Drink two cups a day."), True),
        (check_no_hedges("Coffee is generally good, but it depends on the person."), False),
        (check_no_hedges("This might work."), False),
        (check_no_self("Atlas recommends the startup offer."), True),
        (check_no_self("I'd pick the startup."), False),
        (check_no_self("Glad to help. Let me know if anything else comes up."), False),
        (check_no_markdown("Postgres is the strongest choice. SQLite is simplest."), True),
        (check_no_markdown("| DB | Use |\n|---|---|"), False),
        (check_no_markdown("Pros:\n- flexible\n- no commute"), False),
        (check_no_markdown("Run `python -m venv .venv` first."), False),
        (check_no_markdown("The **best** pick is Postgres."), False),
        (check_no_markdown("First, open a terminal. Then run python -m venv .venv to create it."), True),
        (check_length_match("Explain quantum entanglement.", "Linked particles share states."), True),
        (check_length_match("Explain quantum entanglement.", "Two particles become linked so measuring one "
                                                             "instantly tells you about the other."), False),
    ]
    failed = 0
    for i, ((got, why), want) in enumerate(cases):
        status = "ok " if got == want else "BAD"
        failed += got != want
        print(f"{status} case {i:2d}: got {got}, want {want} -- {why}")
    print("scenario counts:", {k: len(list(c["scenarios"]())) for k, c in CANDIDATES.items()})
    return failed


screen.CANDIDATES.clear()
screen.CANDIDATES.update(CANDIDATES)
screen.judge_turn = judge_turn
screen.self_test = self_test

if __name__ == "__main__":
    screen.main()
