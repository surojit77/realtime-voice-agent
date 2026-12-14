"""Self-hosted vision model on Modal (serverless GPU, free monthly credits), next to the agent.

Runs vLLM's OpenAI-compatible server with Qwen3-VL-2B on an L4 GPU in US East, behind an API key.
The agent uses it like the Kaggle notebook, through LOCAL_LLM_URL. See docs/MODAL.md.

    modal deploy deploy/modal/vision_server.py     # prints https://<you>--rtva-vision-serve.modal.run
    modal app stop rtva-vision                      # stop it (and the GPU bill) when you are done

Settings (environment variables when you run `modal deploy`):
    RTVA_MODEL  default Qwen/Qwen3-VL-2B-Instruct
    RTVA_GPU    default L4  (A10G is faster but costs more)
    RTVA_WARM   default 1   containers kept running while deployed (0 = start on demand, slow first answer)
"""
import os
import subprocess

import modal

MODEL = os.environ.get("RTVA_MODEL", "Qwen/Qwen3-VL-2B-Instruct")
GPU = os.environ.get("RTVA_GPU", "L4")
WARM = int(os.environ.get("RTVA_WARM", "1"))
PORT = 8000

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("vllm", "huggingface_hub[hf_transfer]")
    .env({"HF_HUB_ENABLE_HF_TRANSFER": "1"})
)
hf_cache = modal.Volume.from_name("rtva-hf-cache", create_if_missing=True)
vllm_cache = modal.Volume.from_name("rtva-vllm-cache", create_if_missing=True)

app = modal.App("rtva-vision")


@app.function(
    image=image,
    gpu=GPU,
    region="us-east",  # same region as the Codespace and the speech/voice services
    secrets=[modal.Secret.from_name("rtva-vision-key")],  # holds VLLM_API_KEY
    volumes={"/root/.cache/huggingface": hf_cache, "/root/.cache/vllm": vllm_cache},
    min_containers=WARM,
    scaledown_window=10 * 60,
    timeout=24 * 60 * 60,
)
@modal.concurrent(max_inputs=8)
@modal.web_server(port=PORT, startup_timeout=20 * 60)
def serve():
    cmd = [
        "vllm", "serve", MODEL,
        "--host", "0.0.0.0", "--port", str(PORT),
        "--api-key", os.environ["VLLM_API_KEY"],
        "--max-model-len", "8192",
        "--gpu-memory-utilization", "0.90",
        "--max-num-seqs", "4",
        "--limit-mm-per-prompt", '{"image": 4, "video": 0}',
    ]
    subprocess.Popen(cmd)
