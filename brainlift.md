# Brainlift: distilling grader calibration into a 1.7B essay scorer

**Owner:** Lucy Chi · **Model:** [lucycccc/qwen3-1.7b-essay-scorer](https://huggingface.co/lucycccc/qwen3-1.7b-essay-scorer),
commit `a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e` · **All numbers:** [docs/results.md](docs/results.md) · **Dated
log of every experiment:** [research_and_decisions.md](research_and_decisions.md)

## Purpose

**The behavior** ([BEHAVIOR_SPEC.md](BEHAVIOR_SPEC.md)): given a US grade 6-12 student's persuasive or source-based
essay, the model writes a short assessment and ends with `Score: N`, where N is the 1-6 holistic score a trained
human grader gave the essay. Pass = the score equals the grader's. A stranger can mark any reply pass or fail with
the essay's grader score and one regular expression.

**Why it matters:** automated essay scoring is a working business. Test vendors and writing tools need agreement
with *their* trained graders, at volume, on their own servers (student essays are protected under FERPA), at a
fraction of a cent per essay. A 1.7B model fits that job; a frontier API does not.

**The question:** can a frontier teacher that cannot do the behavior itself teach a 1.7B student to do it, when the
training data supplies the graders' answers?

**In scope:** the single holistic score, the two eval sets below, and the written assessment's faithfulness to the
essay. **Out of scope:** trait scores, feedback to students, essays outside grades 6-12 or these writing prompts.

**How it is measured** (the PRD's two required metrics, on two frozen eval sets never used in training):

- **Spec adherence** = exact match with the grader's score. **Robustness** = within one point (no large misses).
  Quadratic weighted kappa is reported beside them as the field's standard agreement metric.
- **Balanced set:** 180 essays, 30 at each score. Tests whether the whole scale is used.
- **Real-mix set:** 300 essays in the real score distribution (85% are 2-4). Tests real traffic.
- An LLM judge (Gemini 3.8 Flash, a different family from the teacher) checks every written assessment on the
  balanced set for **grounded** (every claim about the essay is true) and **consistent** (the score follows from the
  text). Raw per-essay verdicts are in each run's `judge.jsonl`.

## Behavior thesis

> **The gap between frontier models and trained essay graders is calibration, not understanding. Calibration is
> tacit: it cannot be written into a prompt, but it can be distilled from scored examples, even by a teacher that
> does not have it, if the training data carries the graders' answers.**

Two halves, each tested.

**1. Prompting has a ceiling below the bar** ([docs/prompt_ceiling_ablation.md](docs/prompt_ceiling_ablation.md)).
Five frontier models from three families (Claude Opus and Sonnet, GPT-6 Sol and Terra, Gemini Flash), four prompting
strategies (zero-shot, few-shot with six anchor essays, a structured rubric with a self-check, and stated calibration
facts), the same 30 essays:

- Best cell: 17 of 30 exact (57%), Opus and Sol with the calibration facts. Zero-shot was 27-40%.
- The models *rank* essays well (Opus and Sonnet correlate 0.84-0.85 with the grader) but score them to the wrong
  standard. **The failure mode that survives every prompt:** scores collapse toward the middle. Models grade like a
  critical adult reader, marking down long, complete, quotation-heavy essays that graders give 5 or 6 ("evidence
  dumped, not analyzed") and giving mostly copied essays a 2 that graders score 1.
- More instruction did not fix it: a detailed rubric made both GPT models *worse* than few-shot. Telling the model the
  graders' norms (median length at each score, the score distribution, "judge against what a student can write")
  helped most, then plateaued.
- On the full eval sets, Opus with the best prompt reaches 48.9% (balanced) and 64.3% (real mix).

**2. Scored examples carry what the prompt cannot.** The base Qwen3-1.7B, given the same prompt as the tuned model,
scores 21% exact on the balanced set. The tuned model scores 51%, uses the whole scale, and ties the best frontier
prompt there (next section).

## Did data → behavior hold?

**Mostly yes for the score; no for the written explanation.** Every improvement came from a data change. The training
configuration (QLoRA rank 16, 2 epochs, learning rate 2e-4) never changed between versions, as the PRD asks.

### How the data was built

The teacher is Claude Sonnet 5.5 with the best frontier prompt plus six anchor essays. Two passes per essay:

1. **Filter pass:** the teacher scores the essay blind; code keeps the assessment only if its score equals the
   grader's.
2. **Answer-key pass,** for essays the teacher missed: the teacher is told the grader's score and writes the
   assessment that explains it. Code rejects any reply that mentions graders or a given score, and every target must
   be 1-6 sentences and at most 150 words.

The inputs (the essay and the student's prompt) never change; only the teacher's text is distilled.

### The progression

Exact / within one / kappa, from the same two eval sets:

| Model | Data change | Balanced set (180) | Real-mix set (300) |
|---|---|---|---|
| Base Qwen3-1.7B | none | 21% / 67% / 0.41 | 30% / 74% / 0.26 |
| Score-only control | 1,500 essays, grader's score only, no teacher text | 28% / 76% / 0.63 | 45% / 94% / 0.59 |
| First dataset (v1) | 1,488 essays with teacher assessments | 39% / 87% / 0.80 | 46% / 93% / 0.67 |
| v2 | 2,943 essays, rebalanced toward 5s and 6s (repeated copies) | 51% / 91% / 0.80 | 47% / 94% / 0.73 |
| **Published model (v3)** | **repeated copies replaced by varied teacher rewrites** | **51% / 91% / 0.78** | **51% / 97% / 0.75** |
| Claude Opus 5.5, best prompt | frontier reference | 49% / 92% / 0.82 | 64% / 99% / 0.80 |
| Staff held-out set | | run by staff at grading time with `eval.py` | |

### What held, with evidence

- **The teacher's text, not the scores, taught the behavior.** The score-only control, trained on the same kind of
  essays with no teacher text, never once answered 1, 5 or 6. The first teacher dataset, at the same size, used the
  whole scale: balanced exact 28% → 39%, kappa 0.63 → 0.80.
- **A teacher taught what it could not do.** On its own, Sonnet scored only 7% of true 6s and 22% of true 1s
  correctly. The student, trained on its answer-key text, gets 71-73% of true 5s right, where Opus gets 7 of 21.
- **Failures were diagnosed from evals and fixed with data.**
  - *Failure 1 (the required v2 data fix):* the first model put true 5s and 6s a point low, the same compression as
    the frontier models: 14 of 30 true 5s scored 4, and 21 of 30 true 6s scored 5. It had seen only 246 score-5 and
    94 score-6 examples. Fix: a second teacher batch of 1,455 essays weighted toward 5s, with 5s and 6s repeated in
    training. Balanced exact 39% → 51%. The same 2,943 essays without the repeats reached only 42%, so the
    rebalancing, not the extra volume, did most of it.
  - *Failure 2:* the rebalanced data repeated rare top-score essays, which pushed middle essays up on the real mix
    (47%). Fix: replace each repeat with a fresh teacher assessment written from a different angle. Real mix 47% →
    51%, within one 94% → 97%, with the balanced set unchanged.
- **Against the bars set before training:** the tuned model beats the base model by 30 points on balanced essays and
  21 on real ones. It matches the best frontier prompt on balanced essays (50.6% vs 48.9%; a tie within the ±7-point
  interval) and is better at the ends of the scale. It beats essay length alone (37% on the 30 ablation essays vs
  the model's 50%; about 47% vs 51% on real essays).

### What did not hold

- **Real essays.** Opus with the best prompt still leads by 13 points on the real mix, all of it on scores 2-4. The
  student is better at the extremes, but the extremes are 14% of real essays.
- **True 6s.** The student gets 3 of 30. Only 118 score-6 essays exist in the whole training pool, and 109 passed the
  teacher checks.
- **The explanation.** The judge found the tuned model's assessments grounded only 48% of the time, against 81% for
  the base model. 44 of the 93 failures misstate the essay's length. The teacher's counts were accurate, but the
  student learned to *state* a word count without being able to *count*. The score got better while the explanation
  got less faithful.
- **One run's number is not the recipe's number.** Retraining v3's exact data with another seed gave 47.2% balanced
  and 47.0% real mix. The recipe's real range is about 47-51% exact and 96-97% within one, and any difference under
  about 4 points is a tie.

### Seven attempts to close the real-mix gap; none beat v3

| Attempt | What changed | Balanced exact / kappa | Real-mix exact / kappa | Verdict |
|---|---|---|---|---|
| v4 | closer to the real score mix, word counts removed from targets | 37% / 0.73 | 47% / 0.66 | worse; removing counts alone cost about 4 points |
| v5 | contrastive rewrites for 2-4 ("a 3, not a 2 or a 4") | 52% / 0.84 | 48% / 0.75 | tie |
| DPO (stretch) | preference pairs: answer-key text preferred over the teacher's off-by-one replies | 44% / 0.85 | 31% / 0.64 | worse: pushed scores to the extremes |
| Qwen3-4B | v3's data on a 2.4× larger student | 49% / 0.86 | 41% / 0.75 | worse on real essays; grounded 79% |
| v6 | 1.8× the essays (5,322) | 44% / 0.81 | 52% / 0.76 | tie |
| Opus teacher (o3) | v3's recipe with Opus writing the data | 44% / 0.71 | 39% / 0.58 | worse; scores 0.6 too high |
| v7 | one fixed four-sentence structure, true word counts given to the teacher | 32-42% / 0.48-0.77 | 36-44% / 0.39-0.70 | worse on both seeds |
| Vote over 5 samples | inference change, not data | 47-48% / 0.82 | 47-48% / 0.74 | no gain over one greedy reply |

**DPO delta over SFT alone** (the PRD's first stretch item): −6 points exact on the balanced set and −20 on the real
mix. The preference pairs mostly said "the teacher was one point off, toward the middle", so DPO learned "move away
from the middle" and overshot.

## Minimum viable dataset size

Nested subsets of the published model's training order (each smaller set is the start of the larger), same recipe,
same eval sets:

| Essays (training examples) | Balanced: exact / within one / kappa | Real mix: exact / within one / kappa | Grounded |
|---|---|---|---|
| 375 (501) | 37% / 76% / 0.72 | 38% / 84% / 0.54 | 27% |
| 750 (993) | 45% / 88% / 0.80 | 39% / 89% / 0.60 | 41% |
| 1,500 (1,928) | 43% / 86% / 0.79 | 42% / 89% / 0.65 | 34% |
| **2,943 (3,841), published** | **51% / 91% / 0.78** | **51% / 97% / 0.75** | 48% |
| 5,322 (6,408) | 44% / 95% / 0.81 | 52% / 98% / 0.76 | 57% |

**Stated minimum viable dataset size: about 3,000 essays (3,841 training examples).**

**Why there, and not lower:** "holds the behavior" means it beats what you get without training on both eval sets.
That means beating the essay-length baseline on real essays (about 47%) and staying within one point at least 90% of
the time.

- At 750 essays the student has already learned the *scale*: kappa 0.80 on the balanced set and every score in use.
  But it is right on only 39% of real essays, below essay length alone and below the score-only control.
- At 1,500 it is still at 42%.
- Only at about 3,000 does spec adherence on real essays (51%) clear those baselines, with robustness above 90% on
  both sets (91% and 97%).

**Why not higher:** nearly doubling to 5,322 essays added one point on the real mix, inside the 4-point seed noise.
It lost points on the balanced set, because the pool had run out of 5s and 6s, so the new data was all middle
scores. Grounded does keep rising with data (48% → 57%). If the explanation's faithfulness matters as much as the
score, the minimum moves up.

**Caveats:** one seed per point, and nothing between 1,500 and 2,943 was tested, so the true minimum may sit lower
in that range.

## Spiky points of view

1. **Fine-tuning a small model is for tacit calibration, not rules.** Before choosing this behavior I screened 23
   candidates: style rules, refusals, Socratic tutoring, a never-confirm interviewer, Lung-RADS from a rule table. A
   structured prompt with a silent self-check held almost every one on Opus and Sonnet, even over 25 turns. Grading
   was the behavior prompts could not carry, because the knowledge is in 17,000 graded examples, not in any rubric.
2. **A teacher can teach what it cannot do, if you hand it the answer key.** Sonnet got 7% of true 6s right on its
   own. Half the training text was written with the grader's score given to it, and the student learned the top of
   the scale that its teacher could not find.
3. **The best teacher is not the most accurate one.** Opus agreed with the graders more often than Sonnet (51% vs 48%
   on the same essays), yet its student was 12 points worse on real essays and scored 0.6 points too high. Opus's
   more even-handed prose separates neighbouring scores less sharply. A student copies the *wording*, so the teacher
   to pick is the one whose wording tracks the score.
4. **Data shape beats data volume, until the labels run out.** Rebalancing the same 2,943 essays moved balanced exact by
   9 points (42% → 51%); adding 2,400 more essays moved real-mix exact by 1. Beyond about 3,000 examples, the remaining errors are 3-vs-4 calls
   that the human graders themselves disagree on. The winning Kaggle systems on this dataset, trained on all ~17,000
   essays and writing no explanation, reached a kappa of about 0.84. This student reaches 0.75 while writing its
   reasons.
5. **A better score can come with a worse explanation, and only a separate check shows it.** Exact-match grading saw
   steady progress while the written assessments became less true to the essay (81% → 48% grounded). A 4B student
   restores faithfulness (79%) at similar balanced-set accuracy (49%), which suggests the 1.7B's limit is in
   faithful explanation, not in scoring.

## What I would do next

- **True 6s** need essays from outside this dataset; the pool's 118 are not enough to learn the top of the scale.
- **Faithfulness:** give the teacher true word counts but keep free-form targets. The fixed-structure attempt (v7)
  changed both at once, made length claims accurate (median error 10% vs 18%), and lost accuracy, so I cannot yet
  say which change did which. Or move to the 4B student where explanation quality matters.
- **An adversarial set** (very long but empty essays, copied essays, off-topic essays) to test robustness beyond
  clean inputs.

## Sources

- Learning Agency Lab, Automated Essay Scoring 2.0 (PERSUADE corpus), 17,307 graded essays, CC BY-NC 4.0; Hugging
  Face copy `jatinmehra/Automated-Essay-Scoring-2.0` at revision `2a3940ab`.
- Learning Agency Lab, "Automated Essay Scoring 2.0" Kaggle competition (2024): top systems on this data, scored by
  quadratic weighted kappa.
- Bucher and Martini (2024), "Fine-Tuned 'Small' LLMs (Still) Significantly Outperform Zero-Shot Generative AI Models
  in Text Classification", arXiv 2406.08660.
- Rafailov et al. (2023), "Direct Preference Optimization", arXiv 2305.18290 (the DPO loss in [dpo.py](dpo.py)).
- This project: [prompt-ceiling ablation](docs/prompt_ceiling_ablation.md), [all results](docs/results.md),
  [experiment log](research_and_decisions.md), training data in [data/distill/](data/distill/).
