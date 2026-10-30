"""Build preference pairs for DPO from teacher replies already on disk: no new teacher calls, no new inputs.

For each training essay, the teacher's filter-pass reply (written without the grader's score) that missed the score by
exactly one point is the rejected reply; the answer-key assessment the v3 student was trained on for the same essay is
the chosen reply. Both are teacher text about the same essay and pass the same length checks, so the main difference
the pair carries is the score, and the reasoning that leads to it. Pairs teach "this score, not the neighbouring one".

Writes data/distill/dpo/pairs.jsonl (essay_id, score, rejected_score, chosen, rejected) and stats.md.

  python3 data/build_dpo.py
"""

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "data")]
from distill import check, load_jsonl, target_from  # noqa: E402

CALLS = ["data/distill/v1/teacher_calls.jsonl", "data/distill/v2add/teacher_calls.jsonl"]


def main():
    chosen = {}
    for r in load_jsonl(ROOT / "data/distill/v3/train.jsonl"):
        if not r["source"].startswith("rewrite"):
            chosen.setdefault(r["essay_id"], r)
    pairs, skipped = [], Counter()
    for c in (c for f in CALLS for c in load_jsonl(ROOT / f)):
        if c["pass"] != "filter" or c["essay_id"] not in chosen or c["pred"] is None:
            continue
        good = chosen[c["essay_id"]]
        if abs(c["pred"] - good["score"]) != 1:
            skipped["not off by one"] += 1
            continue
        ok, why, _ = check(c["reply"], c["pred"], False)
        if not ok:
            skipped[why.split(" (")[0]] += 1
            continue
        pairs.append({"essay_id": c["essay_id"], "score": good["score"], "rejected_score": c["pred"],
                      "chosen": good["target"], "rejected": target_from(c["reply"], c["pred"])})
    out = ROOT / "data/distill/dpo"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "pairs.jsonl", "w") as f:
        for p in pairs:
            f.write(json.dumps(p) + "\n")
    by = Counter((p["score"], "high" if p["rejected_score"] > p["score"] else "low") for p in pairs)
    lines = ["# DPO preference pairs", "", f"Pairs: {len(pairs)}", "", "| True score | Rejected one higher | "
             "Rejected one lower |", "|---|---|---|"]
    lines += [f"| {s} | {by[(s, 'high')]} | {by[(s, 'low')]} |" for s in range(1, 7)]
    lines += ["", "Skipped: " + ", ".join(f"{k} {v}" for k, v in skipped.most_common())]
    (out / "stats.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
