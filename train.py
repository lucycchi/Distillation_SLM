"""QLoRA fine-tuning of Qwen3-1.7B on essay-scoring examples. Runs on the GPU pod (see scripts/pod_setup.sh).

  python train.py --data data/distill/v1/train.jsonl --order data/distill/v1/sample.txt --n 1500 --out /workspace/ckpt/v1-1500
  python train.py --data data/distill/v2/train.jsonl --order data/distill/v2/order.txt --n 3000 --repeat 5:2,6:3 --out ...
  python train.py --data data/distill/control/train.jsonl --order data/distill/v1/sample.txt --n 1500 --out ...
  python train.py --base Qwen/Qwen3-4B --base-revision 1cfa9a7208912126459214e8b04321603b3df60c --batch 2 --accum 8 ...

--data is JSONL with essay_id, score and target (the reply the student should write, ending in "Score: N"); essay texts
come from data/essays/train_pool.jsonl. --order fixes the example order: the first --n IDs of it that have an example
are used, so smaller training sets are prefixes of larger ones (nested subsets for the data-efficiency curve).
The prompt is scoring.messages(), formatted with Qwen3 thinking turned off exactly as vLLM does at eval time; loss is
on the reply only. Writes the LoRA adapter, a merged bf16 model (what eval.py loads) and train_log.json.
"""

import argparse
import hashlib
import json
import math
import time
from pathlib import Path

import torch
from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, DataCollatorForSeq2Seq, Trainer,
                          TrainingArguments)

import scoring

BASE = "Qwen/Qwen3-1.7B"
BASE_REVISION = "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
ROOT = Path(__file__).resolve().parent


def load_jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def build_examples(args, tok):
    essays = {r["essay_id"]: r["full_text"] for r in load_jsonl(ROOT / "data" / "essays" / "train_pool.jsonl")}
    by_id = {}
    for r in load_jsonl(args.data):  # an essay may have several targets (teacher rewrites); all are used
        by_id.setdefault(r["essay_id"], []).append(r)
    order = [i for i in Path(args.order).read_text().split() if i in by_id][: args.n]
    repeat = {int(k): int(v) for k, v in (kv.split(":") for kv in args.repeat.split(","))} if args.repeat else {}
    rows, truncated = [], 0
    for eid, ex in [(e, x) for e in order for x in by_id[e] for _ in range(repeat.get(x["score"], 1))]:
        prompt = tok.apply_chat_template(scoring.messages(essays[eid]), tokenize=False, add_generation_prompt=True,
                                         enable_thinking=False)
        p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
        c_ids = tok(ex["target"] + "<|im_end|>\n", add_special_tokens=False)["input_ids"]
        if len(p_ids) + len(c_ids) > args.max_len:
            truncated += 1
            continue
        rows.append({"input_ids": p_ids + c_ids, "labels": [-100] * len(p_ids) + c_ids,
                     "attention_mask": [1] * (len(p_ids) + len(c_ids))})
    return order, rows, truncated


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--base-revision", default=BASE_REVISION)
    ap.add_argument("--data", required=True)
    ap.add_argument("--order", required=True)
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repeat", help='times to include each example by true score, e.g. "5:2,6:3" (default once)')
    ap.add_argument("--epochs", type=float, default=2)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--accum", type=int, default=4)
    ap.add_argument("--max-len", type=int, default=3072)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--code-commit", default="unknown")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(args.seed)

    tok = AutoTokenizer.from_pretrained(args.base, revision=args.base_revision)
    order, rows, truncated = build_examples(args, tok)
    print(f"{len(rows)} examples ({truncated} skipped as too long) from {args.data}")

    from datasets import Dataset

    ds = Dataset.from_list(rows).shuffle(seed=args.seed)
    model = AutoModelForCausalLM.from_pretrained(
        args.base, revision=args.base_revision, torch_dtype=torch.bfloat16,
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                               bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True))
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    model = get_peft_model(model, LoraConfig(r=args.rank, lora_alpha=args.rank, lora_dropout=0.0, task_type="CAUSAL_LM",
                                             target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj",
                                                             "up_proj", "down_proj"]))
    steps = math.ceil(len(rows) / (args.batch * args.accum) * args.epochs)
    targs = TrainingArguments(output_dir=str(out / "trainer"), per_device_train_batch_size=args.batch,
                              gradient_accumulation_steps=args.accum, num_train_epochs=args.epochs,
                              learning_rate=args.lr, lr_scheduler_type="cosine", warmup_ratio=0.05, bf16=True,
                              logging_steps=max(1, steps // 40), save_strategy="no", report_to=[], seed=args.seed,
                              group_by_length=True, gradient_checkpointing=True,
                              gradient_checkpointing_kwargs={"use_reentrant": False})
    trainer = Trainer(model=model, args=targs, train_dataset=ds,
                      data_collator=DataCollatorForSeq2Seq(tok, padding=True, label_pad_token_id=-100))
    t0 = time.time()
    result = trainer.train()
    minutes = (time.time() - t0) / 60
    model.save_pretrained(out / "adapter")
    history = trainer.state.log_history

    del model, trainer
    torch.cuda.empty_cache()
    base = AutoModelForCausalLM.from_pretrained(args.base, revision=args.base_revision, torch_dtype=torch.bfloat16)
    merged = PeftModel.from_pretrained(base, out / "adapter").merge_and_unload()
    merged.save_pretrained(out / "merged", safe_serialization=True)
    tok.save_pretrained(out / "merged")

    log = {"args": vars(args), "base": args.base, "base_revision": args.base_revision, "examples": len(rows),
           "skipped_too_long": truncated, "data_sha256": hashlib.sha256(Path(args.data).read_bytes()).hexdigest(),
           "essay_ids_sha256": hashlib.sha256("\n".join(order).encode()).hexdigest(),
           "train_loss": result.training_loss, "minutes": round(minutes, 1), "steps": result.global_step,
           "log_history": history}
    (out / "train_log.json").write_text(json.dumps(log, indent=2))
    print(json.dumps({k: log[k] for k in ("examples", "train_loss", "minutes", "steps")}))


if __name__ == "__main__":
    main()
