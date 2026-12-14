# Self-hosted vision model on Modal (free credits, faster GPU than Kaggle)

[Modal](https://modal.com) runs a GPU container on demand and gives it a public HTTPS address.
The free Starter plan includes $30 of compute credit a month (a payment method is required for
that). An L4 GPU costs roughly $0.80 an hour, so the credit covers about 35 hours. There is no
waiting list. The container runs in **US East**, next to the Codespace and the speech and voice
services.

The agent uses it exactly like the Kaggle notebook: point `LOCAL_LLM_URL` at it.

## 1. One-time setup (in the Codespace terminal)

```
pip install modal
modal setup                      # opens a browser link: sign in to Modal and approve
python -c "import secrets; print(secrets.token_urlsafe(24))"     # makes a random key; copy it
modal secret create rtva-vision-key VLLM_API_KEY=PASTE_THE_KEY_HERE
```

In the Modal dashboard, go to **Settings → Usage and billing**. If a spending limit is offered,
set it to about $30, so nothing is charged beyond the free credit.

## 2. Start the model

```
modal deploy deploy/modal/vision_server.py
```

The first deploy builds the container image (about 5–10 minutes). It prints an address like
`https://YOURNAME--rtva-vision-serve.modal.run`. The model then downloads and loads, about 3–5 more
minutes; the first request waits for it.

## 3. Use it from the agent

```
export LLM_PROVIDER=local LOCAL_LLM_URL=https://YOURNAME--rtva-vision-serve.modal.run/v1 LOCAL_LLM_API_KEY=PASTE_THE_KEY_HERE LOCAL_LLM_MODEL=Qwen/Qwen3-VL-2B-Instruct LLM_FIRST_TOKEN_TIMEOUT_S=8
python scripts/check_providers.py --rounds 3          # wait until it shows [LLM OK] local:...
TTS_PROVIDER=deepgram VISION_MAX_SIDE=320 VISION_MAX_IMAGES=2 python -m uvicorn app.main:app --port 8000
```

## 4. Stop it when you are done: the GPU is billed while it runs

```
modal app stop rtva-vision
```

`RTVA_WARM=0 modal deploy ...` keeps no container running between uses. That avoids idle cost, but
the first answer after an idle period waits several minutes for the container to start.
`RTVA_GPU=A10G` gives a faster GPU at a higher hourly price.
