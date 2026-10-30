# Early submission (Thursday 2026-10-29)

Each item the PRD lists for the early submission, and where it is. Pinned versions for every number below:

- **Model:** `lucycccc/qwen3-1.7b-essay-scorer` on Hugging Face, weights at commit
  `a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e` (public).
- **Base model:** `Qwen/Qwen3-1.7B` at commit `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e`.
- **Eval code:** this repository; each run's `metrics.json` records the eval code commit it ran on.

| PRD item | Status | Where |
|---|---|---|
| Finalized behavior spec | Done | [BEHAVIOR_SPEC.md](../BEHAVIOR_SPEC.md) |
| Completed prompt-ceiling ablation report | Done | [docs/prompt_ceiling_ablation.md](prompt_ceiling_ablation.md) |
| Eval harness: LLM-as-judge scoring | Done | [judge.py](../judge.py): Gemini 3.8 Flash (a different family from the Claude teacher) checks that each assessment is grounded in the essay and that the score follows from it; `judge.jsonl` in each judged run |
| Eval harness: behavioral check for the spec's failure mode | Done | [eval.py](../eval.py) reports predicted score by true score and the mean predicted-minus-true, which measures the collapse toward the middle of the scale |
| Eval harness: base-vs-tuned comparison | Done | `eval.py --model <hf-repo-id> --eval-set <path>` on any model; results in `results/eval/` |
| Generate → train → eval loop, end to end | Done | [data/distill.py](../data/distill.py) → [train.py](../train.py) → [eval.py](../eval.py); first run in the research log ("score-only control and teacher data v1") |
| First real dataset, filtered; first real QLoRA run | Done | `data/distill/v1/` (1,488 examples, filter and rejection stats in `stats.md`); v1 results below |
| First base-vs-tuned numbers | Done | Table below; per-essay predictions in `results/eval/` |
| A failure mode diagnosed and fixed by a data change (v2) | Done | Top scores a point low in v1 → v2 rebalanced toward score 5 and 6: balanced-set exact 39% → 51%. See "v2 data fix" in [research_and_decisions.md](../research_and_decisions.md) |
| At least 2 data-efficiency points | Done (3) | 400, 1,488 and 2,943 examples, same recipe; table below |
| Draft artifacts: dataset shape | Done | "Dataset shape" below |
| Draft artifacts: model checkpoint | Done | Hugging Face commit above |
| Draft artifacts: in-progress Brainlift | Outline | [brainlift.md](../brainlift.md) |
| 3-5 minute demo video | Done (3:40) | `release/demo/demo_video.mp4`, built by [release/demo/build_video.py](../release/demo/build_video.py) |

## Base vs tuned

Exact match with the grader (within one point, quadratic weighted kappa):

| Model | `eval_strat`: 180 essays, 30 per score | `eval_natural`: 300 essays, real score mix |
|---|---|---|
| Base Qwen3-1.7B | 21.1% (67%, 0.41) | 30.0% (74%, 0.26) |
| Tuned v3, public commit `a51fca5e` | 50.6% (91%, 0.79) | 51.0% (96%, 0.72) |
| Claude Opus 5.5, best prompt (reference) | 48.9% (92%, 0.82) | 64.3% (99%, 0.80) |

LLM judge on `eval_strat` (share of assessments): base 81% grounded and 95% consistent; tuned 48% grounded and 98%
consistent. The tuned model's assessments are less accurate about the essay: 44 of its 93 ungrounded assessments
misstate the essay's length (for example "about 150 words" for 203). The teacher's own counts are accurate (3% off
by more than 25%); the student copied the habit of stating a count but cannot count words. This is the next failure
to fix with a data change: remove numeric word counts from the training targets.

Reproduce a row (on a GPU machine set up with [scripts/pod_setup.sh](../scripts/pod_setup.sh), after
`uv run data/build_splits.py` rebuilds the eval sets):

```
python eval.py --on local --model lucycccc/qwen3-1.7b-essay-scorer --revision a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e --eval-set data/essays/eval_strat.jsonl
uv run judge.py results/eval/<that run>/
```

## Data-efficiency points so far

Same training recipe (QLoRA rank 16, 2 epochs, learning rate 2e-4), nested subsets of the teacher data:

| Examples | `eval_strat` exact / within one / kappa | `eval_natural` exact / within one / kappa |
|---|---|---|
| 400 | 32.2% / 65% / 0.53 | 42.3% / 88% / 0.49 |
| 1,488 | 39.4% / 87% / 0.80 | 45.7% / 93% / 0.67 |
| 2,943 | 41.7% / 86% / 0.74 | 44.7% / 95% / 0.68 |

The full curve (at least 4 sizes, plus the staff held-out set) and the minimum viable dataset size are due Sunday.

## Dataset shape

Training file `data/distill/v3/train.jsonl`, one JSON object per line, 3,841 rows from 2,943 essays (no essay text in
the file; `essay_id` points into `data/essays/train_pool.jsonl`, rebuilt by `data/build_splits.py`):

```json
{"essay_id": "f4dce53", "score": 3, "source": "filter",
 "target": "The essay stays on topic and draws on the source (six emotions, the Mona Lisa percentages, use in ads), but it mostly summarizes the article rather than building an argument ... \n\nScore: 3"}
```

| Field | Meaning |
|---|---|
| `essay_id` | Essay in the Learning Agency Lab Automated Essay Scoring 2.0 set |
| `score` | The trained grader's holistic score, 1-6 |
| `target` | What the student is trained to write: a 2-4 sentence teacher assessment ending in `Score: N` |
| `source` | `filter` (1,456: the teacher's own score matched), `answer_key` (1,487: the teacher was given the grader's score), `rewrite` (898: an extra, differently angled assessment for a score-5 or score-6 essay) |

Rows by score: 1: 445, 2: 550, 3: 550, 4: 597, 5: 1,381, 6: 318. The prompt the student sees is
`scoring.SYSTEM_PROMPT` plus the essay. Every teacher call, kept or rejected, with its reason, is logged in
`teacher_calls.jsonl` and `rewrite_calls.jsonl` beside the training file.

## Not yet done (due Sunday)

- The demo video's **live, grader-supplied prompt**: the PRD's final list asks for one run live against base and
  tuned. `python demo.py --paste` does this; the early video shows it on an essay from the eval set.
- The staff held-out set, the full data-efficiency curve, the published dataset, a running inference demo, and the
  Brainlift.
