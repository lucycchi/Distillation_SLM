# Behavior Spec: score student essays the way trained graders do

## The behavior

> Given a student's persuasive or source-based essay (US grades 6-12), the model writes a short assessment and ends
> with one line, `Score: N`, where N is the holistic score from 1 to 6 that a trained human grader gave the essay.

**Pass:** the last `Score: N` line in the reply equals the grader's score. A reply with no such line fails.

The assessment is two to four sentences naming what drove the score. It is not graded; the score is.

## Why this behavior

Automated essay scoring is a working business: test vendors and ed-tech products score millions of essays, and what
they need is agreement with *their* trained graders. A small model fits that job: it runs on the vendor's or school's
own servers (student essays are protected under FERPA), costs a fraction of a cent per essay, and gives the same essay
the same score every time.

## Prompt ceiling (summary)

Four frontier models from three families, four prompting strategies, the same 30 essays (5 per score):

| Model | Zero-shot | Few-shot (6 anchor essays) | Structured (anchors, rubric, procedure, self-check) | Calibration facts (anchors, grader norms, length by score, score mix) |
|---|---|---|---|---|
| Claude Opus 5.5 | 33% | 43% | 47% | **57%** |
| Claude Sonnet 5.5 | 37% | 37% | 40% | not run |
| GPT-6 Sol | 27% | 40% | 33% | **57%** |
| GPT-6.1 Terra | 27% | 37% | 23% | not run |
| Gemini 3.8 Flash | 40% | 37% | 43% | not run |

**Failure mode that survives the best prompt:** scores collapse toward the middle of the scale. The models grade like a
critical adult reader. They mark down long, complete, quotation-heavy essays that graders give 5 or 6, and they give
mostly copied essays a 2 that graders score 1. Telling them how the graders calibrate fixes part of the bottom end
but plateaus at 57%. Details and raw transcripts: [research_and_decisions.md](research_and_decisions.md).

## Data

Learning Agency Lab Automated Essay Scoring 2.0 (17,307 essays, scores from trained graders), from the Hugging Face
copy `jatinmehra/Automated-Essay-Scoring-2.0` pinned at revision `2a3940ab` (CC BY-NC 4.0).
[data/build_splits.py](data/build_splits.py) rebuilds every split from that revision and checks it. Only the essay IDs
are committed ([data/splits/](data/splits/)).

| Split | Essays | Use |
|---|---|---|
| `eval_strat` | 180 (30 per score) | Main eval set: every score level tested equally |
| `eval_natural` | 300 (real score mix, mostly 2-4) | Second eval set: how the model does on real traffic |
| `ablation30` | 30 (5 per score, inside `eval_strat`) | The prompt-ceiling essays; tuned results are also reported on these |
| `anchors` | 6 (one per score) | Shown in the frontier prompts; never trained or evaluated on |
| `train_pool` | 16,821 | The only source of training data |

## Metrics

Reported for every model on every eval set:

- **Exact match** (the pass rate): the headline number.
- **Within one point** and **quadratic weighted kappa** (agreement with the graders, the standard essay-scoring metric).
- **Score by true score**: whether the middle-of-the-scale collapse is fixed.
- **Format failures**: replies with no `Score:` line.

## Bars to beat

| Comparison | Exact on `ablation30` | Exact on `eval_natural` | Kappa |
|---|---|---|---|
| Best frontier prompt (Opus 5.5 and GPT-6 Sol, calibration facts) | 57% | not run yet | 0.68-0.76 |
| Word count only (cutoffs fitted on training essays) | 37% | about 47% (on a 5,271-essay holdout) | 0.67-0.72 |
| Base Qwen3-1.7B, same prompt as the tuned model | to measure | to measure | to measure |

Success: the tuned model beats the best frontier prompt on exact match on `eval_strat`, and clearly beats word count
on both eval sets.

## Out of scope

Trait scores (organization, conventions), feedback to students, essays outside grades 6-12 or outside these writing
prompts, and any score other than the single holistic score.
