"""Score each essay by vote over several sampled replies instead of one greedy reply. Runs on the GPU pod.

  python vote.py --model lucycccc/qwen3-1.7b-essay-scorer --revision a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e \
      --eval-set data/essays/eval_natural.jsonl --samples 5 --temperature 0.7

The model writes --samples replies per essay at --temperature (Qwen3 thinking off, as in eval.py). Two votes are
scored with the same metrics as eval.py: "mode" (the most common score; a tie goes to the tied score nearest the
median) and "median" (the median score, rounded half up). Replies with no score line are left out of the vote.
Writes results/eval/<model>__<set>__vote<N>__<time>/ with predictions.jsonl, metrics.json and metrics.md.
"""

import argparse
import json
import math
import statistics
import time
from collections import Counter
from pathlib import Path

import scoring

ROOT = Path(__file__).resolve().parent


def mode_vote(scores):
    counts = Counter(scores)
    top = max(counts.values())
    med = statistics.median(scores)
    return min((s for s, c in counts.items() if c == top), key=lambda s: (abs(s - med), s))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--revision", default="main")
    ap.add_argument("--eval-set", required=True)
    ap.add_argument("--samples", type=int, default=5)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--out", default=str(ROOT / "results" / "eval"))
    ap.add_argument("--code-commit", default="unknown")
    args = ap.parse_args()

    from vllm import LLM, SamplingParams

    rows = [json.loads(l) for l in open(args.eval_set) if l.strip()]
    sha = scoring.resolve_revision(args.model, args.revision)
    llm = LLM(model=args.model, revision=sha, max_model_len=4096, seed=0)
    outs = llm.chat([scoring.messages(r["full_text"]) for r in rows],
                    SamplingParams(n=args.samples, temperature=args.temperature, max_tokens=args.max_tokens, seed=0),
                    chat_template_kwargs={"enable_thinking": False})

    preds = {"mode": [], "median": []}
    records = []
    for r, o in zip(rows, outs):
        scores = [s for s in (scoring.parse_score(c.text) for c in o.outputs) if s is not None]
        votes = {"mode": mode_vote(scores) if scores else None,
                 "median": math.floor(statistics.median(scores) + 0.5) if scores else None}
        for k, v in votes.items():
            preds[k].append({"essay_id": r["essay_id"], "score": r["score"], "pred": v, "pass": v == r["score"]})
        records.append({"essay_id": r["essay_id"], "score": r["score"], "samples": scores, **votes})

    name = f"{args.model.strip('/').replace('/', '_')}__{Path(args.eval_set).stem}__vote{args.samples}__" \
           f"{time.strftime('%Y%m%d-%H%M%S')}"
    run = Path(args.out) / name
    run.mkdir(parents=True, exist_ok=True)
    with open(run / "predictions.jsonl", "w") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")
    metrics = {k: scoring.metrics(v) for k, v in preds.items()}
    meta = {"model": args.model, "revision": sha, "eval_set": args.eval_set, "samples": args.samples,
            "temperature": args.temperature, "code_commit": args.code_commit}
    (run / "metrics.json").write_text(json.dumps({**meta, "metrics": metrics}, indent=2))
    md = [f"# Vote over {args.samples} samples at temperature {args.temperature}: {args.model}@{(sha or '')[:10]} on "
          f"{Path(args.eval_set).stem}", ""]
    for k, m in metrics.items():
        md += [scoring.metrics_markdown(m, f"{k} vote"), ""]
    (run / "metrics.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
