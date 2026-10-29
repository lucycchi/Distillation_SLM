"""Modal app: GPU functions for the essay-scoring project. eval.py --on modal calls `generate` here.

One-time setup: `modal setup`, then `modal secret create huggingface HF_TOKEN=hf_...` (needed to push checkpoints;
reading public models works with any valid token).
"""

import modal

GPU = "L4"  # 24 GB, enough for a 1.7B model per the PRD; switch to "A100" or "H100" for speed

app = modal.App("essay-scoring")
hf_cache = modal.Volume.from_name("essay-scoring-hf-cache", create_if_missing=True)
vllm_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("vllm==0.11.0", "huggingface_hub[hf_transfer]")
    .env({"HF_HUB_ENABLE_HF_TRANSFER": "1"})
    .add_local_python_source("scoring")
)


@app.function(image=vllm_image, gpu=GPU, timeout=3600, volumes={"/root/.cache/huggingface": hf_cache},
              secrets=[modal.Secret.from_name("huggingface")])
def generate(model: str, revision: str, essays: list[str], max_tokens: int = 512):
    import scoring

    sha, replies = scoring.vllm_generate(model, revision, essays, max_tokens=max_tokens)
    hf_cache.commit()
    return {"resolved_revision": sha, "replies": replies, "gpu": GPU}
