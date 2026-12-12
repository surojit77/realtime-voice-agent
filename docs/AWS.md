# Running the agent on AWS (lower latency)

When the agent runs on a laptop in India, every answer needs several long trips to services hosted
mostly in the US. These are speech-to-text (Deepgram), the vision model (Groq or Gemini) and the voice
(Cartesia). Moving the server next to those services turns those trips into short ones. Only the
link between your browser and the server stays long.

There are two levels:

| Level | What runs where | AWS plan needed | Cost |
|---|---|---|---|
| **A. CPU server in the US** | Agent on a small US server; same cloud APIs | Free plan is fine | Covered by credits |
| **B. GPU server with our own vision model** | Agent + an open vision model (vLLM) on one GPU machine; only speech-to-text and voice stay in the cloud | Paid plan + GPU quota | About $1 per hour while running (credits apply first) |

Level B also removes Groq's free-tier rate limits, because the vision model is ours.

First, measure the distance from your laptop:

```
python scripts/check_providers.py --ping-only
```

Run it again on the server later. The difference is the time saved on every trip.

---

## Level A: CPU server (do this first)

1. **Create the server.** In the AWS console, switch the region (top right) to **US East (N. Virginia) us-east-1**.
   - Go to EC2, then **Launch instance**.
   - Name: `rtva`. Image: **Ubuntu Server 24.04 LTS**. Instance type: **c7i-flex.large** (marked "Free tier eligible").
   - Key pair: **Create new key pair**, name `rtva-key`, format `.pem`. It downloads to your Mac.
   - Network settings: **Allow SSH traffic from: My IP**. Don't open any other port.
   - Storage: 20 GB gp3. Then **Launch instance**.
   - Copy the instance's **Public IPv4 address** (written as `IP` below).

2. **On your Mac, protect the key:**
   ```
   chmod 400 ~/Downloads/rtva-key.pem
   ```

3. **Copy the project, including your `.env`, to the server.** Your `.env` stays on your own server:
   ```
   rsync -az --exclude .venv --exclude logs --exclude bench/results --exclude __pycache__ \
     -e "ssh -i ~/Downloads/rtva-key.pem" \
     ~/Downloads/rtva-v4/realtime-voice-agent/ ubuntu@IP:~/rtva/
   ```

4. **Install and start the agent:**
   ```
   ssh -i ~/Downloads/rtva-key.pem ubuntu@IP
   bash ~/rtva/deploy/aws/setup_server.sh
   ```
   It ends by printing the `/health` result. Logs: `sudo journalctl -u rtva -f`.

5. **Benchmark on the server.** The simulated user sits next to the agent, so this measures the system itself:
   ```
   cd ~/rtva && source .venv/bin/activate
   python scripts/check_providers.py --ping
   python -m bench.run_benchmark --runs 2 --gap 30
   ```

6. **Use it from your browser.** Open a new Mac terminal and keep this tunnel open:
   ```
   ssh -i ~/Downloads/rtva-key.pem -N -L 8000:127.0.0.1:8000 ubuntu@IP
   ```
   Then open http://localhost:8000 and keep **Transport: WebSocket**. WebRTC audio doesn't pass
   through the tunnel. The browser thinks it's on localhost, so the camera and mic work.
   - Latency seen from India = the server's figures + one India–US round trip.
   - The benchmark run from your Mac through the tunnel shows this number. Report both.

7. **Stop the instance** (EC2, Instance state, **Stop**) when you're done for the day. Start it again
   later. The public IP may change, so use the new one.

## Level B: GPU server with our own vision model

1. **Upgrade to the Paid plan.** The Free plan only allows small instance types. Your credits are
   still used first.
   - Right away, create a budget alert: **Billing, Budgets, Create budget**, monthly, **$60**, email alert at 80%.

2. **Ask for GPU quota.** New accounts often start at 0.
   - Go to **Service Quotas, Amazon EC2**, then search **Running On-Demand G and VT instances**.
   - Request **8** (one g5.xlarge uses 4). Approval can take hours to a day, so do this early.

3. **Launch** in us-east-1:
   - Image: search AMIs for **Deep Learning Base OSS Nvidia Driver GPU AMI (Ubuntu 24.04)**. It already has the GPU driver.
   - Type: **g5.xlarge** (NVIDIA A10G, 24 GB).
   - Storage: **100 GB gp3**, because the model and vLLM are large.
   - Same key pair, and SSH from My IP only.

4. Copy the project (step A3 with the new IP), then on the server run:
   ```
   bash ~/rtva/deploy/aws/setup_server.sh
   bash ~/rtva/deploy/aws/setup_gpu_model.sh          # Qwen3-VL-4B (fast)
   # or, for better answers:  bash ~/rtva/deploy/aws/setup_gpu_model.sh Qwen/Qwen3-VL-8B-Instruct
   ```
   The second script installs vLLM, downloads the model and starts it on port 8001 (local only).
   It then sets `LLM_PROVIDER=local` in `.env`, restarts the agent and prints the model's first-token time.

5. **Benchmark.** No rate limits now, so no long gap is needed:
   ```
   cd ~/rtva && source .venv/bin/activate
   python -m bench.run_benchmark --runs 3 --gap 2
   python -m bench.run_benchmark --runs 2 --gap 30 --compare-llm local,groq   # needs Groq quota
   ```

6. **Stop the GPU instance whenever you aren't using it.** It costs about $1 per hour while running
   (check the price shown at launch). A stopped instance only pays for its disk (about $8 per month for 100 GB).
   When the challenge is over, **Terminate** it.

## Notes for the report

- Give the region, the instance type and the model with every number.
- Server-side numbers and from-India numbers are both real; label them clearly.
- Self-hosting is optional. The default setup (cloud APIs, any laptop) still works for reviewers
  without a GPU.
