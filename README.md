# Distilling grader calibration into a 1.7B essay scorer

A Qwen3-1.7B model fine-tuned with QLoRA to score US grade 6-12 student essays on the 1-6 holistic scale the way
trained human graders do. The training data is written by a Claude teacher that cannot do the task reliably on its
own; code keeps only teacher assessments that land on the grader's score, and the grader's score serves as an answer
key for the rest.

- **Behavior spec:** [BEHAVIOR_SPEC.md](BEHAVIOR_SPEC.md)
- **Prompt-ceiling ablation:** [docs/prompt_ceiling_ablation.md](docs/prompt_ceiling_ablation.md)
- **All results on one page (every model, curves, frontier comparison):** [docs/results.md](docs/results.md)
- **Early submission checklist, results and dataset shape:** [docs/early_submission.md](docs/early_submission.md)
- **Every experiment and decision, dated:** [research_and_decisions.md](research_and_decisions.md)
- **Brainlift:** [brainlift.md](brainlift.md)
- **Demo video (4:27):** https://youtu.be/KVHArbPkwEw
- **Dataset:** [lucycccc/essay-scoring-distillation](https://huggingface.co/datasets/lucycccc/essay-scoring-distillation)
- **Final submission checklist and pinned versions:** [docs/final_submission.md](docs/final_submission.md)
- **Model:** [lucycccc/qwen3-1.7b-essay-scorer](https://huggingface.co/lucycccc/qwen3-1.7b-essay-scorer), commit
  `a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e`

| Exact match with the grader | 180 essays, 30 per score | 300 essays, real score mix |
|---|---|---|
| Base Qwen3-1.7B | 21% | 30% |
| Tuned (this project) | 51% | 51% |
| Claude Opus 5.5, best prompt | 49% | 64% |

Retraining the same recipe with another seed gives about 47% on both sets, so the recipe's range is 47-51%. Seven
later attempts to beat it (more data, a 4B student, an Opus teacher, DPO, contrastive or structured targets, voting)
did not; see [docs/results.md](docs/results.md).

## Layout

| Path | What it is |
|---|---|
| [data/build_splits.py](data/build_splits.py) | Downloads the essays (pinned Hugging Face revision, checksum checked) and rebuilds the frozen splits; only essay IDs are committed |
| [data/distill.py](data/distill.py), [data/augment.py](data/augment.py) | Teacher data: filter pass, answer-key pass, varied rewrites for rare scores |
| [train.py](train.py) | QLoRA training (PEFT, bitsandbytes); `--base` for other Qwen3 sizes |
| [dpo.py](dpo.py), [data/build_dpo.py](data/build_dpo.py) | Preference tuning experiment (DPO) on top of a trained model |
| [vote.py](vote.py) | Inference experiment: vote over several sampled replies |
| [data/restructure.py](data/restructure.py) | Experiment: re-target a training set into one fixed four-sentence structure (v7) |
| [eval.py](eval.py), [scoring.py](scoring.py) | One-command eval: `eval.py --model <hf-repo-id> --eval-set <path>` |
| [judge.py](judge.py) | LLM judge over an eval run (assessment grounded and consistent) |
| [demo.py](demo.py) | Base vs tuned side by side on any essay |
| [screen/](screen/) | Prompt-ceiling screens and ablations for every behavior considered |
| [scripts/pod_setup.sh](scripts/pod_setup.sh) | GPU machine setup (vLLM 0.11.0, transformers 4.57.1) |

## Reproduce

On a GPU machine (`bash scripts/pod_setup.sh` installs vLLM 0.11.0 and transformers 4.57.1), one command scores the
published model on a published eval set and writes the results table, every prediction and provenance:

```
python eval.py --model lucycccc/qwen3-1.7b-essay-scorer --revision a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e \
  --eval-set hf://datasets/lucycccc/essay-scoring-distillation/eval_strat.jsonl
```

`--eval-set` also takes any local JSONL file with `essay_id`, `score` and `full_text` (such as the staff held-out set).
`uv run data/build_splits.py` rebuilds every split locally from the pinned source data.

Data: Learning Agency Lab Automated Essay Scoring 2.0 (PERSUADE corpus), CC BY-NC 4.0. The model and the training
targets are released under the same non-commercial license.
