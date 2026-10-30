# Brainlift outline: distilling grader calibration into a 1.7B essay scorer

An outline for the Brainlift the PRD asks for: "your behavior thesis, and whether data → behavior held, with
evidence", plus the minimum viable dataset size. Each section lists the claim to make and the evidence behind it.
Numbers marked "to fill" come from runs still to do before the final submission (Sunday).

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
  but cannot count words. The score improved while the explanation got less faithful, so the next data change
  removes numeric word counts from the training targets.
- **To fill:** the staff held-out set result.

## 5. Minimum viable dataset size

- Points so far (balanced set, kappa): 400 examples 0.53; 1,488 0.80; 2,943 0.74 (same recipe); with rebalancing,
  2,943 at 51% exact.
- **To fill (required by Sunday):** at least 4 checkpoints from one recipe at nested sizes (for example 375 / 750 /
  1,500 / 3,000), all on both eval sets plus the staff set, with spec adherence (exact) and robustness (within one)
  plotted against N. State the smallest N that holds the behavior and why.

## 6. What I would do next

- **v4 data change:** train closer to the real score mix while keeping the top-score rewrites, to recover the middle
  scores without losing the extremes.
- **True 6s:** pull more score-6 essays from the full PERSUADE corpus (with de-duplication against the eval sets), or
  contrastive 5-vs-6 teacher pairs.
- **Stretch (from the PRD's ladder):** preference tuning on on-spec vs off-spec scores; an adversarial set (very long
  but empty essays, copied essays, off-topic essays).

## 7. Sources to cite

- Prompt-ceiling ablation: [docs/prompt_ceiling_ablation.md](docs/prompt_ceiling_ablation.md)
- Every screen and decision, dated: [research_and_decisions.md](research_and_decisions.md)
- Model: `lucycccc/qwen3-1.7b-essay-scorer`, weights commit `a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e`
- Data: Learning Agency Lab Automated Essay Scoring 2.0 (PERSUADE corpus), CC BY-NC 4.0
- Bucher and Martini (2024), "Fine-Tuned 'Small' LLMs (Still) Significantly Outperform Zero-Shot Generative AI Models
  in Text Classification" (arXiv 2406.08660)
