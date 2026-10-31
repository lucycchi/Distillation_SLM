# Results: every model, one page

All numbers are from the saved eval runs in [results/eval/](../results/eval/) (each run's `metrics.json` records the
model, revision and code commit). The dated reasoning behind each step is in
[research_and_decisions.md](../research_and_decisions.md).

**The two eval sets** (never used in training):

- **Balanced** (`eval_strat`): 180 essays, 30 at each score 1-6. Tests whether the whole scale is used.
- **Real mix** (`eval_natural`): 300 essays in the real score distribution (mostly 2-4). This is the use case.

**Metrics:** exact = the predicted score equals the grader's; within one = off by at most one point; kappa =
quadratic weighted kappa (agreement that penalises bigger misses more). Grounded and consistent come from an LLM judge
(Gemini 3.8 Flash, a different family from the teacher) reading each assessment on the balanced set: grounded = every
claim about the essay is true; consistent = the score follows from the assessment. With 180 or 300 essays the 95%
interval on exact is about ±7 or ±6 points, and retraining the same recipe with another seed moves exact by about 4.

## Headline

| | Balanced: exact / within one / kappa | Real mix: exact / within one / kappa | Grounded |
|---|---|---|---|
| Qwen3-1.7B base | 21.1% / 67% / 0.41 | 30.0% / 74% / 0.26 | 81% |
| **v3, submitted** (`lucycccc/qwen3-1.7b-essay-scorer` at `a51fca5e`) | **50.6% / 91% / 0.78** | **51.3% / 97% / 0.75** | 48% |
| v3 recipe, second seed | 47.2% / 92% / 0.80 | 47.0% / 96% / 0.73 | not run |
| Claude Opus 5.5, best prompt | 48.9% / 92% / 0.82 | 64.3% / 99% / 0.80 | not run |

The published checkpoint re-scored from Hugging Face: 50.6% balanced, 51.0% real mix (greedy decoding on vLLM is not
bit-identical between runs).

## Every trained model

All are Qwen3-1.7B with QLoRA (rank 16, 2 epochs, learning rate 2e-4) unless noted. Sizes are essays (examples).

| Model | Data change | Balanced: exact / within one / kappa | Real mix: exact / within one / kappa | Grounded |
|---|---|---|---|---|
| Score-only control | 1,500 essays, human score only, no teacher text | 27.8% / 76% / 0.63 | 45.3% / 94% / 0.59 | |
| v1, 400 | Sonnet teacher assessments (filter + answer key) | 32.2% / 65% / 0.53 | 42.3% / 88% / 0.49 | |
| v1, 1,488 | same, more essays | 39.4% / 87% / 0.80 | 45.7% / 93% / 0.67 | |
| v2all, 2,943 | + 1,455 more teacher essays, top-heavy | 41.7% / 86% / 0.74 | 44.7% / 95% / 0.68 | |
| v2rep, 2,943 (3,853) | v2all with 5s twice and 6s three times | 50.6% / 91% / 0.80 | 46.7% / 94% / 0.73 | |
| **v3, 2,943 (3,841)** | **repeats replaced by varied teacher rewrites** | **50.6% / 91% / 0.78** | **51.3% / 97% / 0.75** | **48%** |
| v3, seed 1 | same as v3, different random seed | 47.2% / 92% / 0.80 | 47.0% / 96% / 0.73 | |
| v4, 2,989 | square-root score mix, word counts removed from targets | 36.7% / 83% / 0.73 | 47.3% / 94% / 0.66 | |
| v4counts, 2,989 | v4 mix with word counts kept | 41.1% / 81% / 0.73 | 51.3% / 95% / 0.67 | |
| v5, 2,943 (5,536) | v3 + contrastive rewrites for 2-4 ("a 3, not a 2 or a 4") | 52.2% / 93% / 0.84 | 48.0% / 96% / 0.75 | 51% |
| v6, 5,322 (6,408) | v3 + 2,354 more teacher essays (no 6s left in the pool) | 43.9% / 95% / 0.81 | 52.3% / 98% / 0.76 | 57% |
| o3, 2,935 (3,845) | v3's recipe with Opus as the teacher | 44.4% / 87% / 0.71 | 39.3% / 85% / 0.58 | 50% |
| v7, seed 0, 2,943 (3,833) | v3's essays, every target re-written in one fixed four-sentence structure with true word counts | 32.2% / 75% / 0.48 | 35.7% / 86% / 0.39 | 35% |
| v7, seed 1 | same as v7, different random seed | 42.2% / 89% / 0.77 | 44.3% / 93% / 0.70 | 54% |
| v3 + DPO | preference pairs: answer-key text over the teacher's off-by-one replies | 44.4% / 92% / 0.85 | 31.3% / 81% / 0.64 | |
| Qwen3-4B base | untrained, bigger model | 27.8% / 74% / 0.51 | 40.3% / 89% / 0.43 | |
| Qwen3-4B on v3 data | v3's data on the 2.4× larger student | 49.4% / 94% / 0.86 | 41.3% / 96% / 0.75 | 79% |
| v3, mode of 5 samples | inference change: vote over 5 replies at temperature 0.7 | 46.7% / 93% / 0.82 | 47.0% / 94% / 0.73 | |
| v3, median of 5 samples | same, median instead of mode | 47.8% / 94% / 0.82 | 48.0% / 94% / 0.74 | |

## Data-efficiency curves

Nested subsets of one order file, so each smaller set is a prefix of the larger.

