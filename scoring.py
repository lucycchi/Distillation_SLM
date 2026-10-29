"""Shared pieces of the essay-scoring behavior: the student prompt, the score parser and the metrics.

eval.py, the data pipeline and the training script all import from here, so the base model, the tuned model and the
teacher filter see the same prompt and the same grading rule. See BEHAVIOR_SPEC.md.
"""

import math
import re
from collections import Counter, defaultdict

SYSTEM_PROMPT = """You score essays written by US students in grades 6-12 in response to a persuasive or \
source-based writing prompt. Read the essay, write a two-to-four sentence assessment of what drives its score, then \
end with exactly one line: "Score: N", where N is the holistic score from 1 (lowest) to 6 (highest)."""

USER_TEMPLATE = "Essay:\n\n{essay}"

SCORE_RE = re.compile(r"Score\W*\s*([1-6])\b", re.I)


def messages(essay):
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": USER_TEMPLATE.format(essay=essay.strip())}]


def parse_score(reply):
    """The last 'Score: N' in the reply, or None. Same rule as the prompt-ceiling screen."""
    found = SCORE_RE.findall(reply or "")
    return int(found[-1]) if found else None


def qwk(pairs, k=6):
    """Quadratic weighted kappa between integer truth and prediction, both 1..k."""
    n = len(pairs)
    if n == 0:
        return float("nan")
    obs = Counter(pairs)
    ht, hp = Counter(t for t, _ in pairs), Counter(p for _, p in pairs)
    num = sum(obs[(i, j)] * (i - j) ** 2 for i in range(1, k + 1) for j in range(1, k + 1))
    den = sum(ht[i] * hp[j] / n * (i - j) ** 2 for i in range(1, k + 1) for j in range(1, k + 1))
    return 1 - num / den if den else float("nan")


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - r) / d), min(1.0, (c + r) / d))


def metrics(rows):
    """rows: dicts with 'score' (truth) and 'pred' (int or None). A missing prediction counts as wrong everywhere;
    kappa is computed on rows with a prediction and the count of format failures is reported beside it."""
    n = len(rows)
    exact = sum(r["pred"] == r["score"] for r in rows)
    within = sum(r["pred"] is not None and abs(r["pred"] - r["score"]) <= 1 for r in rows)
    pairs = [(r["score"], r["pred"]) for r in rows if r["pred"] is not None]
    by_true = defaultdict(Counter)
    for r in rows:
        by_true[r["score"]][r["pred"] if r["pred"] is not None else "none"] += 1
    lo, hi = wilson(exact, n)
    return {
        "n": n,
        "exact": exact / n if n else 0.0,
        "exact_ci95": [lo, hi],
        "within_one": within / n if n else 0.0,
        "qwk": qwk(pairs),
        "format_failures": n - len(pairs),
        "mean_pred_minus_true": (sum(p - t for t, p in pairs) / len(pairs)) if pairs else float("nan"),
        "by_true_score": {str(t): {str(k): v for k, v in sorted(c.items(), key=lambda kv: str(kv[0]))}
                          for t, c in sorted(by_true.items())},
    }


def metrics_markdown(m, title):
    lines = [f"## {title}", "",
             "| Essays | Exact (95% CI) | Within one point | Kappa (QWK) | Mean predicted minus true | Format failures |",
             "|---|---|---|---|---|---|",
             f"| {m['n']} | {m['exact']:.1%} ({m['exact_ci95'][0]:.0%}-{m['exact_ci95'][1]:.0%}) | "
             f"{m['within_one']:.1%} | {m['qwk']:.3f} | {m['mean_pred_minus_true']:+.2f} | {m['format_failures']} |",
             "", "Predicted score by true score:", ""]
    for t, c in m["by_true_score"].items():
        lines.append(f"- true {t}: " + ", ".join(f"{k}: {v}" for k, v in c.items()))
    return "\n".join(lines)


def resolve_revision(model, revision):
    """The commit hash a Hugging Face repo id and revision point to, or None for a local path."""
    import os

    if os.path.isdir(model):
        return None
    from huggingface_hub import HfApi

    return HfApi().model_info(model, revision=revision).sha


def vllm_generate(model, revision, essays, max_tokens=512, max_model_len=4096):
    """Greedy replies for each essay with Qwen3 thinking turned off. Returns (resolved commit, replies)."""
    from vllm import LLM, SamplingParams

    sha = resolve_revision(model, revision)
    llm = LLM(model=model, revision=sha, max_model_len=max_model_len, seed=0)
    outs = llm.chat([messages(e) for e in essays], SamplingParams(temperature=0.0, max_tokens=max_tokens),
                    chat_template_kwargs={"enable_thinking": False})
    return sha, [o.outputs[0].text for o in outs]


def self_test():
    failed = 0
    cases = [("Strong evidence.\nScore: 5", 5), ("**Score:** 3", 3), ("Score: 4 at first... Score: 2", 2),
             ("I'd give it a 3.", None), ("Score: 7", None), ("", None)]
    for reply, want in cases:
        got = parse_score(reply)
        failed += got != want
        print(f"{'ok ' if got == want else 'BAD'} parse {reply!r} -> {got}, want {want}")
    rows = [{"score": 1, "pred": 1}, {"score": 2, "pred": 3}, {"score": 6, "pred": None}, {"score": 4, "pred": 4}]
    m = metrics(rows)
    checks = [(m["exact"], 0.5), (m["within_one"], 0.75), (m["format_failures"], 1)]
    for got, want in checks:
        failed += abs(got - want) > 1e-9
        print(f"{'ok ' if abs(got - want) <= 1e-9 else 'BAD'} metric {got} want {want}")
    assert abs(qwk([(1, 1), (3, 3), (6, 6)]) - 1) < 1e-9
    return failed


if __name__ == "__main__":
    raise SystemExit(1 if self_test() else 0)
