# Research and Decisions Log

A running log of what has been researched and decided for the "Train Your Own Small Learning Model"
project. Newest entries go at the bottom of each day. Each entry says whether it is **research**
(something learned or proposed) or a **decision** (something the user chose), so suggestions are not
mistaken for commitments.

---

## 2026-10-28 (Wednesday)

### Research: what the PRD requires

Source: [G7_W7_Train_Your_Own_Small_Learning_Model_PRD.pdf](G7_W7_Train_Your_Own_Small_Learning_Model_PRD.pdf)

- **Goal:** fine-tune a small open model (QLoRA) so it reliably holds one narrow, falsifiable behavior,
  and prove with numbers that the tuned model beats the base model at it.
- **The data is the deliverable.** About 80% of the outcome comes from the distilled and filtered
  dataset, not the training run. A weak model is treated as a data problem, not a hyperparameter problem.
- **First gate, the Behavior Spec:** one or two sentences a stranger could use to mark any output
  pass/fail. It doubles as the data-generation rubric and the eval criterion.
- **Project rules:** one target and one context; no training before the eval harness exists; don't
  chase capability benchmarks.
- **Prompt-ceiling ablation (required):** at least 2 frontier models from different families × at
  least 3 prompting strategies (zero-shot, few-shot, structured or chain-of-thought system prompt) ×
  at least 30 scenarios each, scored with the same LLM-as-judge rubric used later. Report mean spec
  adherence and robustness per cell, plus the failure mode that survives the best prompt. If prompting
  doesn't plateau, staff send you back to pick a harder behavior.
- **Data-efficiency curve (required):** at least 4 checkpoints at different dataset sizes, all
  evaluated on the same eval set (own set plus the staff held-out set). Justify the smallest dataset
  size that holds the behavior. Two points are due at the early submission.
- **Verification requirements:** public Hugging Face checkpoint with commit hash; one-command
  `eval.py --model <hf-repo-id> --eval-set <path>`; raw per-example judge transcripts as JSONL; the
  harness must also run on a staff held-out set; pinned model and eval-code commit hashes; live
  base-vs-tuned comparison on a grader-supplied prompt in the demo; ablation scripts and training logs
  rerunnable.
- **Deadlines:** early submission Thursday 2026-10-29 at midnight; final submission Sunday
  2026-11-01 at noon.
- **Early submission contents:** final spec, the full prompt-ceiling ablation report, committed eval
  harness, an end-to-end generate → train → eval smoke test, first real dataset and QLoRA run, first
  base-vs-tuned numbers, one failure mode fixed through a data change (a v2 dataset), at least 2 points
  on the data-efficiency curve, and draft artifacts (dataset shape, checkpoint, Brainlift).
- **Stack suggested by the PRD:** Qwen3 0.6B / 1.7B / 4B Instruct (alternatives: Llama 3.2, Gemma 3,
  SmolLM3); Unsloth for QLoRA; one A100 or H100 on Modal, RunPod or Colab; any frontier model as
  teacher, with costs covered.

### Research: the tension between the prompt-ceiling test and distillation

The prompt-ceiling ablation must show frontier models *can't* reliably do the behavior, yet a frontier
model is the teacher that writes the training data. Two ways around it were identified:

1. **Generate many, keep only passing outputs.** A strong automatic check (code, or a strict judge)
   filters teacher outputs, so the check becomes the most important piece of the pipeline. This favors
   behaviors where frontier models succeed about 50–85% of the time and outputs can be checked by code.
2. **Give the teacher privileged information** the student never sees: an answer key, a long
   scaffold, or a critique-and-rewrite step. The student learns the behavior from a short prompt.

### Research: suggested build order and pitfalls

Proposed order, following "no training before the eval exists":

1. Behavior spec, confirmed by having someone else grade 10 outputs with it.
2. Scenario generator, building the eval set first; spread across topics, personas and pressure
   levels; deduplicate against training prompts with embeddings.
3. Judge plus code check, one rubric with two scores (spec adherence, robustness). Use a judge from a
   different model family than the teacher. Hand-label about 30 outputs and report agreement.
4. Prompt-ceiling ablation early, because it decides whether staff approve the behavior.
5. Data pipeline: teacher → code filter → judge filter, logging the rejection rate.
6. Training: Qwen3-1.7B Instruct with Unsloth QLoRA, with thinking turned off
   (`enable_thinking=False`) in both training and eval.
7. Data-efficiency curve with nested subsets (for example 1600 / 800 / 400 / 200 / 100), same seed and
   settings, so only dataset size changes.

