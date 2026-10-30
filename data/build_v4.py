# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic", "textstat", "sqlglot"]
# ///
"""Build the v4 training set: a score mix between balanced and real, with no numeric word counts in the targets.

Two data changes from v3:
  mix     one assessment per essay, with scores weighted by the square root of their real share (1: 360, 2: 720,
          3: 810, 4: 660, 5: 330, 6: every one of the 109), instead of v3's 36% score-5 mix. Essays come from v1, v2
          and the v4add teacher batch of middle scores; v3's extra rewrites are not used.
  length  the student cannot count words, so targets that state a number of words are rewritten by the teacher
          (Claude Sonnet 5.5) to describe length in words instead, given the essay's true length band. Code checks
          that no word count is left and that the score line is unchanged.
The order file interleaves scores so every prefix (the nested subsets for the data-efficiency curve) has about the
same score mix.

Writes data/distill/v4/: train.jsonl, order.txt, rewrite_calls.jsonl, stats.md.

  uv run data/build_v4.py --workers 12
"""

import argparse
import json
import random
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "screen")]
import scoring  # noqa: E402

TARGETS = {1: 360, 2: 720, 3: 810, 4: 660, 5: 330, 6: 109}
SEED = 1104
COUNT_RE = re.compile(r"\b\d[\d,]*\s*(?:-|to|–)?\s*(?:\d[\d,]*\s*)?words?\b", re.I)

REWRITE = """Below is an assessment of a student essay. Rewrite it so it states no number of words or other numeric \
length estimate. Where it mentions length, describe it in words instead; the essay is {band} ({hint}). Keep every \
other sentence, claim and the final "Score: N" line exactly as they are. Reply with the rewritten assessment only.

ASSESSMENT:
{target}"""


def band(words):
    if words < 250:
        return "very short", "under 250 words"
    if words < 400:
        return "short", "250-400 words"
    if words < 600:
        return "of moderate length", "400-600 words"
    if words < 800:
        return "long", "600-800 words"
    return "very long", "over 800 words"


def load_jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def compose():
    rows = [r for r in load_jsonl(ROOT / "data/distill/v3/train.jsonl") if not r["source"].startswith("rewrite")]
    rows += load_jsonl(ROOT / "data/distill/v4add/train.jsonl")
    by = {}
    for r in rows:
        by.setdefault(r["score"], {}).setdefault(r["essay_id"], r)  # one assessment per essay
    rng = random.Random(SEED)
    picked = {}
    for s, n in TARGETS.items():
        pool = sorted(by[s].values(), key=lambda r: r["essay_id"])
        picked[s] = rng.sample(pool, min(n, len(pool)))
    # Interleave: each row's place is its position within its score as a fraction, so prefixes keep the mix.
    order = sorted(((i + 0.5) / len(rs), s, r["essay_id"]) for s, rs in picked.items() for i, r in enumerate(rs))
    return [r for rs in picked.values() for r in rs], [eid for _, _, eid in order]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()

    import screen

    backend = screen.ClaudeCodeBackend()
    out = ROOT / "data/distill/v4"
    out.mkdir(parents=True, exist_ok=True)
    rows, order = compose()
    words = {r["essay_id"]: len(r["full_text"].split()) for r in load_jsonl(ROOT / "data/essays/train_pool.jsonl")}
    calls_path = out / "rewrite_calls.jsonl"
    done = {c["essay_id"]: c for c in load_jsonl(calls_path)} if calls_path.exists() else {}
    todo = [r for r in rows if COUNT_RE.search(r["target"]) and r["essay_id"] not in done]
    print(f"{len(rows)} examples; {len(todo)} targets to rewrite", file=sys.stderr)

    def one(r):
        b, hint = band(words[r["essay_id"]])
        try:
            reply, _, _ = backend.chat(args.model, "low", "You edit text precisely and change nothing else.",
                                       [{"role": "user", "content": REWRITE.format(band=b, hint=hint,
                                                                                   target=r["target"])}])
        except Exception as e:
            return r, None, f"error {e!r}"[:200]
        reply = reply.strip()
        if COUNT_RE.search(reply):
            return r, reply, "still states a word count"
        if scoring.parse_score(reply) != r["score"]:
            return r, reply, "score changed"
        body = reply.rsplit("Score", 1)[0].strip()
        if len(body.split()) > 150 or len(body.split()) < 15:
            return r, reply, "length"
        return r, f"{body}\n\nScore: {r['score']}", "kept"

    with ThreadPoolExecutor(args.workers) as ex, open(calls_path, "a") as cf:
        for n, (r, reply, why) in enumerate(ex.map(one, todo), 1):
            c = {"essay_id": r["essay_id"], "score": r["score"], "before": r["target"], "after": reply, "verdict": why}
            done[r["essay_id"]] = c
            cf.write(json.dumps(c) + "\n")
            cf.flush()
            if n % 100 == 0:
                print(f"[{n}/{len(todo)}]", file=sys.stderr)

    final, dropped = [], 0
    for r in rows:
        c = done.get(r["essay_id"])
        if c is None:
            final.append(r)
        elif c["verdict"] == "kept":
            final.append({**r, "target": c["after"], "source": r["source"] + "+nocount"})
        else:
            dropped += 1
    kept_ids = {r["essay_id"] for r in final}
    with open(out / "train.jsonl", "w") as f:
        for r in final:
            f.write(json.dumps(r) + "\n")
    (out / "order.txt").write_text("".join(e + "\n" for e in order if e in kept_ids))
    mix = Counter(r["score"] for r in final)
    verdicts = Counter(c["verdict"] for c in done.values())
    lines = ["# v4 training set", "", f"Examples: {len(final)} (dropped {dropped} whose rewrite failed)",
             "Score mix: " + ", ".join(f"{s}: {mix[s]} ({mix[s] / len(final):.0%})" for s in sorted(mix)),
             "Word-count rewrites: " + ", ".join(f"{k} {v}" for k, v in verdicts.most_common()),
             f"Targets still stating a word count: {sum(bool(COUNT_RE.search(r['target'])) for r in final)}"]
    (out / "stats.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
