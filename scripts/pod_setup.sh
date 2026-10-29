#!/usr/bin/env bash
# One-time setup on a fresh RunPod pod (RunPod PyTorch image): a venv on the volume with vLLM for evaluation and
# PEFT/bitsandbytes for QLoRA training. vLLM 0.11.0 needs transformers 4.57.x; version 5 breaks its tokenizer loading.
set -euo pipefail
pip install -q uv
uv venv -q /workspace/venv --python 3.11
source /workspace/venv/bin/activate
uv pip install -q vllm==0.11.0 transformers==4.57.1 peft==0.17.1 bitsandbytes==0.48.1 accelerate==1.10.1 \
  datasets==4.2.0 huggingface_hub hf_transfer
python -c "import vllm, torch, peft, bitsandbytes; print('vllm', vllm.__version__, 'torch', torch.__version__, 'cuda', torch.cuda.is_available())"
