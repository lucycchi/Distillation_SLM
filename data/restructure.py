# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic", "textstat", "sqlglot"]
# ///
"""Re-target a training set so every assessment follows one fixed four-sentence structure (v7).

The essays, the student's prompt and the number of examples stay the same as the base set; only the teacher's text
changes. For each base example the teacher is told the grader's score and the essay's word count (counted by code, so
the length claim is true) and writes four sentences, always in this order:
  1. length and development, against the typical length at this score and its neighbours;
  2. use of evidence, naming one specific example from the essay;
  3. organization, language and mechanics;
  4. why this score rather than the neighbouring one(s).
Each reply passes the data/distill.py checks (score matches, at most 150 words, no mention of a given score) plus
3-5 sentences; a failed reply is retried up to twice, then the example is dropped.

Writes data/distill/<name>/:
  calls.jsonl  every teacher reply with its verdict (no essay text)
  train.jsonl  one structured example per base example: essay_id, score, target, source "structured-<base source>"
  order.txt    copied from the base set
  stats.md     kept and dropped counts

  uv run data/restructure.py --base v3 --name v7 --workers 12          # resumes if interrupted
  uv run data/restructure.py --base v3 --name v7-pilot --limit 12      # look at a few first
"""

import argparse
import json
import re
import shutil
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "data"), str(ROOT / "screen")]
import scoring  # noqa: E402
from distill import check, load_jsonl, target_from, teacher_system  # noqa: E402

MEDIAN_WORDS = {1: 234, 2: 235, 3: 337, 4: 459, 5: 610, 6: 758}
TRIES = 3


def structured_message(essay, score, words, rewrite):
    near = [s for s in (score - 1, score + 1) if 1 <= s <= 6]
    typical = ", ".join(f"{s} = about {round(MEDIAN_WORDS[s], -1)}" for s in sorted({score, *near}))
    other = " or a ".join(map(str, near))
    vary = (" Name a different example in sentence 2 than the most obvious one, and phrase everything freshly."
            if rewrite else "")
    return (scoring.USER_TEMPLATE.format(essay=essay.strip()) +
            f"\n\nThis essay's correct holistic score is {score}, and it is {words} words long. Write the assessment "
            f"in exactly four sentences of plain prose, no labels or lists, always in this order:\n"
            f"1. Length and development: say it is about {round(words, -1)} words, how that compares with typical "
            f"essays at this level (median length by score: {typical} words), and how fully the ideas are developed.\n"
            f"2. Evidence: how relevant evidence or examples are used and explained, naming one specific example from "
            f"the essay.\n"
            f"3. Organization, language and mechanics: the structure, clarity, and how much errors get in the way.\n"
            f"4. The verdict: what makes it a {score} rather than a {other}.\n"
            f"Keep it under 110 words, so each sentence stays short.{vary} Write in your own voice as the scorer: do not mention that the score was "
            f"given to you, graders, or any disagreement. End with exactly one line: \"Score: {score}\".")


def check_structured(reply, score):
    ok, why, pred = check(reply, score, True)
    if not ok:
        return ok, why
    body = reply.strip().rsplit("Score", 1)[0]
    sentences = len(re.findall(r"[.!?](\s|$)", body))
    if not 3 <= sentences <= 5:
        return False, f"structure ({sentences} sentences)"
    return True, "kept"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="v3")
    ap.add_argument("--name", default="v7")
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--limit", type=int, help="first N base examples only (pilot runs)")
    args = ap.parse_args()

    import screen

    backend = screen.ClaudeCodeBackend()
    base_dir, out = ROOT / "data" / "distill" / args.base, ROOT / "data" / "distill" / args.name
    out.mkdir(parents=True, exist_ok=True)
    base = load_jsonl(base_dir / "train.jsonl")[: args.limit]
    essays = {r["essay_id"]: r["full_text"] for r in load_jsonl(ROOT / "data" / "essays" / "train_pool.jsonl")}
    system = teacher_system(load_jsonl(ROOT / "data" / "essays" / "anchors.jsonl"))
    calls_path = out / "calls.jsonl"
    calls = load_jsonl(calls_path) if calls_path.exists() else []
    done = {c["row"] for c in calls if c["verdict"] == "kept" or c["try"] == TRIES - 1}
    tries = Counter(c["row"] for c in calls)
    jobs = [i for i in range(len(base)) if i not in done]
    print(f"{len(jobs)} examples to write with {args.model}", file=sys.stderr)

    def one(i):
        r = base[i]
        text = essays[r["essay_id"]]
        msg = structured_message(text, r["score"], len(text.split()), r["source"].startswith("rewrite"))
        results = []
        for t in range(tries[i], TRIES):
            try:
                reply, _, _ = backend.chat(args.model, args.effort, system, [{"role": "user", "content": msg}])
                ok, why = check_structured(reply, r["score"])
            except Exception as e:
                reply, ok, why = None, False, f"error {e!r}"[:200]
            results.append((t, reply, ok, why))
            if ok:
                break
        return i, results

    with ThreadPoolExecutor(args.workers) as ex, open(calls_path, "a") as cf:
        for n, (i, results) in enumerate(ex.map(one, jobs), 1):
            r = base[i]
            for t, reply, ok, why in results:
                cf.write(json.dumps({"row": i, "essay_id": r["essay_id"], "score": r["score"], "base_source":
                                     r["source"], "try": t, "verdict": "kept" if ok else "rejected", "reason": why,
                                     "reply": reply}) + "\n")
            cf.flush()
            if n % 100 == 0:
                print(f"[{n}/{len(jobs)}]", file=sys.stderr)

    calls = load_jsonl(calls_path)
    kept = {c["row"]: c for c in calls if c["verdict"] == "kept"}
    with open(out / "train.jsonl", "w") as f:
        for i, r in enumerate(base):
            if i in kept:
                f.write(json.dumps({"essay_id": r["essay_id"], "score": r["score"], "target":
                                    target_from(kept[i]["reply"], r["score"]), "source": f"structured-{r['source']}"})
                        + "\n")
    shutil.copy(base_dir / "order.txt", out / "order.txt")
    by, dropped = Counter(base[i]["score"] for i in kept), Counter(r["score"] for i, r in enumerate(base) if i not in kept)
    lines = ["# Structured re-targeting stats", "", f"Base examples: {len(base)}; kept: {len(kept)}; teacher calls: "
             f"{len(calls)}", "", "| Score | Kept | Dropped |", "|---|---|---|"]
    lines += [f"| {s} | {by[s]} | {dropped[s]} |" for s in range(1, 7)]
    lines += ["", "Rejections: " + ", ".join(f"{k} {v}" for k, v in
                                            Counter(c["reason"].split(" (")[0] for c in calls
                                                    if c["verdict"] != "kept").most_common())]
    (out / "stats.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
