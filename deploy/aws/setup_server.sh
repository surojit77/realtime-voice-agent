#!/usr/bin/env bash
# One-time setup of the voice agent on an Ubuntu EC2 instance (CPU or GPU), then starts it.
# Run from anywhere:   bash ~/rtva/deploy/aws/setup_server.sh
# The agent listens on 127.0.0.1:8000 only; reach it from your laptop through an SSH tunnel
# (docs/AWS.md), so nobody else on the internet can use your API keys.
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$APP_DIR"
[ -f .env ] || { echo "Missing $APP_DIR/.env - copy it from your laptop first (docs/AWS.md step 3)"; exit 1; }

sudo apt-get update -y
sudo apt-get install -y --no-install-recommends espeak-ng fonts-dejavu-core curl
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"

[ -x .venv/bin/python ] || uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.lock
if [ ! -f models/silero_vad.onnx ]; then
  uv pip install --python .venv/bin/python pip
  .venv/bin/python scripts/fetch_vad_model.py
fi

sudo tee /etc/systemd/system/rtva.service >/dev/null <<UNIT
[Unit]
Description=Real-time voice agent
After=network-online.target
Wants=network-online.target

[Service]
User=$USER
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=on-failure
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now rtva
sudo systemctl restart rtva
sleep 3
curl -fsS http://127.0.0.1:8000/health && echo && echo "Agent is running. Logs: sudo journalctl -u rtva -f"
