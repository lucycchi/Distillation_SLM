#!/usr/bin/env bash
# Record the live segment of the demo video on the GPU pod: demo.py --paste on the grader-supplied essay.
# Run from the repo root after scripts/pod_setup.sh. Paste the essay at the prompt, type END on its own line, wait for
# both scores, then press Ctrl-D. Model loading is cut from the video automatically (build_video.py --live).
set -euo pipefail
source /workspace/venv/bin/activate
python -c "import asciinema" 2>/dev/null || pip install -q asciinema
asciinema rec --overwrite --idle-time-limit 2 --cols 100 --rows 45 -c "python demo.py --paste" live.cast
echo "Recorded live.cast. Copy it back, update the \"live\" narration lines in build_video.py, and run: uv run release/demo/build_video.py --live live.cast"
