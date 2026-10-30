# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic", "textstat", "sqlglot", "httpx", "pyarrow"]
# ///
"""Score a whole eval set with a frontier model under the best prompt from the prompt-ceiling ablation (the
calibration-facts prompt, `essay-calib` in screen_kaggle.py), and write results in eval.py's format so the frontier
and tuned models are compared on the same essays with the same metrics.

  uv run screen/frontier_eval.py --model claude-opus-5-5 --eval-set data/essays/eval_strat.jsonl
  uv run screen/frontier_eval.py --codex --model gpt-6-sol --eval-set data/essays/eval_strat.jsonl
"""

import argparse
import datetime as dt
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "screen")]
import scoring  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--eval-set", required=True)
    ap.add_argument("--codex", action="store_true")
    ap.add_argument("--workers", type=int, default=10)
    args = ap.parse_args()

    import screen
    import screen_kaggle as k

    if args.codex:
        from screen_ideas import CodexBackend

        backend = CodexBackend()
    else:
        backend = screen.ClaudeCodeBackend()
    system = k.ESSAY_CALIB.format(anchors=k.ANCHOR_TEXT)
    raw = Path(args.eval_set).read_bytes()
    rows = [json.loads(l) for l in raw.decode().splitlines() if l.strip()]

    def one(r):
        try:
            reply, _, _ = backend.chat(args.model, args.effort, system,
                                       [{"role": "user", "content": k.ESSAY_USER.format(full_text=r["full_text"].strip())}])
        except Exception as e:
            reply = f"(error: {e!r})"
        p = scoring.parse_score(reply)
        return {"essay_id": r["essay_id"], "score": r["score"], "pred": p, "pass": p == r["score"], "reply": reply}

    print(f"Scoring {len(rows)} essays with {args.model} (calibration prompt)...", file=sys.stderr)
    with ThreadPoolExecutor(args.workers) as ex:
        preds = list(ex.map(one, rows))
    m = scoring.metrics(preds)
    set_name = Path(args.eval_set).stem
    run = ROOT / "results" / "eval" / f"frontier_{args.model}__{set_name}__{dt.datetime.now():%Y%m%d-%H%M%S}"
    run.mkdir(parents=True, exist_ok=True)
    with open(run / "predictions.jsonl", "w") as f:
        for p in preds:
            f.write(json.dumps(p) + "\n")
    prov = {"model": args.model, "prompt": "essay-calib (screen/screen_kaggle.py)", "effort": args.effort,
            "backend": "codex" if args.codex else "claude-code", "eval_set": args.eval_set,
            "eval_set_sha256": hashlib.sha256(raw).hexdigest(), "n": len(rows),
            "system_prompt_sha256": hashlib.sha256(system.encode()).hexdigest()[:16],
            "time": dt.datetime.now().isoformat(timespec="seconds")}
    (run / "metrics.json").write_text(json.dumps({"metrics": m, "provenance": prov}, indent=2))
    md = scoring.metrics_markdown(m, f"{args.model} (calibration prompt) on {set_name}")
    (run / "metrics.md").write_text(md + "\n")
    print(md)


if __name__ == "__main__":
    main()
