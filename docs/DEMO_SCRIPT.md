# Demo video script (about 4 minutes)

## Before recording

- **Where to run:** the GitHub Codespace in US East (see `docs/CODESPACES.md`). In the codespace terminal:
  ```
  git pull
  LLM_PROVIDER=groq python -m uvicorn app.main:app --port 8000
  ```
  Open the **Ports** tab, then open port 8000 in the browser. Keep **Transport: WebSocket**.
- **Groq quota:** record when Groq's daily quota is fresh. Don't run a benchmark first. Leave 3–4 seconds between questions (the free tier allows about 3 image questions a minute). Gemini answers automatically if Groq is rate-limited, but more slowly.
- **Headphones:** wear them, so the agent's voice doesn't reach the microphone and interrupt itself.
- **Objects:** have three within reach, each with something large and clear: a book or box with a **big** title, a brightly coloured cup or bottle, and a phone. Views are sent at 320 px, which is fine for large text. For small print, start the server with `VISION_MAX_SIDE=768`; answers will be slower.
- **Recorder:** on macOS press Cmd + Shift + 5 and choose **Record Entire Screen**, with the microphone on. Check that the agent's voice is captured too.
- **Browser timings:** the latency figures shown in the browser include one round trip between India and the US server. The benchmark numbers in the README are measured next to the server. Say this once in the video.

## Script

| Time | Show | Say or do |
| --- | --- | --- |
| 0:00–0:20 | Browser, README open in a second tab | "This is a real-time multimodal voice agent. It streams my webcam and microphone, and it answers out loud about what it sees." |
| 0:20–0:40 | Codespace terminal | Show the providers line: `deepgram`, `groq:qwen/qwen3.8-27b`, `deepgram` (voice), `silero`. "The server runs in US East, next to the speech, vision and voice services." |
| 0:40–1:05 | Browser | Click **Start conversation**. Hold up the book. Ask: "What is the title of this book?" Point at the time-to-first-audio number and the stage table. |
| 1:05–1:35 | Swap objects while asking | Show the cup, then switch to the phone while saying "...and now what am I holding?". The answer should name the phone. "It asks the browser for a fresh frame the moment I stop talking, so it answers about the newest view." |
| 1:35–1:55 | Memory | Put the objects down. Ask: "What was the first thing I showed you?" "What it said about earlier views stays in the conversation, so it can answer about things no longer on camera." |
| 1:55–2:25 | Barge-in | Ask: "Describe everything you can see in detail." After about 2 seconds say "Stop." "The voice pauses on the first audio frame that sounds like speech, and the reply is cancelled after two frames, about 35 milliseconds later." Point at the barge-in figure. |
| 2:25–2:50 | Vision stats line | Point at frames received vs keyframes, and images sent vs naive. "Most frames are skipped; each question sends one small tiled image, so the model has fewer pixels to read." |
| 2:50–3:35 | README results table | "Measured next to the server: median 749 milliseconds to first audio and every graded answer correct. Interruptions stop the voice within about 2 milliseconds of the first speech frame. The target was 500 milliseconds and I haven't reached it yet. The vision model's first word is about 450 of those milliseconds. I also tested a self-hosted model on a free Kaggle GPU: it matched Groq, without rate limits." |
| 3:35–3:50 | Report, section 12 | "The report breaks down every stage and lists what would get under 500: mainly a faster GPU for the self-hosted model." |
| 3:50–4:00 | Repository page | "Everything is reproducible: the benchmark, the Codespaces setup, the Kaggle notebook and the tests are in the repository." |

**If a rate-limit notice plays:** keep recording. It shows the graceful handling. Wait the seconds it says, then continue.

**If an answer is wrong:** keep it in the video if you like, and say what happened. Honest handling of a miss looks better than a cut.
