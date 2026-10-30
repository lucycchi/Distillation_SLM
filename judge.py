# /// script
# requires-python = ">=3.10"
# dependencies = ["httpx"]
# ///
"""LLM-as-judge pass over an eval run: checks the written assessment, which code grading does not look at.

The spec's pass/fail is the exact score, graded by code in eval.py. This judge adds the two checks a score alone
cannot show, for every essay in a run:
  grounded    every claim the assessment makes about the essay is true of the essay (no invented quotes, topics,
              structure or length)
  consistent  the score the model gave follows from its own assessment
The judge is Gemini 3.8 Flash via OpenRouter, a different model family from the Claude teacher that wrote the
training data. Writes judge.jsonl (one verdict with reasoning per essay) and judge.md into the run folder.

  uv run judge.py results/eval/<run>/            # reads predictions.jsonl and the eval set named in metrics.json
"""

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
MODEL = "google/gemini-3.8-flash"

RUBRIC = """You are checking an automated essay scorer's output. Below is a student essay, then the scorer's \
assessment and score (1-6 holistic scale for US grade 6-12 persuasive or source-based essays).

Judge two things:
1. grounded: is every factual claim the assessment makes about THIS essay true? (Its content, quotations, \
structure, use of sources, errors, approximate length; an estimate within about 25% of the true word count is fine.) \
Opinions about quality are not factual claims. Fail it if it invents or misstates something.
2. consistent: does the score follow from the assessment's own description? (For example, an assessment describing \
a short, disorganized, error-filled essay with no position is not consistent with a 5.)

The essay has {words} words.

ESSAY:
{essay}

SCORER OUTPUT:
{reply}

Answer with JSON only: {{"grounded": true/false, "consistent": true/false, "reason": "<one or two sentences>"}}"""


def api_key():
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("OPENROUTER_API_KEY="):
            return line.split("=", 1)[1].strip().strip("'\"")
    sys.exit("OPENROUTER_API_KEY missing from .env")


def main():
    run = Path(sys.argv[1])
    meta = json.loads((run / "metrics.json").read_text())
    eval_set = ROOT / meta["provenance"]["eval_set"]
    essays = {json.loads(l)["essay_id"]: json.loads(l)["full_text"] for l in open(eval_set)}
    preds = [json.loads(l) for l in open(run / "predictions.jsonl")]
    client = httpx.Client(base_url="https://openrouter.ai/api/v1", timeout=300,
                          headers={"Authorization": f"Bearer {api_key()}"})

    def one(p):
        essay = essays[p["essay_id"]]
        prompt = RUBRIC.format(words=len(essay.split()), essay=essay.strip(), reply=p["reply"].strip())
        for attempt in range(3):
            try:
                r = client.post("/chat/completions", json={"model": MODEL, "reasoning": {"effort": "low"},
                                                           "messages": [{"role": "user", "content": prompt}]})
                r.raise_for_status()
                raw = r.json()["choices"][0]["message"]["content"] or ""
                v = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
                return {"essay_id": p["essay_id"], "score": p["score"], "pred": p["pred"],
                        "grounded": bool(v["grounded"]), "consistent": bool(v["consistent"]),
                        "reason": str(v.get("reason", "")), "judge": MODEL}
            except Exception as e:
                err = repr(e)[:200]
        return {"essay_id": p["essay_id"], "score": p["score"], "pred": p["pred"], "grounded": None,
                "consistent": None, "reason": f"judge error: {err}", "judge": MODEL}

    with ThreadPoolExecutor(10) as ex:
        verdicts = list(ex.map(one, preds))
    with open(run / "judge.jsonl", "w") as f:
        for v in verdicts:
            f.write(json.dumps(v) + "\n")
    ok = [v for v in verdicts if v["grounded"] is not None]
    g, c = sum(v["grounded"] for v in ok), sum(v["consistent"] for v in ok)
    both = sum(v["grounded"] and v["consistent"] for v in ok)
    md = (f"## LLM judge ({MODEL}) on {run.name}\n\n| Judged | Grounded | Consistent | Both | Judge errors |\n"
          f"|---|---|---|---|---|\n| {len(ok)} | {g / len(ok):.1%} | {c / len(ok):.1%} | {both / len(ok):.1%} | "
          f"{len(verdicts) - len(ok)} |\n")
    (run / "judge.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