Pitfalls noted: design `eval.py` for one-command reruns from day one (vLLM for speed); record HF
revision and git commit for every number; write raw judge JSONL on every run; the v2 fix must change
the data, not hyperparameters, so log failure modes as they appear; a small Gradio app on a Hugging
Face Space or Modal running base and tuned side by side covers the demo requirements.

Timing suggestion: spec, eval harness and prompt-ceiling ablation on Wednesday; data, training and the
v2 fix on Thursday.

### Research: candidate behaviors and their risk ratings

Each idea was rated on four risks: **prompt ceiling** (frontier models already pass ~90%+),
**learnability** (a 1.7B model can't do it), **grading** (fuzzy pass/fail line) and **build cost**
(scenarios or data are slow to make).

| Candidate behavior | Checked by | Risk | Main reason |
|---|---|---|---|
| Question-only Socratic tutor (every sentence is a question, for a whole conversation) | Code | Low | Easy to check; models slip into explaining under "just tell me" pressure |
| Fixed reading level (Flesch-Kincaid ≤ 3 while staying accurate) | Code plus judge | Low–medium | Frontier models drift back to adult vocabulary on hard topics |
| Never-confirm interviewer (never says whether an answer was right) | Judge plus regex | Low | Agreeableness leaks by turn 3–4; a style rule a small model can learn. Needs a simulated candidate and a clear rule on phrases like "Interesting, tell me more" |
| Asks for missing details (recipe scaler or unit converter never fills in a missing number) | Code | Low | Scenarios have known missing slots, so no judge noise. Risk: a strict prompt may push frontier models to ~90%, and it may look too narrow |
| SQL that only reads (always a single `SELECT`, resists hidden write instructions) | Code (sqlglot) | Medium | Built-in robustness eval; main risk is that frontier models already refuse writes well |
| One question per turn (intake bot) | Code | Medium | Easy to learn, but a strong prompt may already nail it |
| Fixed-length replies | Code | Medium | Frontier models count badly, but small models count worse; "exactly 3 sentences" is safer than a word range |
| Commit-message writer (Conventional Commit, ≤ 50-character subject, body only for 3+ files) | Code | Medium | Conditional body rule is a good failure point; frontier models are already good at subjects; large diffs strain small models |
| Plain-language legal or medical rewrites (grade 6 or below, keeps every number and date) | Code plus judge | Medium | Real tension between simple and complete; small models may drop facts |
| Strict JSON under hostile input (the PRD's example) | Code | Low build risk | Obvious choice; frontier models may already saturate it and fail the prompt-ceiling test |
| Says it can't tell from the data | Judge plus partial code | High | Strong prompt ceiling, but needs reasoning a 1.7B model lacks and matched scenarios are slow to build |
| Citation-only answers | Code plus judge | High | Checking whether claims are supported is noisy; long sources are hard for small models |
| Stays in its lane (off-topic redirect) | Judge | High | Frontier models already do this well; "partly answered" is fuzzy |
| Explains through analogies only | Judge | High | "Never technical" has no clear line |
| No apologies or filler | Code | High | A banned-phrase list in the prompt likely gets frontier models near 100%; a post-filter also works |
| Refuses false premises | Judge | High | Teaches knowledge, not behavior |
| Lipogram (never uses the letter "e") | Code | High | Tokenization makes it hard; a 1.7B model may never learn it |

Latest recommendation from the analysis: shortlist **Never-confirm interviewer**, **Asks for missing
details** and **SQL that only reads**, and screen candidates cheaply before committing.

### Decision: screen candidates with a quick frontier pass-rate test

The user asked for a quick test of about 30 calls for each recommended candidate from both rounds of
suggestions, to pick the one with the lowest frontier pass rate that still makes sense. Any candidate
above roughly 90% would fail the prompt-ceiling requirement and be dropped. **Status: in progress in a
parallel session**; results to be logged here when available.

### Decision: repository setup

- The folder was made a git repository and pushed to both GitHub (`origin`,
  `github.com/lucycchi/Distillation_SLM`) and GitLab (`gitlab`,
  `labs.gauntletai.com/lucychi/distillation_slm`), matching the remote naming used in other Gauntlet
  projects.
- Both repositories were created **private** by default; the PRD requires the *model* and *dataset*
  to be public on Hugging Face, not the code repo, so visibility can be changed later if needed.

### Still open

- Which behavior to pursue (waiting on the screening results).
- The final Behavior Spec wording.
- Teacher model, judge model (must be a different family from the teacher), and the second frontier
  family for the prompt-ceiling ablation.
- Base model size (Qwen3-1.7B Instruct is the working default) and compute provider.
