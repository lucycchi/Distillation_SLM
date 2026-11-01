# Final submission

Scoring US grade 6-12 student essays 1-6 the way trained human graders do, with a Qwen3-1.7B model fine-tuned on
teacher-written assessments. Behavior spec: [BEHAVIOR_SPEC.md](../BEHAVIOR_SPEC.md).

## Pinned versions

| What | Where | Commit |
|---|---|---|
| Model weights (public) | [lucycccc/qwen3-1.7b-essay-scorer](https://huggingface.co/lucycccc/qwen3-1.7b-essay-scorer) | `a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e` (later commits edit only the model card) |
| Dataset (public) | [lucycccc/essay-scoring-distillation](https://huggingface.co/datasets/lucycccc/essay-scoring-distillation) | `fd996af3cb5c51674797c641f4939137a6f41ef7` |
| Eval code | this repository: [eval.py](../eval.py), [scoring.py](../scoring.py) | `dd16650b3b08c1fa7b5411d78064b045ac697e93` |
| Base model | `Qwen/Qwen3-1.7B` | `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e` |

Every eval run's `metrics.json` records the model's resolved commit, the eval code's commit, the eval set's checksum
and the decoding settings.

## Final submission requirements

| PRD requirement | Status | Where |
|---|---|---|
| The dataset, published | Done | [lucycccc/essay-scoring-distillation](https://huggingface.co/datasets/lucycccc/essay-scoring-distillation): the published model's 3,841 training examples (2,943 essays) with essay text, teacher target, how each was made and its training order, plus both eval sets. Every earlier version's data is in [data/distill/](../data/distill/) (essay IDs and targets) |
| Model on Hugging Face, public, plus a running inference demo | Done | Model above. Demo: `python demo.py --paste` on any GPU machine after `scripts/pod_setup.sh` scores a pasted essay with base and tuned side by side ([demo.py](../demo.py)) |
| Eval harness and results table, base vs tuned, own eval set and staff held-out set | Done for own sets; staff set is run by staff | Table below; harness in [eval.py](../eval.py), judge in [judge.py](../judge.py). The staff set runs with the same one command and any local JSONL path |
| Full data-efficiency curve with a justified minimum viable N | Done | 5 sizes from 375 to 5,322 essays, spec adherence and robustness on both sets; minimum about 3,000 essays. [brainlift.md](../brainlift.md) (minimum viable dataset size) and [docs/results.md](results.md) |
| Brainlift: behavior thesis, and whether data → behavior held, with evidence | Done | [brainlift.md](../brainlift.md) |
| 3-5 minute demo video, tuned vs base, with one live prompt | Done (4:27) | YouTube: https://youtu.be/KVHArbPkwEw (file: [release/demo/demo_video.mp4](../release/demo/demo_video.mp4)). No grader-supplied essay was provided, so the live segment pastes an unseen held-out essay into `demo.py --paste` (base 5, tuned 3, grader 3); see [docs/demo_runsheet.md](demo_runsheet.md) |

## Verification requirements

| PRD requirement | How it is met |
|---|---|
| Public model checkpoint with exact commit hash | Pinned versions above |
| One-command eval script | `python eval.py --model lucycccc/qwen3-1.7b-essay-scorer --eval-set hf://datasets/lucycccc/essay-scoring-distillation/eval_strat.jsonl` (add `--revision a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e` to pin). Runs on the local GPU by default, downloads the eval set, and writes `metrics.md`, `metrics.json` and `predictions.jsonl` |
| Raw judge transcripts (score and reasoning per example, JSONL) | `judge.jsonl` in each judged run: base model [Qwen_Qwen3-1.7B__eval_strat__20261029-201842](../results/eval/Qwen_Qwen3-1.7B__eval_strat__20261029-201842/judge.jsonl), tuned model [lucycccc_qwen3-1.7b-essay-scorer__eval_strat__20261030-000714](../results/eval/lucycccc_qwen3-1.7b-essay-scorer__eval_strat__20261030-000714/judge.jsonl), and every curve point and experiment in [results/eval/](../results/eval/). Prompt-ceiling transcripts: `screen/results/` |
| Staff held-out eval set | `--eval-set <path>` takes the staff JSONL (`essay_id`, `score`, `full_text`) unchanged |
| Pinned versions | Model, dataset, eval-code and base-model commits above |
| Live comparison in demo | `demo.py --paste`, recorded in the video on an unseen essay |
| Ablation reproducibility | Prompt-ceiling ablation: `uv run screen/screen_kaggle.py --model claude-opus-5-5 --only essay-calib --out <dir>` reruns a cell ([docs/prompt_ceiling_ablation.md](prompt_ceiling_ablation.md)). Data-efficiency curve: each point's training log with its exact arguments and data checksum is `results/train-v3-<size>.json`; `python train.py --data data/distill/v3/train.jsonl --order data/distill/v3/order.txt --n 750 --out <dir>` retrains the 750-essay point |

## Results: base vs tuned

Spec adherence = exact match with the grader's score; robustness = within one point. Kappa = quadratic weighted kappa.

| Model | Balanced set (180, 30 per score): exact / within one / kappa | Real-mix set (300): exact / within one / kappa |
|---|---|---|
| Base Qwen3-1.7B | 21.1% / 67% / 0.41 | 30.0% / 74% / 0.26 |
| **Tuned (published)** | **50.6% / 91% / 0.78** | **51.3% / 97% / 0.75** |
| Tuned recipe, second training seed | 47.2% / 92% / 0.80 | 47.0% / 96% / 0.73 |
| Claude Opus 5.5, best prompt | 48.9% / 92% / 0.82 | 64.3% / 99% / 0.80 |
| Staff held-out set | run by staff at grading time | |

LLM judge (Gemini 3.8 Flash) on the balanced set: assessments grounded in the essay 81% (base) vs 48% (tuned); score
consistent with the assessment 95% (base) vs 98% (tuned). Every model and experiment: [docs/results.md](results.md).

## Stretch work

| Stretch item | Status |
|---|---|
| DPO on top of SFT, delta measured | Done: −6 points exact on the balanced set, −20 on the real mix ([dpo.py](../dpo.py); [research_and_decisions.md](../research_and_decisions.md)) |
| Adversarial / robustness eval set | Not done |
| Composed second behavior | Not done |

Also tried beyond the PRD: a 4B student, an Opus teacher, 1.8× the data, contrastive and fixed-structure targets, and
voting over samples. None beat the published model; see the Brainlift.
