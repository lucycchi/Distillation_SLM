# /// script
# requires-python = ">=3.10"
# dependencies = ["huggingface_hub"]
# ///
"""Score an essay eval set with a model and report agreement with the human graders.

  python eval.py --model lucycccc/qwen3-1.7b-essay-scorer \
      --eval-set hf://datasets/lucycccc/essay-scoring-distillation/eval_strat.jsonl    # one command, from nothing
  python eval.py --model <hf-repo-id> --revision <commit> --eval-set path/to/set.jsonl  # any local JSONL set
  python eval.py --on modal --model ... --eval-set ...                                  # on Modal instead of this GPU
  python eval.py --self-test                                                            # offline checks only

Runs on a local GPU with vLLM by default (scripts/pod_setup.sh installs it). The eval set is JSONL with essay_id, score
(the grader's 1-6) and full_text: a local path, or a file in a Hugging Face dataset repo given as
hf://datasets/<owner>/<name>/<file> (the published eval sets are byte-identical to the ones data/build_splits.py
writes, so their checksums match). Each run
writes results/eval/<model>__<set>__<time>/ with predictions.jsonl (one row per essay: id, true score, predicted
score, pass, full reply), metrics.json (metrics plus provenance: the model's resolved commit, the eval code's git
commit, the eval set's checksum, decoding settings) and metrics.md. Grading is code only: the last "Score: N" line
must equal the grader's score. Decoding is greedy with Qwen3 thinking turned off.
"""

import argparse
import datetime as dt
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import scoring

ROOT = Path(__file__).resolve().parent


def git_commit():
    try:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                             check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", "eval.py", "scoring.py", "modal_app.py"],
                                    cwd=ROOT, capture_output=True, text=True).stdout.strip())
        return sha + ("-dirty" if dirty else "")
    except Exception:
        return "unknown"


def read_eval_set(spec):
    """(raw bytes, set name, dataset commit or None) for a local path or hf://datasets/<owner>/<name>/<file>."""
    if spec.startswith("hf://datasets/"):
        from huggingface_hub import HfApi, hf_hub_download

        owner, name, filename = spec[len("hf://datasets/"):].split("/", 2)
        repo = f"{owner}/{name}"
        sha = HfApi().dataset_info(repo).sha
        path = hf_hub_download(repo, filename, repo_type="dataset", revision=sha)
        return Path(path).read_bytes(), Path(filename).stem, sha
    return Path(spec).read_bytes(), Path(spec).stem, None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", help="Hugging Face repo id, or a local model path")
    ap.add_argument("--revision", default="main", help="branch, tag or commit of the model repo")
    ap.add_argument("--eval-set", help="JSONL eval set: a local path or hf://datasets/<owner>/<name>/<file>")
    ap.add_argument("--on", choices=["local", "modal"], default="local", help="local GPU (default) or Modal")
    ap.add_argument("--limit", type=int, help="first N essays only (smoke runs)")
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--out", default=str(ROOT / "results" / "eval"))
    ap.add_argument("--code-commit", help="eval code commit to record when running outside the git checkout")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        sys.exit(1 if scoring.self_test() else 0)
    if not (args.model and args.eval_set):
        ap.error("--model and --eval-set are required")

    raw, set_name, set_commit = read_eval_set(args.eval_set)
    rows = [json.loads(l) for l in raw.decode().splitlines() if l.strip()][: args.limit]
    essays = [r["full_text"] for r in rows]
    print(f"Scoring {len(rows)} essays from {args.eval_set} with {args.model}@{args.revision} on {args.on}...",
          file=sys.stderr)

    if args.on == "modal":
        from modal_app import app, generate

        with app.run():
            out = generate.remote(args.model, args.revision, essays, args.max_tokens)
        sha, replies, gpu = out["resolved_revision"], out["replies"], out["gpu"]
    else:
        sha, replies = scoring.vllm_generate(args.model, args.revision, essays, max_tokens=args.max_tokens)
        gpu = "local"

    preds = []
    for r, reply in zip(rows, replies):
        p = scoring.parse_score(reply)
        preds.append({"essay_id": r["essay_id"], "score": r["score"], "pred": p, "pass": p == r["score"],
                      "reply": reply})
    m = scoring.metrics(preds)
    provenance = {
        "model": args.model, "revision_requested": args.revision, "revision_resolved": sha,
        "eval_set": args.eval_set, "eval_set_commit": set_commit,
        "eval_set_sha256": hashlib.sha256(raw).hexdigest(), "n": len(rows),
        "limit": args.limit, "eval_code_commit": args.code_commit or git_commit(),
        "system_prompt_sha256": hashlib.sha256(scoring.SYSTEM_PROMPT.encode()).hexdigest()[:16],
        "decoding": {"temperature": 0.0, "max_tokens": args.max_tokens, "enable_thinking": False},
        "backend": f"vllm on {gpu}", "time": dt.datetime.now().isoformat(timespec="seconds"),
    }
    run = Path(args.out) / f"{args.model.replace('/', '_')}__{set_name}__{dt.datetime.now():%Y%m%d-%H%M%S}"
    run.mkdir(parents=True, exist_ok=True)
    with open(run / "predictions.jsonl", "w") as f:
        for p in preds:
            f.write(json.dumps(p) + "\n")
    (run / "metrics.json").write_text(json.dumps({"metrics": m, "provenance": provenance}, indent=2))
    md = scoring.metrics_markdown(m, f"{args.model}@{(sha or args.revision)[:10]} on {set_name}")
    (run / "metrics.md").write_text(md + "\n")
    print(md)
    print(f"\nWrote {run}", file=sys.stderr)


if __name__ == "__main__":
    main()
