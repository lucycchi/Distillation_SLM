"""Build the v6 training set: v3 plus about 2,400 more graded essays, to extend the v3 data-efficiency curve.

v6 = v3 (2,943 essays, with its rewrites for scores 5 and 6)
   + v4add (519 middle-score teacher assessments, written for v4 and not used by v3)
   + v6rw  (the v6add teacher batch of new essays, plus one teacher rewrite for each new score-5 essay, as in v3)
The order file is v3's order followed by the new essays in a seeded shuffle, so v3 is exactly v6's first 2,943
essays and the curve stays nested. The training pool has no unused score-6 essays and only 218 unused 5s, so the new
essays are more middle-heavy than v3.

  uv run data/distill.py --name v6add --exclude-from v1,v2add,v4add --seed 1031 \
      --targets 1:445,2:371,3:280,4:527,5:218 --workers 12
  cp data/distill/v6add/sample.txt data/distill/v6add/order.txt
  uv run data/augment.py --base v6add --name v6rw --extra 5:1 --workers 12
  python3 data/build_v6.py
"""

import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "distill"
SEED = 1031


def load_jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def main():
    old = load_jsonl(D / "v3/train.jsonl")
    new = load_jsonl(D / "v4add/train.jsonl") + load_jsonl(D / "v6rw/train.jsonl")
    old_ids = set((D / "v3/order.txt").read_text().split())
    assert not old_ids & {r["essay_id"] for r in new}, "new essays overlap v3"
    new_ids = sorted({r["essay_id"] for r in new})
    random.Random(SEED).shuffle(new_ids)
    out = D / "v6"
    out.mkdir(exist_ok=True)
    with open(out / "train.jsonl", "w") as f:
        for r in old + new:
            f.write(json.dumps(r) + "\n")
    (out / "order.txt").write_text((D / "v3/order.txt").read_text() + "".join(e + "\n" for e in new_ids))
    essays = Counter(r["score"] for r in {r["essay_id"]: r for r in old + new}.values())
    lines = ["# v6 training set", "", f"Essays: {len(old_ids) + len(new_ids)} (v3 {len(old_ids)}, new {len(new_ids)}); "
             f"examples: {len(old) + len(new)}", "Essays by score: " + ", ".join(f"{s}: {essays[s]}" for s in sorted(essays))]
    (out / "stats.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
