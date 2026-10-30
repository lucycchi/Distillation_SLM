"""DPO on top of a fine-tuned essay scorer. Runs on the GPU pod (see scripts/pod_setup.sh).

  python dpo.py --pairs data/distill/dpo/pairs.jsonl --model lucycccc/qwen3-1.7b-essay-scorer \
      --revision a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e --out /workspace/ckpt/v3-dpo

--pairs is JSONL with essay_id, chosen and rejected (replies ending in "Score: N"; see data/build_dpo.py). The prompt
is scoring.messages() exactly as in train.py. A LoRA adapter is trained on the fine-tuned model; the same model with
the adapter switched off is the frozen reference. Loss is the DPO loss (Rafailov et al. 2023) on the summed log
probability of each reply, plus --sft-weight times the chosen reply's mean token loss to keep the assessments fluent.
Writes the adapter, a merged bf16 model (what eval.py loads) and train_log.json.
"""

import argparse
import hashlib
import json
import math
import random
import time
from pathlib import Path

import torch
import torch.nn.functional as F
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer, get_cosine_schedule_with_warmup

import scoring

ROOT = Path(__file__).resolve().parent


def load_jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def build_pairs(args, tok):
    essays = {r["essay_id"]: r["full_text"] for r in load_jsonl(ROOT / "data" / "essays" / "train_pool.jsonl")}
    rows, truncated = [], 0
    for p in load_jsonl(args.pairs):
        prompt = tok.apply_chat_template(scoring.messages(essays[p["essay_id"]]), tokenize=False,
                                         add_generation_prompt=True, enable_thinking=False)
        p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
        c_ids, r_ids = (tok(p[k] + "<|im_end|>\n", add_special_tokens=False)["input_ids"] for k in ("chosen", "rejected"))
        if len(p_ids) + max(len(c_ids), len(r_ids)) > args.max_len:
            truncated += 1
            continue
        rows.append((p_ids, c_ids, r_ids))
    return rows, truncated


def reply_logps(model, p_ids, replies):
    """Summed and mean log probability of each reply given the prompt (one padded batch, one row per reply)."""
    seqs = [p_ids + r for r in replies]
    width = max(map(len, seqs))
    ids = torch.tensor([s + [0] * (width - len(s)) for s in seqs], device=model.device)
    mask = torch.tensor([[1] * len(s) + [0] * (width - len(s)) for s in seqs], device=model.device)
    base = model.get_base_model()
    hidden = base.model(input_ids=ids, attention_mask=mask).last_hidden_state
    start = len(p_ids) - 1  # the position that predicts the first reply token
    sums, means = [], []
    for i, r in enumerate(replies):
        logits = base.lm_head(hidden[i, start:start + len(r)]).float()
        lp = torch.gather(F.log_softmax(logits, -1), 1, torch.tensor(r, device=model.device)[:, None]).squeeze(1)
        sums.append(lp.sum())
        means.append(lp.mean())
    return torch.stack(sums), torch.stack(means)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--revision", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--beta", type=float, default=0.1)
    ap.add_argument("--sft-weight", type=float, default=0.2)
    ap.add_argument("--epochs", type=int, default=1)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--accum", type=int, default=16)
    ap.add_argument("--max-len", type=int, default=3072)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--code-commit", default="unknown")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(args.seed)
    revision = scoring.resolve_revision(args.model, args.revision) if not Path(args.model).exists() else args.revision

    tok = AutoTokenizer.from_pretrained(args.model, revision=revision)
    rows, truncated = build_pairs(args, tok)
    print(f"{len(rows)} pairs ({truncated} skipped as too long) from {args.pairs}")

    model = AutoModelForCausalLM.from_pretrained(args.model, revision=revision, torch_dtype=torch.bfloat16).cuda()
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=args.rank, lora_alpha=args.rank, lora_dropout=0.0, task_type="CAUSAL_LM",
                                             target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj",
                                                             "up_proj", "down_proj"]))
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.0)
    steps = math.ceil(len(rows) * args.epochs / args.accum)
    sched = get_cosine_schedule_with_warmup(opt, max(1, steps // 10), steps)

    rng = random.Random(args.seed)
    history, window, t0 = [], [], time.time()
    model.train()
    for epoch in range(args.epochs):
        order = list(range(len(rows)))
        rng.shuffle(order)
        for k, i in enumerate(order, 1):
            p_ids, c_ids, r_ids = rows[i]
            with torch.no_grad(), model.disable_adapter():
                ref, _ = reply_logps(model, p_ids, [c_ids, r_ids])
            pol, mean = reply_logps(model, p_ids, [c_ids, r_ids])
            margin = args.beta * ((pol[0] - ref[0]) - (pol[1] - ref[1]))
            loss = -F.logsigmoid(margin) - args.sft_weight * mean[0]
            (loss / args.accum).backward()
            window.append((loss.item(), margin.item(), float(margin.item() > 0)))
            if k % args.accum == 0 or k == len(order):
                torch.nn.utils.clip_grad_norm_(params, 1.0)
                opt.step()
                sched.step()
                opt.zero_grad()
                step = len(history) + 1
                l, m, acc = (sum(x) / len(window) for x in zip(*window))
                history.append({"step": step, "epoch": epoch + k / len(order), "loss": round(l, 4),
                                "margin": round(m, 4), "reward_accuracy": round(acc, 3), "lr": sched.get_last_lr()[0]})
                window = []
                if step % 5 == 0 or step == steps:
                    print(json.dumps(history[-1]), flush=True)
    minutes = (time.time() - t0) / 60
    model.save_pretrained(out / "adapter")
    merged = model.merge_and_unload()
    merged.save_pretrained(out / "merged", safe_serialization=True)
    tok.save_pretrained(out / "merged")

    log = {"args": vars(args), "model_revision": revision, "pairs": len(rows), "skipped_too_long": truncated,
           "pairs_sha256": hashlib.sha256(Path(args.pairs).read_bytes()).hexdigest(), "minutes": round(minutes, 1),
           "steps": len(history), "history": history}
    (out / "train_log.json").write_text(json.dumps(log, indent=2))
    print(json.dumps({k: log[k] for k in ("pairs", "minutes", "steps")}))


if __name__ == "__main__":
    main()
