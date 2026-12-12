#!/usr/bin/env bash
# Runs an open vision-language model on this machine's GPU with vLLM, and points the agent at it.
# Needs a GPU instance (e.g. g5.xlarge) started from an AWS "Deep Learning ... Nvidia Driver" Ubuntu AMI,
# and setup_server.sh run first.     bash ~/rtva/deploy/aws/setup_gpu_model.sh [model]
# Default model: Qwen/Qwen3-VL-4B-Instruct (fast). Try Qwen/Qwen3-VL-8B-Instruct for better answers.
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
MODEL="${1:-Qwen/Qwen3-VL-4B-Instruct}"
export PATH="$HOME/.local/bin:$PATH"
nvidia-smi >/dev/null || { echo "No NVIDIA GPU/driver found. Use a GPU instance with the Deep Learning AMI."; exit 1; }

[ -x "$HOME/vllm-env/bin/vllm" ] || { uv venv --python 3.12 "$HOME/vllm-env"; uv pip install --python "$HOME/vllm-env/bin/python" vllm; }

cat > "$HOME/run_vllm.sh" <<RUN
#!/usr/bin/env bash
exec "$HOME/vllm-env/bin/vllm" serve "$MODEL" --host 127.0.0.1 --port 8001 \\
  --max-model-len 8192 --gpu-memory-utilization 0.85 --max-num-seqs 4 \\
  --limit-mm-per-prompt '{"image": 4, "video": 0}'
RUN
chmod +x "$HOME/run_vllm.sh"

sudo tee /etc/systemd/system/vllm.service >/dev/null <<UNIT
[Unit]
Description=vLLM vision model server
After=network-online.target

[Service]
User=$USER
ExecStart=$HOME/run_vllm.sh
Restart=on-failure

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now vllm
sudo systemctl restart vllm

echo "Downloading and loading $MODEL (first time takes 5-15 minutes)..."
for i in $(seq 1 180); do
  curl -fsS http://127.0.0.1:8001/v1/models >/dev/null 2>&1 && break
  sleep 5
done
curl -fsS http://127.0.0.1:8001/v1/models >/dev/null || { echo "vLLM did not start. See: sudo journalctl -u vllm -n 100"; exit 1; }

cd "$APP_DIR"
grep -v '^LOCAL_LLM_URL=\|^LOCAL_LLM_MODEL=\|^LLM_PROVIDER=' .env > .env.tmp && mv .env.tmp .env
printf 'LLM_PROVIDER=local\nLOCAL_LLM_URL=http://127.0.0.1:8001/v1\nLOCAL_LLM_MODEL=%s\n' "$MODEL" >> .env
sudo systemctl restart rtva
.venv/bin/python scripts/check_providers.py --rounds 3    # also warms the model up
echo "Done: the agent now uses $MODEL on this GPU. To go back to Groq/Gemini, set LLM_PROVIDER=auto"
echo "and remove LOCAL_LLM_URL in .env, then: sudo systemctl restart rtva"
