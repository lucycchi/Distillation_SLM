# /// script
# requires-python = ">=3.10"
# dependencies = ["httpx"]
# ///
"""Judge the teacher's training targets by source: filter pass vs answer-key pass.

Question: did regenerating with the grader's score as an answer key teach the student to justify a score rather than
read the essay? If so, answer-key targets should be less grounded than filter-pass targets at the same true score.
Uses judge.py's rubric and model (Gemini 3.8 Flash) unchanged. Samples up to N targets per (true score, source) with a
fixed seed, because answer-key targets are concentrated at scores 1, 5 and 6.

  uv run scripts/judge_targets.py [--n 40] [--data data/distill/v3/train.jsonl] [--out results/judge_targets/v3]
"""

import argparse
import json
import random
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from judge import MODEL, RUBRIC, api_key  # noqa: E402

COUNT_RE = re.compile(r"(\d[\d,]*)\s*(?:-|to|–)?\s*(?:\d[\d,]*)?\s*words", re.I)


def length_claim_error(target, words):
    m = COUNT_RE.search(target)
    if not m:
        return None
    return abs(int(m.group(1).replace(",", "")) - words) / words


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--data", default="data/distill/v3/train.jsonl")
    ap.add_argument("--out", default="results/judge_targets/v3")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    essays = {}
    for l in open(ROOT / "data/essays/train_pool.jsonl"):
        r = json.loads(l)
        essays[r["essay_id"]] = r["full_text"]
    rows = [json.loads(l) for l in open(ROOT / a.data)]
    groups = defaultdict(list)
    for r in rows:
        if r["source"] in ("filter", "answer_key"):
            groups[(r["score"], r["source"])].append(r)
    rng = random.Random(a.seed)
    sample = []
    for key in sorted(groups):
        g = groups[key]
        sample += rng.sample(g, min(a.n, len(g)))

    client = httpx.Client(base_url="https://openrouter.ai/api/v1", timeout=300,
                          headers={"Authorization": f"Bearer {api_key()}"})

    def one(r):
        essay = essays[r["essay_id"]]
        words = len(essay.split())
        prompt = RUBRIC.format(words=words, essay=essay.strip(), reply=r["target"].strip())
        base = {"essay_id": r["essay_id"], "score": r["score"], "source": r["source"], "words": words,
                "length_err": length_claim_error(r["target"], words), "judge": MODEL}
        err = ""
        for _ in range(3):
            try:
                resp = client.post("/chat/completions", json={"model": MODEL, "reasoning": {"effort": "low"},
                                                              "messages": [{"role": "user", "content": prompt}]})
                resp.raise_for_status()
                raw = resp.json()["choices"][0]["message"]["content"] or ""
                v = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
                return {**base, "grounded": bool(v["grounded"]), "consistent": bool(v["consistent"]),
                        "reason": str(v.get("reason", ""))}
            except Exception as e:
                err = repr(e)[:200]
        return {**base, "grounded": None, "consistent": None, "reason": f"judge error: {err}"}

    with ThreadPoolExecutor(10) as ex:
        verdicts = list(ex.map(one, sample))
    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "judge.jsonl", "w") as f:
        for v in verdicts:
            f.write(json.dumps(v) + "\n")
    print(f"{len(verdicts)} judged, {sum(v['grounded'] is None for v in verdicts)} errors -> {out}")


if __name__ == "__main__":
    main()