**v3 recipe** (the submitted model's):

| Essays (examples) | Balanced: exact / within one / kappa | Real mix: exact / within one / kappa | Grounded |
|---|---|---|---|
| 375 (501) | 37.2% / 76% / 0.72 | 38.0% / 84% / 0.54 | 27% |
| 750 (993) | 45.0% / 88% / 0.80 | 39.3% / 89% / 0.60 | 41% |
| 1,500 (1,928) | 42.8% / 86% / 0.79 | 42.0% / 89% / 0.65 | 34% |
| 2,943 (3,841), v3 | 50.6% / 91% / 0.78 | 51.3% / 97% / 0.75 | 48% |
| 5,322 (6,408), v6 | 43.9% / 95% / 0.81 | 52.3% / 98% / 0.76 | 57% |

**v4 recipe** (square-root mix, no word counts):

| Examples | Balanced: exact / within one / kappa | Real mix: exact / within one / kappa |
|---|---|---|
| 375 | 29.4% / 64% / 0.44 | 37.3% / 85% / 0.40 |
| 750 | 34.4% / 71% / 0.65 | 39.3% / 88% / 0.53 |
| 1,500 | 35.6% / 82% / 0.74 | 49.7% / 94% / 0.68 |
| 2,989 | 36.7% / 83% / 0.73 | 47.3% / 94% / 0.66 |

**Minimum viable dataset:** about 750 essays for a usable scorer (within one point 88-89%, balanced kappa 0.80);
about 3,000 for the best agreement on real essays. Nearly doubling to 5,322 added one point, inside the noise.

## Against frontier models

**Full eval sets, Claude Opus 5.5 with the best prompt** (the calibration facts: length by score, the real score
distribution, "judge against what a student can write"): 48.9% / 92% / 0.82 balanced, 64.3% / 99% / 0.80 real mix.

**Same 30 essays as the prompt-ceiling ablation** (5 per score; best prompt per model, from
[prompt_ceiling_ablation.md](prompt_ceiling_ablation.md)):

| Model | Best prompt | Exact | Within one | Kappa |
|---|---|---|---|---|
| Claude Opus 5.5 | Calibration facts | 17/30 (57%) | 90% | 0.76 |
| GPT-6 Sol | Calibration facts | 17/30 (57%) | 90% | 0.68 |
| **v3 student (1.7B)** | its own short prompt | **15/30 (50%)** | **97%** | **0.84** |
| Claude Opus 5.5 | Structured | 14/30 (47%) | 87% | 0.72 |
| Gemini 3.8 Flash | Structured | 13/30 (43%) | 93% | 0.73 |
| Claude Sonnet 5.5 | Structured | 12/30 (40%) | 90% | 0.72 |
| GPT-6.1 Terra | Few-shot | 11/30 (37%) | 93% | 0.76 |

The calibration-facts prompt was run only on Opus and GPT-6 Sol. With 30 essays the 95% interval is about ±17
points.

**The teacher, Claude Sonnet 5.5, on its own** (its filter-pass scores on 5,329 training essays, with the calibration
facts and six anchor essays), against v3, share right at each true score:

| True score | Sonnet teacher | v3, balanced set | v3, real mix |
|---|---|---|---|
| 1 | 22% | 40% | 50% |
| 2 | 69% | 77% | 50% |
| 3 | 72% | 60% | 51% |
| 4 | 58% | 43% | 52% |
| 5 | 37% | 73% | 71% |
| 6 | 7% | 10% | 14% |
| Weighted to the set's mix | | 44% (Sonnet) vs 51% (v3) | 62% (Sonnet) vs 51% (v3) |

The Sonnet rows are reweighted to each set's score shares; they are not the same essays.

**Opus vs v3 on the real mix**, correct at each true score: 1: 3 vs 8 of 16; 2: 53 vs 36 of 72; 3: 86 vs 60 of 118;
4: 43 vs 34 of 66; 5: 7 vs 15 of 21; 6: 1 vs 1 of 7.

## What the results show

1. **Teacher text, not the scores alone, taught the behavior.** The score-only control never answered 1, 5 or 6;
   v1 with the same number of essays used the whole scale (balanced exact 28% → 39%, kappa 0.63 → 0.80).
2. **The student beats its teacher, and ties Opus, on balanced essays,** by learning the ends of the scale that
   frontier models compress toward the middle (true 5s: v3 71-73%, Sonnet 37%, Opus 7 of 21).
3. **On real essays frontier models lead by 11-13 points,** all of it in the middle scores (2-4) that make up 85% of
   real essays.
4. **Nothing moved that gap.** Contrastive explanations (v5), a different mix (v4), DPO, a 4B student, 1.8× the data
   (v6), a stronger teacher (o3) and a fixed four-sentence structure (v7) all landed at or below v3. v5 and v6 are
   within one seed's spread of v3 (ties); o3, DPO, the 4B and v7 are clearly worse on real essays.
5. **A stronger teacher made a worse student.** Opus agreed with the graders more often than Sonnet (51% vs 48% on
   the same essays) but its more even-handed wording separates neighbouring scores less sharply, and its student
   scored 0.6 points too high on average.
6. **Faithfulness of the written assessment is the weak point of the 1.7B.** Grounded falls from 81% (base) to 48%
   (v3), mostly misstated essay length; it rises with more data (57% at 5,322 essays) and is almost restored by the
   4B student (79%) at the same scores. Giving the teacher true word counts in a fixed structure (v7) made the
   student's length claims accurate (median error 10% vs 18%) but did not raise grounded reliably (35% and 54%) and
   cost accuracy.

## Where the weights are

| Model | Weights |
|---|---|
| v3 (submitted) | Hugging Face `lucycccc/qwen3-1.7b-essay-scorer`, commit `a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e` |
| v2rep | same repo, earlier commit `77749e65` |
| All others | not kept: they were on rented GPU pods that have been deleted or cannot restart. Each can be retrained from its committed data (`data/distill/<name>/`) with the command in its training log (`results/train-<name>.json`). |
