# Running the agent in GitHub Codespaces (free, US-hosted)

A codespace is a free cloud computer from GitHub, enough for about 60 hours a month on 2 cores.
If you set its region to **US East**, it sits next to the speech, vision and voice APIs, so the
long trips from India happen once per answer instead of on every API call. Your API keys are kept
as encrypted Codespaces secrets and never go into the repository.

## 1. Put the project on GitHub (once)

On your Mac, in the project folder:

```
cd ~/Downloads/rtva-v4/realtime-voice-agent
git init
git add .
git status --short | grep -i "env"      # must show ONLY .env.example, never .env
grep -rIlE "gsk_[A-Za-z0-9]{20}|sk_car_[A-Za-z0-9]{10}|AQ\.Ab8[A-Za-z0-9]{10}" --exclude-dir=.venv --exclude=.env . || echo "no keys found"
git commit -m "Real-time multimodal voice agent"
```

Next, open https://github.com/new and fill in:

- **Repository name:** `realtime-voice-agent`
- **Private**
- **Do not** add a README, .gitignore or licence

Click **Create repository**. Then run the following, with `YOUR-USERNAME` replaced by your GitHub username:

```
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/realtime-voice-agent.git
git push -u origin main
```

## 2. Choose the US region and add your keys (once)

Open https://github.com/settings/codespaces and do both of these:

- **Region:** choose **Set manually**, then **US East**.
- **Codespaces secrets:** click **New secret** and add `GROQ_API_KEY`, `DEEPGRAM_API_KEY`,
  and, if you use them, `GEMINI_API_KEY` and `CARTESIA_API_KEY`. Under *Repository access*, pick
  `realtime-voice-agent` for each one.

Before submitting, replace any key that has appeared in a screenshot or a chat with a new one.

## 3. Start a codespace

On the repository page, click **Code**, then the **Codespaces** tab, then **Create codespace on main**.
A VS Code editor opens in the browser. Setup runs automatically and takes about 3 minutes.

Then open its **Terminal** (the panel at the bottom, or **☰ → Terminal → New Terminal**) and run:

```
python scripts/check_providers.py --ping
python -m uvicorn app.main:app --port 8000
```

A pop-up offers to **Open in Browser**. You can also use the **Ports** tab: open the link for port 8000.
Keep **Transport: WebSocket**, allow the camera and microphone, and talk to the agent.
The address is private to your GitHub account.

## 4. Benchmark (simulated user next to the agent)

Open a second terminal with the **+** button in the terminal panel, then run:

```
python -m bench.run_benchmark --runs 2 --gap 30
```

These are the agent's own latency figures, measured in the US. In the browser from India, each
answer also includes one India–US round trip. Report both, clearly labelled.

## 5. Stop it when done

A codespace stops by itself after 30 minutes without activity. To stop it straight away, go to
https://github.com/codespaces and choose **⋯ → Stop codespace**. Delete old codespaces to save
your free storage.
