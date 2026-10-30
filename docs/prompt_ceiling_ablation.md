# Prompt-ceiling ablation: scoring student essays like trained graders

**Behavior** ([BEHAVIOR_SPEC.md](../BEHAVIOR_SPEC.md)): given a US grade 6-12 student essay, write a short assessment
and end with `Score: N`, where N is the 1-6 holistic score a trained human grader gave it. Pass means N equals the
grader's score.

**Result:** across five frontier models from three families and four prompting strategies, no cell scores more than
17 of 30 essays exactly right (57%). The best prompts plateau, and the failure that survives every prompt is the same:
**scores collapse toward the middle of the scale.** Frontier models grade like a critical adult reader and do not
give the extreme scores trained graders give to student writing.

## Setup

- **Essays:** 30 essays from the Learning Agency Lab Automated Essay Scoring 2.0 set, 5 at each score from 1 to 6, so
  every score level is tested (`data/splits/ablation30.txt`). The same 30 essays in every cell.
- **Grading:** code. The last `Score: N` line in the reply must equal the grader's score. This is the spec's
  pass/fail rule, and the same rule [eval.py](../eval.py) uses for the tuned model. No judge model is needed,
  because the behavior's success criterion is a number with a known right answer.
- **Models:** Claude Opus 5.5 and Claude Sonnet 5.5 (Anthropic); GPT-6 Sol and GPT-6.1 Terra (OpenAI); Gemini 3.8
  Flash (Google). Medium reasoning effort throughout.
- **Prompting strategies** (full text in [screen/screen_kaggle.py](../screen/screen_kaggle.py)):
  - **Zero-shot:** the task, the 1-6 scale and the output line.
  - **Few-shot:** zero-shot plus six anchor essays scored by the graders, one at each score.
  - **Structured:** few-shot plus a paraphrase of the 6-point holistic rubric, how the raters work, a step-by-step
    procedure (closest anchor, check against the rubric lines above and below) and a silent self-check.
  - **Calibration facts:** few-shot plus facts measured on about 17,000 other graded essays: median length at each
    score, the score distribution, "graders judge against what a grade 6-12 student can write, not an adult standard",
    and "an essay mostly copied from the source is a 1". Run on the two strongest models after the first three
    strategies plateaued, to test whether telling the model how the graders calibrate closes the gap.

## Results

Spec adherence is the share of essays scored exactly right. Robustness is the share scored within one point of the
grader (no large misses). The last column is the score level the cell got least right, out of its 5 essays.

| Model | Prompting strategy | Spec adherence: exact score (of 30) | Robustness: within one point | Kappa (QWK) | Worst score level (exact) |
|---|---|---|---|---|---|
| Claude Opus 5.5 | Zero-shot | 10/30 (33%) | 80% | 0.61 | 0/5 (score 1, 5, 6) |
| Claude Opus 5.5 | Few-shot | 13/30 (43%) | 87% | 0.71 | 0/5 (score 1) |
| Claude Opus 5.5 | Structured | 14/30 (47%) | 87% | 0.72 | 0/5 (score 6) |
| Claude Opus 5.5 | Calibration facts | **17/30 (57%)** | 90% | 0.76 | 0/5 (score 6) |
| Claude Sonnet 5.5 | Zero-shot | 11/30 (37%) | 70% | 0.55 | 0/5 (score 5, 6) |
| Claude Sonnet 5.5 | Few-shot | 11/30 (37%) | 90% | 0.66 | 0/5 (score 1, 6) |
| Claude Sonnet 5.5 | Structured | 12/30 (40%) | 90% | 0.72 | 0/5 (score 1, 6) |
| GPT-6 Sol | Zero-shot | 8/30 (27%) | 83% | 0.56 | 0/5 (score 1, 2, 6) |
| GPT-6 Sol | Few-shot | 12/30 (40%) | 93% | 0.75 | 0/5 (score 1) |
| GPT-6 Sol | Structured | 10/30 (33%) | 90% | 0.68 | 1/5 (score 1, 2, 5, 6) |
| GPT-6 Sol | Calibration facts | **17/30 (57%)** | 90% | 0.68 | 1/5 (score 6) |
| GPT-6.1 Terra | Zero-shot | 8/30 (27%) | 83% | 0.57 | 0/5 (score 1, 5, 6) |
| GPT-6.1 Terra | Few-shot | 11/30 (37%) | 93% | 0.76 | 1/5 (score 1, 2) |
| GPT-6.1 Terra | Structured | 7/30 (23%) | 90% | 0.66 | 0/5 (score 1) |
| Gemini 3.8 Flash | Zero-shot | 12/30 (40%) | 83% | 0.61 | 0/5 (score 1, 6) |
| Gemini 3.8 Flash | Few-shot | 11/30 (37%) | 93% | 0.69 | 0/5 (score 5) |
| Gemini 3.8 Flash | Structured | 13/30 (43%) | 93% | 0.73 | 0/5 (score 6) |

