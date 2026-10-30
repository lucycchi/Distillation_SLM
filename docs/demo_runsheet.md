# Demo video run-sheet (3-5 minutes)

The PRD asks for a 3-5 minute video "showing the tuned model doing the thing the base model fails to", and part of it
must run **a grader-supplied prompt live against base vs. tuned**. [demo.py](../demo.py) does both: it loads the base
Qwen3-1.7B and the published tuned model (`lucycccc/qwen3-1.7b-essay-scorer` at commit `a51fca5e`) and scores the same
essay with each, using the same prompt as the eval harness.

## Before recording

1. Start a GPU pod and connect (the pod's SSH command is on its RunPod page under **Connect**):
   `ssh root@<ip> -p <port> -i ~/.ssh/id_ed25519`
2. `cd /workspace/proj && source /workspace/venv/bin/activate && export HF_HOME=/workspace/hf`
3. Run `python demo.py --sample` once before recording, so the models are downloaded and loading takes about 1 minute,
   not 3.
4. Make the terminal font large, about 100 characters wide.

## Script

| Time | Show | Say |
|---|---|---|
| 0:00-0:30 | [BEHAVIOR_SPEC.md](../BEHAVIOR_SPEC.md) | The behavior: score a student essay 1-6 the way trained graders do. Who would pay: test vendors and ed tech, privately and cheaply. |
| 0:30-1:00 | The results table in [docs/prompt_ceiling_ablation.md](prompt_ceiling_ablation.md) | Frontier models plateau at 57% on the ablation essays (49% on 180 essays): they grade like a critical adult and avoid the extreme scores. |
| 1:00-2:30 | `python demo.py --sample` | One essay per score. On the test run the tuned model was exact on the true 2, 3, 4 and 5 and one off on the 1 and 6; the base model was exact only on the 4 and two off on the 1 and the 6. Point at the true 5 (base 4, tuned 5, "the length and sustained focus are strong for a student this age"): that is grader calibration. End on the summary table, and be honest that the true 6 got a 5. |
| 2:30-3:30 | `python demo.py --paste`, paste the grader-supplied essay, then a line `END` | The live, unscripted comparison the PRD requires. Read out both scores and one sentence of each assessment. |
| 3:30-4:30 | The base-vs-tuned table in [docs/brainlift_outline.md](brainlift_outline.md) | Base 21% → tuned 51% exact on 180 balanced essays, tied with Opus there; trails Opus on the real score mix (51% vs 64%). What the next data change is. |

## After recording

Stop the pod on RunPod (it bills about $0.80-0.90 an hour while running).
