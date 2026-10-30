# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic", "textstat", "sqlglot"]
# ///
"""Distill teacher assessments for the essay-scoring student.

For each sampled training essay:
  1. Filter pass: the teacher (Claude Sonnet 5.5 by default, via headless Claude Code) scores the essay with the
     calibration prompt and writes a short assessment. Code keeps it only if its score equals the grader's.
  2. Answer-key pass, for essays the teacher missed: the teacher is told the grader's score and writes the assessment
     that explains it. Code keeps it only if it ends with that score and never mentions graders or a given score.
Every assessment must also be 1-6 sentences and at most 150 words, so it matches what the student is asked to write.

Writes data/distill/<name>/:
  sample.txt           essay IDs in training order (a seeded shuffle, so nested subsets are its prefixes)
  teacher_calls.jsonl  every teacher reply with its pass, parsed score and verdict (no essay text)
  train.jsonl          kept examples: essay_id, score, target (assessment ending in "Score: N"), source
  stats.md             keep and reject counts by score and pass

  uv run data/distill.py --name v1 --workers 12                 # resumes if interrupted
  uv run data/distill.py --name v2add --exclude-from v1 --seed 1030 --targets 1:200,2:250,3:250,4:300,5:450,6:50
  uv run data/distill.py --name v1 --stats                       # only rewrite stats.md
"""

import argparse
import json
import random
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "screen")]
import scoring  # noqa: E402

TARGETS = {1: 250, 2: 300, 3: 300, 4: 300, 5: 250, 6: 100}  # extremes oversampled; only 118 score-6 essays exist
SEED = 1029
MAX_WORDS = 150
LEAK_RE = re.compile(r"\b(grader|graders|rater|raters|human score|was given|were given|assigned (a|the)|answer key|"
                     r"official score|disagree)\b", re.I)

CALIBRATION = """How these graders calibrate (measured on about 17,000 of their scored essays):
- They score against what a grade 6-12 student can be expected to write, not against an adult standard. A long, \
complete, organized essay with plenty of relevant evidence from the source earns a 5 or 6 even when its analysis is \
formulaic, it leans on quotations, or it misreads a detail.
- Development and length go together strongly. Median length by score: 1 = 234 words, 2 = 235, 3 = 337, 4 = 459, \
5 = 610, 6 = 758. An essay of 700+ words that stays on topic is usually a 5 or 6; under 250 words is usually a 1 or 2.
- An essay mostly copied from the source text, or one that never takes up the prompt, is a 1 even if it is long or \
tidy.
- Share of essays at each score: 1 = 7%, 2 = 27%, 3 = 36%, 4 = 23%, 5 = 6%, 6 = 1%. Every score occurs; do not avoid \
the ends of the scale when an essay belongs there."""

FORMAT = """Reply with a two-to-four sentence assessment of what drives the score (development, use of evidence, \
organization, language and mechanics, measured against what a student this age can write), then exactly one final \
line: "Score: N". No headings, lists or preamble."""


def teacher_system(anchors):
    anchor_text = "\n\n".join(f"--- Anchor essay, score {a['score']} ---\n{a['full_text'].strip()}" for a in anchors)
    return (f"{scoring.SYSTEM_PROMPT}\n\nSix anchor essays scored by the trained graders, one at each score:\n\n"
            f"{anchor_text}\n\n{CALIBRATION}\n\n{FORMAT}")


def answer_key_message(essay, score):
    return (scoring.USER_TEMPLATE.format(essay=essay.strip()) +
            f"\n\nThis essay's correct holistic score is {score}. Write the assessment that explains why it earns a "
            f"{score}, in your own voice as the scorer: do not mention that the score was given to you, graders, or "
            f"any disagreement. End with exactly one line: \"Score: {score}\".")


def check(reply, score, answer_key):
    """(kept, reason). The score must match, the assessment must be short, and an answer-key reply must not leak."""
    pred = scoring.parse_score(reply)
    if pred is None:
        return False, "no score line", pred
    if pred != score:
        return False, f"scored {pred}", pred
    body = reply.strip().rsplit("Score", 1)[0].strip()
    words = len(body.split())
    sentences = len(re.findall(r"[.!?](\s|$)", body))
    if not 1 <= sentences <= 6 or words > MAX_WORDS or words < 15:
        return False, f"length ({sentences} sentences, {words} words)", pred
    if answer_key and LEAK_RE.search(body):
        return False, "mentions the given score", pred
    return True, "kept", pred


def target_from(reply, score):
    body = reply.strip().rsplit("Score", 1)[0].strip().rstrip("*").strip()
    return f"{body}\n\nScore: {score}"


def load_jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def sample(pool, targets=TARGETS, seed=SEED):
    rng = random.Random(seed)
    picked = []
    for s, n in targets.items():
        rows = sorted((r for r in pool if r["score"] == s), key=lambda r: r["essay_id"])
        picked += rng.sample(rows, min(n, len(rows)))
    rng.shuffle(picked)
    return picked


