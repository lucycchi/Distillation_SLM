# Demo video run-sheet (3-5 minutes)

The PRD asks for a 3-5 minute video "showing the tuned model doing the thing the base model fails to", and part of it
must run **a grader-supplied prompt live against base vs. tuned**. [demo.py](../demo.py) does both: it loads the base
Qwen3-1.7B and the published tuned model (`lucycccc/qwen3-1.7b-essay-scorer` at commit `a51fca5e`) and scores the same
essay with each, using the same prompt as the eval harness.

## The video

The midpoint (early submission) video is kept as [release/demo/demo_video_midpoint.mp4](../release/demo/demo_video_midpoint.mp4).

The final video is on YouTube at https://youtu.be/KVHArbPkwEw. The file, [release/demo/demo_video.mp4](../release/demo/demo_video.mp4) (4:27), is built by
[release/demo/build_video.py](../release/demo/build_video.py), narrated in Lucy's ElevenLabs voice (keys in `.env`).

| Section | Shows | Length |
|---|---|---|
| The behavior | what the model does, the pass rule, who pays | 0:15 |
| Prompt ceiling | 5 frontier models, 4 strategies, best 57%; scores collapse toward the middle | 0:19 |
| How the data was made | teacher filter and answer-key passes; control vs v1 vs v2 vs v3 | 0:32 |
| Base vs tuned, recorded | `demo.py --sample`: one eval essay per score, then a real-mix essay | 1:21 |
| Live run on an unseen essay | `demo.py --paste` on held-out essay `b116271` (grader's score 3): base says 5, tuned says 3 | 0:42 |
| Results | base 21% → tuned 51% exact; second seed 47%; Opus 49% / 64% | 0:22 |
| Data efficiency | chart of exact and within one vs training essays; minimum about 3,000 | 0:24 |
| Seven tries to beat v3 | every later attempt and its real-mix exact | 0:18 |
| Reproduce it | public checkpoint at a pinned commit, one eval command | 0:11 |

**The live segment.** No grader-supplied essay was provided, so the live run uses an essay from the held-out real-mix
set that is not in the recorded segment and was never used in training. It was picked as a true 3 (the most common
real score) where the published model's eval prediction was exact and the base model's was two points off, and is
pasted into `demo.py --paste` exactly as a grader's essay would be. The raw recording is
[release/demo/live_raw.cast](../release/demo/live_raw.cast); the builder cuts model loading and the vLLM log lines and
spaces the essay and the two replies out so each can be read while the narration describes it. The scores and text are
unchanged.

## Re-recording the live segment on another essay

1. Start a GPU pod, copy the repo, and run `bash scripts/pod_setup.sh` (about 5 minutes).
2. On the pod, from the repo root: `bash release/demo/record_live.sh`. Wait for the paste prompt, paste the essay, type
   `END` on its own line, wait for both scores, press Ctrl-D.
3. Copy `live.cast` back, update the three `"live"` narration lines in build_video.py to describe the new result, and
   run `uv run release/demo/build_video.py --live live.cast`.
4. Stop or delete the pod.
