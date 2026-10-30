# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic", "textstat", "sqlglot"]
# ///
"""Teacher rewrites for rare top scores: fresh, varied assessments instead of repeated copies.

For each essay in a base training set whose grader score is in --extra (default 6:2,5:1), the teacher writes that many
new assessments with the grader's score as an answer key. Each rewrite takes a different angle and says what puts the
essay at its score rather than one point lower. Every rewrite passes the same checks as data/distill.py (score
matches, 1-6 sentences, at most 150 words, no mention of a given score).

Writes data/distill/<name>/:
  rewrite_calls.jsonl  every teacher reply with its verdict (no essay text)
  rewrites.jsonl       kept rewrites: essay_id, score, target, source "rewrite-<k>"
  train.jsonl          the base training set plus the kept rewrites
  order.txt            copied from the base set (rewrites follow their essay)

  uv run data/augment.py --base v2 --name v3 --extra 6:2,5:1 --workers 12
  uv run data/augment.py --base v3 --name v5 --extra 2:1,3:1,4:1 --both-neighbors --workers 12
"""

import argparse
import json
import shutil
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "data"), str(ROOT / "screen")]
import scoring  # noqa: E402
from distill import check, load_jsonl, target_from, teacher_system  # noqa: E402

ANGLES = ["Lead with the development of ideas and how evidence is used and explained.",
          "Lead with organization, coherence, and control of language and mechanics."]


def rewrite_message(essay, score, k, both=False):
    """both=True contrasts with both neighbouring scores ("a 3 rather than a 2 or a 4"); otherwise only the lower one."""
    near = [s for s in (score - 1, score + 1) if 1 <= s <= 6] if both else [s for s in (score - 1,) if s >= 1]
    lower = f" rather than a {' or a '.join(map(str, near))}" if near else ""
    return (scoring.USER_TEMPLATE.format(essay=essay.strip()) +
            f"\n\nThis essay's correct holistic score is {score}. Write an assessment that explains why it earns a "
            f"{score}{lower}, naming the specific features that put it at this level. {ANGLES[k % len(ANGLES)]} "
            f"Keep it to two to four sentences and under 110 words. "
            f"Write in your own voice as the scorer: do not mention that the score was given to you, graders, or any "
            f"disagreement. End with exactly one line: \"Score: {score}\".")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="v2")
    ap.add_argument("--name", default="v3")
    ap.add_argument("--extra", default="6:2,5:1", help="extra rewrites per essay by score")
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--both-neighbors", action="store_true",
                    help="contrast with the score above as well as below (for middle scores)")
    args = ap.parse_args()

    import screen

    backend = screen.ClaudeCodeBackend()
    base_dir, out = ROOT / "data" / "distill" / args.base, ROOT / "data" / "distill" / args.name
    out.mkdir(parents=True, exist_ok=True)
    extra = {int(k): int(v) for k, v in (kv.split(":") for kv in args.extra.split(","))}
    base = load_jsonl(base_dir / "train.jsonl")
    essays = {r["essay_id"]: r["full_text"] for r in load_jsonl(ROOT / "data" / "essays" / "train_pool.jsonl")}
    system = teacher_system(load_jsonl(ROOT / "data" / "essays" / "anchors.jsonl"))
    calls_path, rw_path = out / "rewrite_calls.jsonl", out / "rewrites.jsonl"
    done = {(c["essay_id"], c["k"]) for c in load_jsonl(calls_path)} if calls_path.exists() else set()
    jobs = [(r, k) for r in base for k in range(extra.get(r["score"], 0)) if (r["essay_id"], k) not in done]
    print(f"{len(jobs)} rewrites to write with {args.model}", file=sys.stderr)

    def one(job):
        r, k = job
        try:
            reply, _, _ = backend.chat(args.model, args.effort, system,
                                       [{"role": "user", "content": rewrite_message(essays[r["essay_id"]], r["score"], k, args.both_neighbors)}])
        except Exception as e:
            return r, k, None, False, f"error {e!r}"[:200]
        ok, why, _ = check(reply, r["score"], True)
        return r, k, reply, ok, why

    with ThreadPoolExecutor(args.workers) as ex, open(calls_path, "a") as cf, open(rw_path, "a") as rf:
        for n, (r, k, reply, ok, why) in enumerate(ex.map(one, jobs), 1):
            cf.write(json.dumps({"essay_id": r["essay_id"], "score": r["score"], "k": k, "verdict":
                                 "kept" if ok else "rejected", "reason": why, "reply": reply}) + "\n")
            if ok:
                rf.write(json.dumps({"essay_id": r["essay_id"], "score": r["score"],
                                     "target": target_from(reply, r["score"]), "source": f"rewrite-{k}"}) + "\n")
            cf.flush()
            rf.flush()
            if n % 100 == 0:
                print(f"[{n}/{len(jobs)}]", file=sys.stderr)

    rewrites = load_jsonl(rw_path)
    with open(out / "train.jsonl", "w") as f:
        for r in base + rewrites:
            f.write(json.dumps(r) + "\n")
    shutil.copy(base_dir / "order.txt", out / "order.txt")
    calls = load_jsonl(calls_path)
    tried, kept = Counter(c["score"] for c in calls), Counter(c["score"] for c in calls if c["verdict"] == "kept")
    lines = ["# Teacher rewrite stats", "", "| Score | Kept / tried |", "|---|---|"]
    lines += [f"| {s} | {kept[s]} / {tried[s]} |" for s in sorted(tried)]
    lines += ["", f"Base examples: {len(base)}; rewrites kept: {len(rewrites)}; total: {len(base) + len(rewrites)}",
              "Rejections: " + ", ".join(f"{k} {v}" for k, v in
                                         Counter(c["reason"] for c in calls if c["verdict"] != "kept").most_common())]
    (out / "stats.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
