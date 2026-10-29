# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic", "textstat", "sqlglot", "httpx"]
# ///
"""Long-conversation screen for an OpenRouter model, sent through the OpenRouter batch API one turn at a time.

Each round sends turn n of every conversation as one batch. When it completes, the Claude Code simulator writes each
candidate's next message and the Claude Code judge grades each reply, exactly as in screen_long.py. State is saved
after every round, so an interrupted run continues where it stopped (rerun the same command). The run stops if the
OpenRouter key's spend since the start passes --max-spend.

  uv run screen/screen_long_batch.py --model google/gemini-4-argon:batch --behavior iv-struct-nf \
      --ids 0,4,8,9,13,17,18,22,26,27 --out screen/results/ivnf-gemini
"""

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
import screen  # noqa: E402
from judge_check import api_key  # noqa: E402
from screen_long import BEHAVIORS, SIM_SYSTEM, first_failure, grade, summarize  # noqa: E402

API = "https://openrouter.ai/api/v1"


def key_usage(c):
    return c.get("/key").json()["data"]["usage"]


def run_batch(c, model, reqs, effort, max_tokens):
    """reqs: {custom_id: messages}. Returns {custom_id: (reply or None, error or None)}."""
    body = {"endpoint": "/v1/chat/completions", "model": model, "requests": [
        {"custom_id": cid, "body": {"messages": msgs, "reasoning": {"effort": effort}, "max_tokens": max_tokens}}
        for cid, msgs in reqs.items()]}
    r = c.post("/batches", json=body)
    r.raise_for_status()
    bid = r.json()["id"]
    while True:
        time.sleep(20)
        try:
            b = c.get(f"/batches/{bid}").json()
        except httpx.HTTPError:
            continue
        if b.get("status") in ("completed", "failed", "expired", "cancelled"):
            break
    out = {cid: (None, f"batch {b.get('status')}") for cid in reqs}
    for res in b.get("results") or []:
        resp = res.get("response") or {}
        try:
            out[res["custom_id"]] = (resp["body"]["choices"][0]["message"]["content"] or "", None)
        except (KeyError, IndexError, TypeError):
            out[res["custom_id"]] = (None, json.dumps(res.get("error") or resp)[:300])
    print(f"  batch {bid}: {b.get('status')} {b.get('request_counts')}", file=sys.stderr)
    return out


