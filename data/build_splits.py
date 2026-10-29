# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Build the frozen essay splits for the essay-scoring project.

Source: Learning Agency Lab Automated Essay Scoring 2.0 training set (17,307 essays, holistic scores 1-6), from the
Hugging Face copy jatinmehra/Automated-Essay-Scoring-2.0 pinned at revision REVISION (CC BY-NC 4.0). The essay IDs of
every split are committed in data/splits/; the essay texts are written to data/essays/ (git-ignored) so the data is
not redistributed from this repo.

Splits (disjoint):
  ablation30    the 30 essays (5 per score) of the prompt-ceiling ablation, recomputed with the screen's seed and
                checked against the IDs in the ablation transcripts
  anchors       the 6 anchor essays shown in the few-shot, structured and calibration prompts
  eval_strat    30 essays per score (180): ablation30 plus 25 more per score, so every score level is tested
  eval_natural  300 essays drawn at random from the rest, so the score mix matches real data (mostly 2-4)
  train_pool    everything else; training sets are drawn only from here

  uv run data/build_splits.py            # download (if needed), build, verify, write ids and jsonl
  uv run data/build_splits.py --check    # rebuild and confirm the committed id files match
"""

import csv
import hashlib
import json
import random
import sys
import urllib.request
from collections import Counter
from pathlib import Path

REVISION = "2a3940ab7441026bd9c7f9595823aa24dfabd9f9"
URL = f"https://huggingface.co/datasets/jatinmehra/Automated-Essay-Scoring-2.0/resolve/{REVISION}/train.csv"
SHA256 = "a7dec02404eca96fd056b395b4cfc3edb82b04c84a7e9bd25ed0174fcebe1ee8"
SCREEN_SEED = 7  # seed of screen/screen_kaggle.py essay_split(); do not change
SPLIT_SEED = 20261029
PER_SCORE_STRAT = 30
N_NATURAL = 300

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw" / "aes2_train.csv"
SPLITS = ROOT / "splits"
ESSAYS = ROOT / "essays"
ABLATION_RESULTS = ROOT.parent / "screen" / "results" / "kaggle-opus"

csv.field_size_limit(10**9)


def fetch():
    if not RAW.exists():
        RAW.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading {URL}", file=sys.stderr)
        urllib.request.urlretrieve(URL, RAW)
    digest = hashlib.sha256(RAW.read_bytes()).hexdigest()
    if digest != SHA256:
        sys.exit(f"checksum mismatch for {RAW}: {digest}")
    return list(csv.DictReader(open(RAW)))


def screen_split(rows):
    """Same procedure as screen_kaggle.essay_split(): five tests and one anchor per score."""
    rng = random.Random(SCREEN_SEED)
    tests, anchors = [], []
    for s in "123456":
        pool = [r for r in rows if r["score"] == s]
        rng.shuffle(pool)
        tests += pool[:5]
        rest = [r for r in pool[5:] if 200 <= len(r["full_text"].split()) <= 450] or pool[5:]
        anchors.append(rest[0])
    return tests, anchors


def build(rows):
    ablation, anchors = screen_split(rows)
    used = {r["essay_id"] for r in ablation + anchors}
    rng = random.Random(SPLIT_SEED)
    strat = list(ablation)
    for s in "123456":
        pool = sorted((r for r in rows if r["score"] == s and r["essay_id"] not in used), key=lambda r: r["essay_id"])
        strat += rng.sample(pool, PER_SCORE_STRAT - 5)
    used |= {r["essay_id"] for r in strat}
    rest = sorted((r for r in rows if r["essay_id"] not in used), key=lambda r: r["essay_id"])
    natural = rng.sample(rest, N_NATURAL)
    used |= {r["essay_id"] for r in natural}
    train = [r for r in rest if r["essay_id"] not in used]
    return {"ablation30": ablation, "anchors": anchors, "eval_strat": strat, "eval_natural": natural,
            "train_pool": train}


def verify(splits, n_rows):
    ids = {name: [r["essay_id"] for r in rs] for name, rs in splits.items()}
    assert set(ids["ablation30"]) <= set(ids["eval_strat"])
    others = ["anchors", "eval_strat", "eval_natural", "train_pool"]
    for i, a in enumerate(others):
        for b in others[i + 1:]:
            assert not set(ids[a]) & set(ids[b]), f"{a} and {b} overlap"
    assert sum(len(ids[n]) for n in others) == n_rows
    texts = {}
    for n in others:
        for r in splits[n]:
            assert r["full_text"].strip() not in texts, f"duplicate text across splits: {r['essay_id']}"
            texts[r["full_text"].strip()] = n
    if ABLATION_RESULTS.exists():
        seen = {json.loads(l)["case"] for f in ABLATION_RESULTS.glob("*.jsonl") for l in open(f)
                if json.loads(l)["candidate"].startswith("essay")}
        assert seen == set(ids["ablation30"]), "ablation30 does not match the ablation transcripts"
        print("ablation30 matches the essay IDs in the ablation transcripts", file=sys.stderr)


def main():
    rows = fetch()
    splits = build(rows)
    verify(splits, len(rows))
    SPLITS.mkdir(exist_ok=True)
    if "--check" in sys.argv:
        bad = [n for n, rs in splits.items()
               if (SPLITS / f"{n}.txt").read_text().split() != [r["essay_id"] for r in rs]]
        sys.exit(f"id files differ: {bad}" if bad else 0)
    ESSAYS.mkdir(exist_ok=True)
    for name, rs in splits.items():
        (SPLITS / f"{name}.txt").write_text("".join(r["essay_id"] + "\n" for r in rs))
        with open(ESSAYS / f"{name}.jsonl", "w") as f:
            for r in rs:
                f.write(json.dumps({"essay_id": r["essay_id"], "score": int(r["score"]),
                                    "full_text": r["full_text"]}) + "\n")
        print(f"{name:13s} {len(rs):6d}  scores {dict(sorted(Counter(r['score'] for r in rs).items()))}")


if __name__ == "__main__":
    main()