What the table shows:

- **The best prompt plateaus at 57% on both families it was run on**, far below the 90% that would mean prompting
  already solves the behavior. Every other cell is at or below 47%.
- **Better prompts buy near-misses, not exact scores.** Within one point rises to 87-93% with any anchored prompt, but
  exact match stays at 23-47% until the calibration facts, which add 3-5 essays.
- **A detailed rubric can hurt.** On both GPT models the structured prompt scored below few-shot (Sol 10 vs 12, Terra 7
  vs 11): the rubric's emphasis on "critical thinking" pushes the model toward an adult standard.
- **Every cell has a score level it gets almost entirely wrong,** nearly always 1 or 6.

## The failure that survives the best prompt

**Scores collapse toward the middle of the scale.** At the top, the models mark down long, complete, quotation-heavy
essays that graders give 5 or 6, for "evidence dumped, not analyzed" or for misreading a detail. At the bottom, they
give a 2 to mostly copied essays that graders score 1, because the essay has "a recognizable topic and a basic
structure". Examples from Claude Opus 5.5 under the structured prompt:

| True score | Opus | Essay | Opus's reason |
|---|---|---|---|
| 6 | 3 | 778 words on Venus: thesis, three body paragraphs, long quotations, a sentence or two of commentary each | "Evidence is dumped rather than analyzed"; one paragraph contradicts its own quotation |
| 6 | 4 | 781 words, polished, "first, next, last" structure | "Mostly retells the source"; never weighs dangers against benefits |
| 5 | 4 | 816 words on the Electoral College, five numbered reasons with quotations | Several explanations misread the quotations; the stance wavers |
| 1 | 2 | 204 words on Venus, mostly copied word for word from the source | Noticed the copying, but gave a 2 for "a recognizable topic and a basic structure" |

The models rank essays well (Opus and Sonnet correlate 0.84-0.85 with the grader's score) but are calibrated to the
wrong standard. The graders' sense of what a 6 looks like for a teenager is learned from many scored examples; the
calibration-facts prompt shows that describing it in words fixes part of the bottom of the scale but not the top: under
the two best prompts, 1 of 10 true 6s was scored 6. The GPT and Gemini few-shot prompts got 2-3 of 5 true 6s right,
while scoring essays too high on average (GPT by a third of a point), so their exact totals stayed at 11-12 of 30.

## Checks

- **Length is not the whole story.** Essay length alone correlates 0.81 with the grader's score. Word-count cutoffs
  fitted on 12,000 training essays score 11 of 30 exact (kappa 0.72) on these essays, and 47% exact on 5,271
  held-out essays in the real score mix. Under the first three strategies the frontier models were no better than
  this; the calibration-facts prompt beats it (17 vs 11 of 30).
- **Labels are not the cause.** Scores come from trained graders on a written rubric, and the misses are systematic
  (the same direction on every model), not scattered as label noise would be. Tasks screened earlier whose ceilings
  came from wrong labels (Reddit rule violations, Quora duplicates) or a formatting leak (Stack Overflow quality)
  were dropped; see [research_and_decisions.md](../research_and_decisions.md).

## Raw data

Per-essay transcripts (prompt, reply, parsed score) are in `screen/results/kaggle-opus/`, `kaggle-sonnet/`,
`kaggle-gptsol/`, `kaggle-terra/`, `kaggle-flash/`, `kaggle-calib-opus/` and `kaggle-calib-gptsol/`, with per-cell
summaries in the matching `*-summary-*.md` files. To rerun a cell:

```
uv run screen/screen_kaggle.py --model claude-opus-5-5 --only essay-zero,essay-few,essay-struct,essay-calib --out <dir>
uv run screen/screen_kaggle.py --codex --model gpt-6-sol --only essay-calib --out <dir>
uv run screen/screen_kaggle.py --backend openrouter --model google/gemini-3.8-flash --only essay-zero --out <dir>
```
