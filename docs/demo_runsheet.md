# Demo video run-sheet (3-5 minutes)

The PRD asks for a 3-5 minute video "showing the tuned model doing the thing the base model fails to", and part of it
must run **a grader-supplied prompt live against base vs. tuned**. [demo.py](../demo.py) does both: it loads the base
Qwen3-1.7B and the published tuned model (`lucycccc/qwen3-1.7b-essay-scorer` at commit `a51fca5e`) and scores the same
essay with each, using the same prompt as the eval harness.

## The video

[release/demo/demo_video.mp4](../release/demo/demo_video.mp4) is built by
[release/demo/build_video.py](../release/demo/build_video.py), narrated in Lucy's ElevenLabs voice (keys in `.env`).
Without the live segment it runs 3:45; with it, about 4:40-4:55.

| Section | Shows | Length |
|---|---|---|
| The behavior | what the model does, the pass rule, who pays | 0:15 |
| Prompt ceiling | 5 frontier models, 4 strategies, best 57%; scores collapse toward the middle | 0:19 |
| How the data was made | teacher filter and answer-key passes; control vs v1 vs v2 vs v3 | 0:32 |
| Base vs tuned, recorded | `demo.py --sample`: one eval essay per score, then a real-mix essay | 1:21 |
| **Live: grader-supplied essay** | `demo.py --paste`, base first, then tuned | about 1:00 |
| Results | base 21% → tuned 51% exact; second seed 47%; Opus 49% / 64% | 0:22 |
| Data efficiency | chart of exact and within one vs training essays; minimum about 3,000 | 0:24 |
| Seven tries to beat v3 | every later attempt and its real-mix exact | 0:18 |
| Reproduce it | public checkpoint at a pinned commit, one eval command | 0:11 |

## Recording the live segment

The PRD requires one grader-supplied essay run live against base and tuned. When the grader gives you the essay:

1. Start a GPU pod, copy the repo, and run `bash scripts/pod_setup.sh` (about 5 minutes).
2. On the pod, from the repo root: `bash release/demo/record_live.sh`. Wait for the paste prompt (models take about
   a minute to load the first time), paste the essay, type `END` on its own line, wait for both scores, press Ctrl-D.
3. Copy `live.cast` back to this machine and run `uv run release/demo/build_video.py --live live.cast`. The loading
   time is cut automatically, idle pauses are capped, and a narrated title card introduces the segment.
4. Stop or delete the pod.

If the grader wants to watch it happen instead, run `python demo.py --paste` on the pod during the call; the steps are
the same without the recording.