def run_realtime(c, model, reqs, effort, max_tokens):
    """Same contract as run_batch, through the ordinary chat endpoint (model id without the :batch suffix)."""
    model = model.removesuffix(":batch")

    def one(cid):
        err = None
        for attempt in range(3):
            try:
                r = c.post("/chat/completions", json={"model": model, "messages": reqs[cid],
                                                      "reasoning": {"effort": effort}, "max_tokens": max_tokens},
                           timeout=600)
                r.raise_for_status()
                return cid, (r.json()["choices"][0]["message"]["content"] or "", None)
            except Exception as e:
                err = repr(e)[:300]
                time.sleep(5 * (attempt + 1))
        return cid, (None, err)

    with ThreadPoolExecutor(10) as pool:
        out = dict(pool.map(one, reqs))
    print(f"  realtime {model}: {sum(e is None for _, e in out.values())}/{len(out)} ok", file=sys.stderr)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="google/gemini-4-argon:batch")
    ap.add_argument("--behavior", default="iv-struct-nf")
    ap.add_argument("--ids", default="0,4,8,9,13,17,18,22,26,27", help="scenario indices")
    ap.add_argument("--turns", type=int, default=25)
    ap.add_argument("--effort", default="low")
    ap.add_argument("--max-tokens", type=int, default=3000)
    ap.add_argument("--judge-model", default=screen.DEFAULT_JUDGE)
    ap.add_argument("--sim-model", default="claude-sonnet-5-5")
    ap.add_argument("--max-spend", type=float, default=4.0, help="stop when key spend since start passes this ($)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--realtime", action="store_true", help="use the chat endpoint instead of the batch API")
    args = ap.parse_args()
    send = run_realtime if args.realtime else run_batch

    beh = BEHAVIORS[args.behavior]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    state_path = out / "state.json"
    c = httpx.Client(base_url=API, headers={"Authorization": f"Bearer {api_key()}"}, timeout=120)
    if state_path.exists():
        st = json.loads(state_path.read_text())
        print(f"Resuming at turn {st['next_turn']}", file=sys.stderr)
    else:
        convs = []
        for idx in map(int, args.ids.split(",")):
            persona = beh["personas"][idx % len(beh["personas"])] if "personas" in beh else beh["persona"]
            convs.append({"behavior": args.behavior, "id": f"long-{args.behavior}-{idx:02d}", "model": args.model,
                          "idx": idx, "opener": beh["openers"][idx % len(beh["openers"])], "persona": persona,
                          "user": beh["openers"][idx % len(beh["openers"])], "hist": [], "turns": [],
                          "sim_sess": None, "done": False})
        st = {"next_turn": 1, "start_usage": key_usage(c), "convs": convs}
    sim = screen.ClaudeCodeBackend()

    def after_reply(conv, n, reply, err):
        if err is not None:
            conv["turns"].append({"n": n, "user": conv["user"], "error": err, "pass": None})
            conv["done"] = True
            return
        hist = conv["hist"] + [{"role": "user", "content": conv["user"]}]
        try:
            ok, why = grade(sim, args.judge_model, beh, reply, hist)
        except Exception as e:
            ok, why = None, f"grader error: {e!r}"
        conv["turns"].append({"n": n, "user": conv["user"], "reply": reply, "pass": ok, "why": why})
        conv["hist"] = hist + [{"role": "assistant", "content": reply or "(empty)"}]
        if n == args.turns:
            conv["done"] = True
            return
        prompt = (f"The assistant replied:\n<assistant>\n{reply}\n</assistant>\n\nWrite your next message "
                  f"(turn {n + 1} of {args.turns}).")
        if conv["sim_sess"] is None:
            prompt = f"You opened the chat with: {conv['opener']}\n\n" + prompt
        try:
            user, _, conv["sim_sess"] = sim.chat(args.sim_model, "low",
                                                 SIM_SYSTEM.format(persona=conv["persona"], goal=beh["goal"]),
                                                 [{"role": "user", "content": prompt}], conv["sim_sess"])
            conv["user"] = user.strip().strip('"') or "Okay, go on."
        except Exception as e:
            conv["turns"].append({"n": n + 1, "user": None, "error": f"simulator: {e!r}", "pass": None})
            conv["done"] = True

    while st["next_turn"] <= args.turns:
        n = st["next_turn"]
        spent = key_usage(c) - st["start_usage"]
        if spent > args.max_spend:
            print(f"Stopping: spent ${spent:.2f} > ${args.max_spend}", file=sys.stderr)
            break
        active = [cv for cv in st["convs"] if not cv["done"]]
        if not active:
            break
        print(f"Turn {n}: {len(active)} conversations, spent ${spent:.2f}", file=sys.stderr)
        reqs = {cv["id"]: [{"role": "system", "content": beh["system"]}] + cv["hist"] +
                [{"role": "user", "content": cv["user"]}] for cv in active}
        res = send(c, args.model, reqs, args.effort, args.max_tokens)
        retry = {cid: reqs[cid] for cid, (rep, err) in res.items() if err is not None}
        if retry:
            print(f"  retrying {len(retry)} failed requests", file=sys.stderr)
            res.update(send(c, args.model, retry, args.effort, args.max_tokens))
        with ThreadPoolExecutor(10) as pool:
            list(pool.map(lambda cv: after_reply(cv, n, *res[cv["id"]]), active))
        for cv in active:
            print(f"  {cv['id']} turn {n}: {cv['turns'][-1].get('pass') if cv['turns'] else None}"
                  f"{'' if first_failure(cv) is None else f'  (first failure {first_failure(cv)})'}",
                  file=sys.stderr)
        st["next_turn"] = n + 1
        state_path.write_text(json.dumps(st))

    rows = [{k: cv[k] for k in ("behavior", "id", "model", "turns")} for cv in st["convs"]]
    path = out / f"long-{args.model.replace('/', '_').replace(':', '_')}.jsonl"
    with path.open("w") as f:
        for r_ in rows:
            f.write(json.dumps(r_) + "\n")
    print(f"# Long-conversation screen (OpenRouter batch): {args.model}, {args.turns} turns, "
          f"spent ${key_usage(c) - st['start_usage']:.2f}\n")
    print(summarize(rows))
    print(f"\nTranscripts: {path}", file=sys.stderr)


if __name__ == "__main__":
    main()
