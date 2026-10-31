# Brainlift outline: distilling grader calibration into a 1.7B essay scorer

An outline for the Brainlift the PRD asks for: "your behavior thesis, and whether data → behavior held, with
evidence", plus the minimum viable dataset size. Each section lists the claim to make and the evidence behind it.
Numbers marked "to fill" are still to come (the staff held-out set).

## 1. Purpose

- **Behavior:** given a US grade 6-12 student essay, write a short assessment and give the 1-6 holistic score a
  trained human grader would give ([BEHAVIOR_SPEC.md](BEHAVIOR_SPEC.md)).
- **Why it matters:** automated essay scoring is a working business (test vendors, ed-tech writing tools). Buyers need
  agreement with their own trained graders, at volume, privately (student essays are protected under FERPA) and
  cheaply. A small model on the buyer's own hardware fits that.
- **The question this project answers:** can a frontier teacher that cannot do the behavior itself still teach a
  1.7B student to do it, when the training data supplies the graders' answers?

## 2. Behavior thesis

**Thesis:** the gap between frontier models and trained graders is calibration, not understanding, and calibration
is learned from scored examples, not from instructions.

Evidence for the first half (from the prompt-ceiling ablation, [docs/prompt_ceiling_ablation.md](docs/prompt_ceiling_ablation.md)):