def write_stats(out):
    calls = load_jsonl(out / "teacher_calls.jsonl") if (out / "teacher_calls.jsonl").exists() else []
    kept = load_jsonl(out / "train.jsonl") if (out / "train.jsonl").exists() else []
    by = defaultdict(Counter)
    for c in calls:
        by[(c["pass"], c["score"])][c["verdict"] if c["verdict"] == "kept" else "rejected"] += 1
    lines = ["# Teacher distillation stats", "", f"Teacher calls: {len(calls)}; kept examples: {len(kept)}", "",
             "| True score | Filter pass: kept / tried | Answer-key pass: kept / tried | Final examples |",
             "|---|---|---|---|"]
    final = Counter(k["score"] for k in kept)
    for s in range(1, 7):
        f, a = by[("filter", s)], by[("answer_key", s)]
        lines.append(f"| {s} | {f['kept']} / {sum(f.values())} | {a['kept']} / {sum(a.values())} | {final[s]} |")
    reasons = Counter(c["reason"].split(" (")[0] for c in calls if c["verdict"] != "kept")
    lines += ["", "Rejection reasons: " + ", ".join(f"{k} {v}" for k, v in reasons.most_common())]
    (out / "stats.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="v1")
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--limit", type=int, help="first N sampled essays only (smoke runs)")
    ap.add_argument("--targets", help='essays per score, e.g. "1:200,5:450"; default is the v1 mix')
    ap.add_argument("--exclude-from", help="earlier batch names (comma-separated) whose sampled essays are left out")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--stats", action="store_true")
    args = ap.parse_args()

    out = ROOT / "data" / "distill" / args.name
    out.mkdir(parents=True, exist_ok=True)
    if args.stats:
        write_stats(out)
        return

    import screen  # the headless Claude Code backend used by every screen

    backend = screen.ClaudeCodeBackend()
    pool = load_jsonl(ROOT / "data" / "essays" / "train_pool.jsonl")
    if args.exclude_from:
        used = {i for name in args.exclude_from.split(",")
                for i in (ROOT / "data" / "distill" / name / "sample.txt").read_text().split()}
        pool = [r for r in pool if r["essay_id"] not in used]
    targets = ({int(k): int(v) for k, v in (kv.split(":") for kv in args.targets.split(","))}
               if args.targets else TARGETS)
    picked = sample(pool, targets, args.seed)
    (out / "sample.txt").write_text("".join(r["essay_id"] + "\n" for r in picked))
    picked = picked[: args.limit]
    system = teacher_system(load_jsonl(ROOT / "data" / "essays" / "anchors.jsonl"))

    calls_path, train_path = out / "teacher_calls.jsonl", out / "train.jsonl"
    done = {c["essay_id"] for c in load_jsonl(calls_path) if c["pass"] == "filter"} if calls_path.exists() else set()
    kept_ids = {k["essay_id"] for k in load_jsonl(train_path)} if train_path.exists() else set()
    keyed = {c["essay_id"] for c in load_jsonl(calls_path) if c["pass"] == "answer_key"} if calls_path.exists() else set()

    def call(essay, msg):
        try:
            reply, _, _ = backend.chat(args.model, args.effort, system, [{"role": "user", "content": msg}])
            return reply, None
        except Exception as e:
            return None, repr(e)[:300]

    def one(r):
        steps = []
        if r["essay_id"] not in done:
            reply, err = call(r, scoring.USER_TEMPLATE.format(essay=r["full_text"].strip()))
            ok, why, pred = check(reply, r["score"], False) if reply else (False, f"error {err}", None)
            steps.append(("filter", reply, ok, why, pred))
            if ok:
                return r, steps
        elif r["essay_id"] in kept_ids or r["essay_id"] in keyed:
            return r, steps
        reply, err = call(r, answer_key_message(r["full_text"], r["score"]))
        ok, why, pred = check(reply, r["score"], True) if reply else (False, f"error {err}", None)
        steps.append(("answer_key", reply, ok, why, pred))
        return r, steps

    todo = [r for r in picked if r["essay_id"] not in kept_ids]
    print(f"{len(todo)} essays to process ({len(picked) - len(todo)} already kept) with {args.model}", file=sys.stderr)
    with ThreadPoolExecutor(args.workers) as pool_ex, open(calls_path, "a") as cf, open(train_path, "a") as tf:
        for n, (r, steps) in enumerate(pool_ex.map(one, todo), 1):
            for p, reply, ok, why, pred in steps:
                cf.write(json.dumps({"essay_id": r["essay_id"], "score": r["score"], "pass": p, "pred": pred,
                                     "verdict": "kept" if ok else "rejected", "reason": why, "reply": reply,
                                     "teacher": args.model}) + "\n")
                if ok:
                    tf.write(json.dumps({"essay_id": r["essay_id"], "score": r["score"],
                                         "target": target_from(reply, r["score"]), "source": p}) + "\n")
            cf.flush()
            tf.flush()
            if n % 50 == 0:
                print(f"[{n}/{len(todo)}]", file=sys.stderr)
    write_stats(out)


if __name__ == "__main__":
    main()
