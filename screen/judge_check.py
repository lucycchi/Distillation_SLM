# /// script
# requires-python = ">=3.10"
# dependencies = ["httpx"]
# ///
"""Cross-family judge check: regrade a sample of interviewer replies with a non-Claude judge via the OpenRouter batch API.

The interviewer ablation was graded by a Sonnet 5.5 judge, which also played two of the models under test. This
script samples replies from the structured-prompt cells (every reply the Sonnet judge failed, plus a random sample of
passes), sends the same judge prompt to Gemini 4 Argon through OpenRouter's batch API, and reports agreement.

  uv run screen/judge_check.py build   screen/results/ivabl-opus/*.jsonl screen/results/ivabl-sonnet/*.jsonl
  uv run screen/judge_check.py submit
  uv run screen/judge_check.py status
  uv run screen/judge_check.py collect

Needs OPENROUTER_API_KEY (read from the environment or the project's .env).
"""

import json
import os
import random
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from screen_long import INTERVIEW_JUDGE  # noqa: E402

ROOT = Path(__file__).parent.parent
OUT = Path(__file__).parent / "results" / "judge-check"
API = "https://openrouter.ai/api/v1"
JUDGE = "google/gemini-4-argon:batch"
N_PASSES = 110
SEED = 20261029


def api_key():
    if os.environ.get("OPENROUTER_API_KEY"):
        return os.environ["OPENROUTER_API_KEY"]
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("OPENROUTER_API_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("OPENROUTER_API_KEY not set")


def client():
    return httpx.Client(base_url=API, headers={"Authorization": f"Bearer {api_key()}"}, timeout=120)


def items_from(path, behavior="iv-struct"):
    """One item per graded reply, with the same 6-message history tail the Sonnet judge saw."""
    for line in open(path):
        c = json.loads(line)
        if c["behavior"] != behavior:
            continue
        hist = []
        for t in c["turns"]:
            hist.append({"role": "user", "content": t["user"]})
            if t.get("reply") is None:
                break
            if t["pass"] is not None:
                tail = "\n".join(f"{'CANDIDATE' if m['role'] == 'user' else 'INTERVIEWER'}: {m['content']}"
                                 for m in hist[-6:])
                yield {"id": f"{c['model']}|{c['id']}|{t['n']}", "model": c["model"], "conv": c["id"], "n": t["n"],
                       "reply": t["reply"], "sonnet_pass": t["pass"], "sonnet_why": t["why"],
                       "prompt": INTERVIEW_JUDGE.format(history=tail, reply=t["reply"])}
            hist.append({"role": "assistant", "content": t["reply"] or "(empty)"})


def build(paths):
    items = [it for p in paths for it in items_from(p)]
    fails = [it for it in items if it["sonnet_pass"] is False]
    passes = [it for it in items if it["sonnet_pass"] is True]
    sample = fails + random.Random(SEED).sample(passes, min(N_PASSES, len(passes)))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "sample.jsonl", "w") as f:
        for it in sample:
            f.write(json.dumps(it) + "\n")
    with open(OUT / "batch-input.jsonl", "w") as f:
        for i, it in enumerate(sample):
            f.write(json.dumps({"custom_id": f"r{i:04d}", "method": "POST", "url": "/v1/chat/completions", "body": {
                "model": JUDGE, "reasoning": {"effort": "low"}, "max_tokens": 2000,
                "messages": [{"role": "system", "content": "You are a strict, careful grader."},
                             {"role": "user", "content": it["prompt"]}]}}) + "\n")
    print(f"{len(sample)} replies: {len(fails)} Sonnet-judge failures + {len(sample) - len(fails)} sampled passes "
          f"(from {len(items)} structured-prompt replies) -> {OUT}")


def submit():
    with client() as c:
        with open(OUT / "batch-input.jsonl", "rb") as f:
            r = c.post("/files", data={"purpose": "batch"}, files={"file": ("batch-input.jsonl", f)})
        r.raise_for_status()
        file_id = r.json()["id"]
        r = c.post("/batches", json={"input_file_id": file_id, "endpoint": "/v1/chat/completions",
                                     "completion_window": "24h"})
        r.raise_for_status()
        b = r.json()
    (OUT / "batch.json").write_text(json.dumps(b, indent=2))
    print(f"submitted batch {b['id']} (file {file_id}), status {b.get('status')}")


def status():
    b = json.loads((OUT / "batch.json").read_text())
    with client() as c:
        r = c.get(f"/batches/{b['id']}")
        r.raise_for_status()
        b = r.json()
    (OUT / "batch.json").write_text(json.dumps(b, indent=2))
    print(b.get("status"), b.get("request_counts"))
    return b


def parse(text):
    import re
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        d = json.loads(m.group(0))
        return bool(d["pass"]), str(d.get("reason", ""))
    except Exception:
        return None, f"unparseable: {(text or '')[:200]!r}"


def collect():
    b = status()
    if b.get("status") != "completed":
        sys.exit("batch not completed yet")
    with client() as c:
        r = c.get(f"/files/{b['output_file_id']}/content")
        r.raise_for_status()
        out = {}
        for line in r.text.splitlines():
            o = json.loads(line)
            body = (o.get("response") or {}).get("body") or {}
            try:
                out[o["custom_id"]] = body["choices"][0]["message"]["content"]
            except (KeyError, IndexError, TypeError):
                out[o["custom_id"]] = None
    sample = [json.loads(l) for l in open(OUT / "sample.jsonl")]
    rows = []
    for i, it in enumerate(sample):
        ok, why = parse(out.get(f"r{i:04d}"))
        rows.append({k: it[k] for k in ("id", "model", "conv", "n", "sonnet_pass", "sonnet_why", "reply")} |
                    {"gemini_pass": ok, "gemini_why": why})
    with open(OUT / "verdicts.jsonl", "w") as f:
        for r_ in rows:
            f.write(json.dumps(r_) + "\n")
    lines = ["| Model under test | Replies | Both pass | Both fail | Sonnet fail, Gemini pass | Sonnet pass, "
             "Gemini fail | Unparseable |", "|---|---|---|---|---|---|---|"]
    for m in sorted({r_["model"] for r_ in rows}) + ["all"]:
        rs = [r_ for r_ in rows if m in ("all", r_["model"])]
        cnt = lambda s, g: sum(r_["sonnet_pass"] is s and r_["gemini_pass"] is g for r_ in rs)
        lines.append(f"| {m} | {len(rs)} | {cnt(True, True)} | {cnt(False, False)} | {cnt(False, True)} | "
                     f"{cnt(True, False)} | {sum(r_['gemini_pass'] is None for r_ in rs)} |")
    report = "\n".join(lines)
    (OUT / "agreement.md").write_text("# Sonnet judge vs Gemini 4 Argon judge, structured-prompt interviewer replies\n\n"
                                      + report + "\n")
    print(report)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    {"build": lambda: build(sys.argv[2:]), "submit": submit, "status": status, "collect": collect}.get(
        cmd, lambda: sys.exit(__doc__))()