- Frontier models rank essays well (Opus and Sonnet correlate 0.84-0.85 with the grader's score) but score them to
  the wrong standard: long, quotation-heavy essays graders give 5-6 are marked down for "evidence dumped, not
  analyzed"; mostly copied essays graders give 1 get a 2.
- 5 models, 3 families, 4 prompting strategies, 30 essays: best 17 of 30 exact (57%). On the full 180-essay balanced
  set the best prompt is 49%; on 300 essays in the real score mix, 64%. All far below 90%.
- A detailed rubric made GPT worse (structured below few-shot on both GPT models); stating the graders' calibration
  facts (length by score, score distribution, "judge against what a student can write") helped most but plateaued.

## 3. Spiky points of view

Claims a reasonable person could disagree with, each backed by this project's data:

1. **Rule-following behaviors are the wrong targets for fine-tuning in 2026.** Across 23 behaviors screened (style
   rules, refusals, Socratic tutoring, a never-confirm interviewer, Lung-RADS from a rule table), a structured prompt
   with a silent self-check held almost every one on Opus and Sonnet, even over 25 turns. What prompts cannot carry
   is tacit calibration.
2. **A teacher can teach what it cannot do.** Sonnet matched the grader on only 8 of 100 true 6s and 22% of true 1s
   on its own, yet teacher assessments written with the grader's score as an answer key taught the student to use the
   whole scale. The score-only control, trained on the same essays with no teacher text, never answered 1, 5 or 6.
3. **Data mix matters more than data volume.** Doubling the data barely moved exact match (v1 39% → v2 42%);
   rebalancing toward the top scores lifted it to 51%. But oversampling the extremes also cost accuracy on the real
   score mix, where the best frontier prompt (which states the real distribution) leads by 13 points.
4. **Published "LLMs are bad at X" gaps are often artifacts.** Stack Overflow quality's fine-tuned lead came from a
   formatting leak (raw markdown vs HTML by class; cleaned, a bag-of-words model drops from 0.85 to 0.69). Reddit
   rule and Quora duplicate ceilings were wrong labels. The fake-review gap (GPT-4o 58%) is gone: current models score
   93% zero-shot.

## 4. Did data → behavior hold?

Show the progression on the same two eval sets (exact / within one point):

| Model | Data change | Balanced (180) | Real mix (300) |
|---|---|---|---|
| Base Qwen3-1.7B | none | 21% / 67% | 30% / 74% |
| Score-only control | 1,500 human scores, no teacher | 28% / 76% | 45% / 94% |
| v1 | 1,488 teacher assessments | 39% / 87% | 46% / 93% |
| v2 | + 1,455 more, top scores repeated | 51% / 91% | 47% / 94% |
| v3 (published) | top-score repeats replaced by varied teacher rewrites | 51% / 91% | 51% / 96% |
| Opus 5.5, best prompt | (frontier reference) | 49% / 92% | 64% / 99% |

Points to make:

- **Held:** the teacher's assessments, not the scores alone, are what moved the student (control vs v1).
- **Held:** each failure was diagnosed from evals and fixed with a data change: top-end compression (v1) fixed by
  rebalancing (v2); repeats overcorrecting middle scores (v2) eased by varied rewrites (v3).
- **Partly held:** the student ties the frontier on balanced essays and is better at the bottom of the scale, but
  trails it by 13 points on the real mix and never learned true 6s (3 of 30). Only 109 score-6 essays exist in the
  training pool.
- **Did not hold for the written assessment:** an LLM judge (Gemini 3.8 Flash) found the tuned model's assessments
  grounded in the essay only 48% of the time, against 81% for the base model; 44 of the 93 failures misstate the
  essay's length. The teacher's counts were accurate (3% off by more than 25%); the student learned to state a count
  but cannot count words. The score improved while the explanation got less faithful.
- **Run-to-run noise:** retraining v3's exact data with another seed gave 47.2% balanced and 47.0% real mix, so the
  recipe's accuracy is a range (about 47-51% exact, 96-97% within one on real essays), not the single 51%. Any change
  smaller than about 4 points is a tie.
- **To fill:** the staff held-out set result.

**After v3: seven attempts to close the real-mix gap, none beat it** (exact / kappa;
[docs/results.md](docs/results.md)):

| Attempt | What changed | Balanced (180) | Real mix (300) | Verdict |
|---|---|---|---|---|
| v4 | real-ish score mix, word counts removed from targets | 37% / 0.73 | 47% / 0.66 | worse; removing counts cost about 4 points |
| v5 | contrastive rewrites for 2-4 ("a 3, not a 2 or a 4") | 52% / 0.84 | 48% / 0.75 | tie |
| DPO | preference pairs: answer-key text over the teacher's off-by-one replies | 44% / 0.85 | 31% / 0.64 | worse: pushed scores to the extremes |
| Qwen3-4B | v3's data on a 2.4× larger student | 49% / 0.86 | 41% / 0.75 | worse on real essays; grounded 79% |
| v6 | 1.8× the essays (5,322) | 44% / 0.81 | 52% / 0.76 | tie |
| o3 | Opus as the teacher instead of Sonnet | 44% / 0.71 | 39% / 0.58 | worse |
| v7 | one fixed four-sentence structure, true word counts given to the teacher | 32-42% / 0.48-0.77 | 36-44% / 0.39-0.70 | worse on both seeds |
| Vote | 5 sampled replies, mode or median | 47-48% / 0.82 | 47-48% / 0.74 | no gain over greedy |

- **A stronger teacher made a worse student.** Opus agreed with the graders more often than Sonnet (51% vs 48% on the
  same essays), but its student scored 0.6 points too high: Opus's more even-handed wording separates neighbouring
  scores less sharply. What the student needs is text whose wording tracks the score.
- **Faithfulness can be fixed in the data, not by capacity alone.** The 4B student restored grounded to 79% at the
  same scores; v7, given true word counts, made length claims accurate (median error 10% vs 18%) but its fixed
  template cost accuracy.
- **Where the ceiling likely is:** frontier models lead only on middle scores (2-4), where adjacent human scores are
  themselves noisy. The best Kaggle systems on this data, trained on all ~17,000 essays and writing no explanation,
  reached kappa about 0.84; v3 is at 0.75 while also writing its reasons.

## 5. Minimum viable dataset size

Nested subsets of v3's order file (each smaller set is a prefix of the larger), exact / within one / kappa:

| Essays (examples) | Balanced (180) | Real mix (300) | Grounded |
|---|---|---|---|
| 375 (501) | 37% / 76% / 0.72 | 38% / 84% / 0.54 | 27% |
| 750 (993) | 45% / 88% / 0.80 | 39% / 89% / 0.60 | 41% |
| 1,500 (1,928) | 43% / 86% / 0.79 | 42% / 89% / 0.65 | 34% |
| 2,943 (3,841), v3 | 51% / 91% / 0.78 | 51% / 97% / 0.75 | 48% |
| 5,322 (6,408), v6 | 44% / 95% / 0.81 | 52% / 98% / 0.76 | 57% |

- **About 750 essays** give a usable scorer: within one point 88-89% and balanced kappa 0.80, the whole scale used.
- **About 3,000** give the best agreement on real essays; nearly doubling to 5,322 added one point, inside seed noise.
- Spec adherence (exact) and robustness (within one) rise together up to 3,000, then flatten.

## 6. What I would do next

- **True 6s:** only 109 score-6 essays exist in the training pool and the student gets 3 of 30 right. More 6s would
  have to come from outside this dataset.
- **Faithfulness:** combine v3's free-form targets with true word counts given to the teacher (v7 changed both the
  structure and the counts at once), or move to the 4B student if grounded matters more than the last points of
  exact match.
- **An adversarial set** (very long but empty essays, copied essays, off-topic essays) to test robustness beyond the
  two eval sets.

## 7. Sources to cite

- Prompt-ceiling ablation: [docs/prompt_ceiling_ablation.md](docs/prompt_ceiling_ablation.md)
- Every screen and decision, dated: [research_and_decisions.md](research_and_decisions.md)
- Model: `lucycccc/qwen3-1.7b-essay-scorer`, weights commit `a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e`
- Data: Learning Agency Lab Automated Essay Scoring 2.0 (PERSUADE corpus), CC BY-NC 4.0
- Bucher and Martini (2024), "Fine-Tuned 'Small' LLMs (Still) Significantly Outperform Zero-Shot Generative AI Models
  in Text Classification" (arXiv 2406.08660)
