---
license: cc-by-nc-4.0
base_model: Qwen/Qwen3-1.7B
tags: [essay-scoring, education, distillation, qlora]
language: [en]
---

# Qwen3-1.7B essay scorer

Scores a US grade 6-12 student's persuasive or source-based essay on the 1-6 holistic scale the way trained human
graders do. It writes a two-to-four sentence assessment, then a final line `Score: N`.

Base model: `Qwen/Qwen3-1.7B` at revision `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e`, fine-tuned with QLoRA (rank 16,
2 epochs, learning rate 2e-4) and merged to bf16. The LoRA adapter is under `adapter/`.

## Training data (v3, 3,841 examples)

Published as [lucycccc/essay-scoring-distillation](https://huggingface.co/datasets/lucycccc/essay-scoring-distillation)
(with the two eval sets).

Teacher-written assessments (Claude Sonnet 5.5) of 2,943 essays from the Learning Agency Lab Automated Essay Scoring
2.0 set. Each assessment either matched the human score on its own (filter pass) or was written with the human score
given as an answer key. Score-5 essays have one extra assessment and score-6 essays two extra, each written from a
different angle, so the rare top scores are seen in varied wording rather than repeated copies.

## Use

Greedy decoding, Qwen3 thinking turned off, with this system prompt and the essay as the user message
(`Essay:\n\n<text>`):

```
You score essays written by US students in grades 6-12 in response to a persuasive or source-based writing prompt. Read the essay, write a two-to-four sentence assessment of what drives its score, then end with exactly one line: "Score: N", where N is the holistic score from 1 (lowest) to 6 (highest).
```

## Results

Exact match with the human score (within one point, quadratic weighted kappa):

| Model | 180 essays, 30 per score | 300 essays, real score mix |
|---|---|---|
| Base Qwen3-1.7B | 21% (67%, 0.41) | 30% (74%, 0.26) |
| Claude Opus 5.5, best prompt from the prompt-ceiling ablation | 49% (92%, 0.82) | 64% (99%, 0.80) |
| **This model** | **51% (91%, 0.78)** | **51% (97%, 0.75)** |
| Essay word count alone | n/a | about 47% (94%, 0.67) |

On the 180-essay set (equal numbers at every score) this model ties the best frontier prompt: it is better on low
scores and worse on true 6s, which it usually scores 5. On the 300-essay set in the real score mix (mostly 2-4) it
trails that prompt by 13 points, mainly on middle scores. Reruns of the same weights land within a couple of points
(vLLM greedy decoding is not bit-exact). Retraining the same recipe with another random seed gave 47% exact on both
sets, so expect about 47-51% exact and 96-97% within one point on real essays from this recipe.

The written assessment is the weaker part: an LLM judge (Gemini 3.8 Flash) found every claim about the essay true in
48% of assessments on the balanced set, most often failing on the essay's stated length. Trust the score more than
the word count it states.

## Reproduce

On a machine with a GPU and vLLM 0.11.0 (the repo's `scripts/pod_setup.sh`), from the code repository
https://github.com/lucycchi/Distillation_SLM:

```
python eval.py --model lucycccc/qwen3-1.7b-essay-scorer --revision a51fca5e2d6c96414265dd7e28ea0e8b9dc2a12e \
  --eval-set hf://datasets/lucycccc/essay-scoring-distillation/eval_strat.jsonl
```

The weights have not changed since commit `a51fca5e`; later commits to this repo only edit this card.

## License and intended use

Research and education only. The training essays are licensed CC BY-NC 4.0, so this model is released under the
same non-commercial license.
