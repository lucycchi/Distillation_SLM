"""Side-by-side demo: the base Qwen3-1.7B and the tuned essay scorer score the same essay.

Runs on the GPU pod (see scripts/pod_setup.sh). Both models load once, then score each essay you give them with the
same prompt and greedy decoding as eval.py.

  python demo.py --paste                          # paste an essay (e.g. one a grader supplies), end with a line: END
  python demo.py --eval-id 273fb7d                # an essay from the eval sets, shown with the grader's score
  python demo.py --sample                         # one eval essay per score 1-6, then a summary table
  python demo.py --essay-file essay.txt
"""

import argparse
import json
import sys
import textwrap
import time
from pathlib import Path

import scoring

BASE = ("Qwen/Qwen3-1.7B", "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e")
TUNED = ("lucycccc/qwen3-1.7b-essay-scorer", "a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e")
ROOT = Path(__file__).resolve().parent
BOLD, DIM, GREEN, RED, YELLOW, RESET = "\033[1m", "\033[2m", "\033[32m", "\033[31m", "\033[33m", "\033[0m"


def load(model, revision):
    from vllm import LLM

    return LLM(model=model, revision=revision, max_model_len=4096, seed=0, gpu_memory_utilization=0.4)


def score(llm, essay):
    from vllm import SamplingParams

    out = llm.chat([scoring.messages(essay)], SamplingParams(temperature=0.0, max_tokens=512),
                   chat_template_kwargs={"enable_thinking": False}, use_tqdm=False)
    reply = out[0].outputs[0].text
    return scoring.parse_score(reply), reply


def mark(pred, truth):
    if truth is None or pred is None:
        return ""
    if pred == truth:
        return f" {GREEN}exact{RESET}"
    return f" {YELLOW}off by 1{RESET}" if abs(pred - truth) == 1 else f" {RED}off by {abs(pred - truth)}{RESET}"


def show(models, essay, truth=None, label=""):
    words = len(essay.split())
    print(f"\n{BOLD}{'=' * 88}{RESET}")
    print(f"{BOLD}Essay{(' ' + label) if label else ''}{RESET} {DIM}({words} words){RESET}")
    print(DIM + textwrap.shorten(" ".join(essay.split()), 420) + RESET)
    if truth is not None:
        print(f"{BOLD}Trained grader's score: {truth}{RESET}")
    results = {}
    for name, llm in models:
        pred, reply = score(llm, essay)
        results[name] = pred
        body = reply.strip().rsplit("Score", 1)[0].strip()
        print(f"\n{BOLD}{name}: Score {pred if pred is not None else '(none)'}{RESET}{mark(pred, truth)}")
        print(textwrap.fill(body, 88))
    return results


def read_paste():
    print(f"\n{BOLD}Paste the essay, then a line containing only END (Ctrl-D to quit):{RESET}")
    lines = []
    for line in sys.stdin:
        if line.strip() == "END":
            return "\n".join(lines)
        lines.append(line.rstrip("\n"))
    return "\n".join(lines) if lines else None


def eval_rows():
    rows = {}
    for name in ("eval_strat", "eval_natural"):
        p = ROOT / "data" / "essays" / f"{name}.jsonl"
        if p.exists():
            for l in open(p):
                r = json.loads(l)
                rows[r["essay_id"]] = r
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--paste", action="store_true")
    g.add_argument("--eval-id")
    g.add_argument("--sample", action="store_true")
    g.add_argument("--essay-file")
    ap.add_argument("--pause", type=float, default=0, help="seconds to wait after each essay (for recording)")
    args = ap.parse_args()

    models = [("Base Qwen3-1.7B", load(*BASE)), ("Tuned essay scorer", load(*TUNED))]
    if args.essay_file:
        show(models, Path(args.essay_file).read_text())
    elif args.eval_id:
        r = eval_rows()[args.eval_id]
        show(models, r["full_text"], r["score"], args.eval_id)
    elif args.sample:
        strat = [json.loads(l) for l in open(ROOT / "data" / "essays" / "eval_strat.jsonl")]
        picks = [next(r for r in strat if r["score"] == s) for s in range(1, 7)]
        table = []
        for r in picks:
            table.append((r["score"], show(models, r["full_text"], r["score"], r["essay_id"])))
            time.sleep(args.pause)
        print(f"\n{BOLD}Summary{RESET}\n  Grader  Base  Tuned")
        for truth, res in table:
            b, t = res["Base Qwen3-1.7B"], res["Tuned essay scorer"]
            print(f"  {truth:>6}  {b if b else '-':>4}  {t if t else '-':>5}")
    else:
        while (essay := read_paste()):
            show(models, essay)
            time.sleep(args.pause)


if __name__ == "__main__":
    main()
