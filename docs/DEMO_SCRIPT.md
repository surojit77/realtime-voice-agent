# Demo video script (about 4 minutes)

## Before recording

- **Where to run:** the GitHub Codespace in US East (see `docs/CODESPACES.md`), with the fastest setup: Qwen3-VL-2B on a Modal L4 GPU (see `docs/MODAL.md`).
  1. Codespace terminal: `modal deploy deploy/modal/vision_server.py`, then paste the `export LLM_PROVIDER=local LOCAL_LLM_URL=https://...modal.run/v1 LOCAL_LLM_API_KEY=... LOCAL_LLM_MODEL=Qwen/Qwen3-VL-2B-Instruct LLM_FIRST_TOKEN_TIMEOUT_S=8` line.
  2. Start the server:
     ```
     git pull
     TTS_PROVIDER=deepgram VISION_MAX_SIDE=320 VISION_MAX_IMAGES=2 python -m uvicorn app.main:app --port 8000
     ```
  3. Second terminal: `python -m bench.run_benchmark --runs 1 --gap 2`. This warms everything up and should show a median around 470 ms.
  4. Open the **Ports** tab, then open port 8000 in the browser. Keep **Transport: WebSocket**.
  5. After recording: `modal app stop rtva-vision`, because the GPU uses credit while it runs.
  - Without a GPU, start the server with `LLM_PROVIDER=groq` instead (755–818 ms, free-tier rate limits).
- **Browser timings:** the figures shown in the browser include one round trip between India and the US server, so expect them about 250 ms higher than the benchmark. Say this once in the video.
- **Headphones:** wear them, so the agent's voice doesn't reach the microphone and interrupt itself.
- **Objects:** have three within reach, each with something large and clear: a book or box with a **big** title, a brightly coloured cup or bottle, and a phone. Views are sent at 320 px, which is fine for large text. For small print, start the server with `VISION_MAX_SIDE=768`; answers will be slower.
- **Recorder:** on macOS press Cmd + Shift + 5 and choose **Record Entire Screen**, with the microphone on. Check that the agent's voice is captured too.

## Script

| Time | Show | Say or do |
| --- | --- | --- |
| 0:00–0:20 | Browser, README open in a second tab | "This is a real-time multimodal voice agent. It streams my webcam and microphone, and it answers out loud about what it sees." |
| 0:20–0:40 | Codespace terminal | Show the providers line: `deepgram`, `local:Qwen/Qwen3-VL-2B-Instruct`, `deepgram` (voice), `silero`. "The server runs in US East, next to the speech and voice services; the vision model is an open 2-billion-parameter model on an L4 GPU nearby." |
| 0:40–1:05 | Browser | Click **Start conversation**. Hold up the book. Ask: "What is the title of this book?" Point at the time-to-first-audio number and the stage table. |
| 1:05–1:35 | Swap objects while asking | Show the cup, then switch to the phone while saying "...and now what am I holding?". The answer should name the phone. "It asks the browser for a fresh frame the moment I stop talking, so it answers about the newest view." |
| 1:35–1:55 | Memory | Put the objects down. Ask: "What was the first thing I showed you?" "What it said about earlier views stays in the conversation, so it can answer about things no longer on camera." |
| 1:55–2:25 | Barge-in | Ask: "Describe everything you can see in detail." After about 2 seconds say "Stop." "The voice pauses on the first audio frame that sounds like speech, and the reply is cancelled after two frames, about 35 milliseconds later." Point at the barge-in figure. |
| 2:25–2:50 | Vision stats line | Point at frames received vs keyframes, and images sent vs naive. "Most frames are skipped; each question sends one small tiled image, so the model has fewer pixels to read." |
| 2:50–3:35 | README results table | "Measured next to the server: a median of 472 milliseconds to first audio, under the 500 millisecond target, with every graded answer correct. Not every answer is under 500: about two in three are, and the 95th percentile is 535. Without a GPU, using Groq, it is 755 to 818. Interruptions stop the voice within about a millisecond of the first speech frame." |
| 3:35–3:50 | Report, section 12 | "The report breaks down every stage. Moving next to the services, smaller pictures, a smaller model, a faster GPU and better turn-taking took the median from 991 to 472 milliseconds." |
| 3:50–4:00 | Repository page | "Everything is reproducible: the benchmark, the Codespaces setup, the Kaggle notebook and the tests are in the repository." |

**If a rate-limit notice plays:** keep recording. It shows the graceful handling. Wait the seconds it says, then continue.

**If an answer is wrong:** keep it in the video if you like, and say what happened. Honest handling of a miss looks better than a cut.
