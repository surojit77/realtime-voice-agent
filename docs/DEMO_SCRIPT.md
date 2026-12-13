# Demo video script (about 4 minutes)

## Before recording

- **Where to run:** the GitHub Codespace in US East (see `docs/CODESPACES.md`), using the fastest setup: the self-hosted Qwen3-VL-2B on Kaggle.
  1. Kaggle: open the notebook (`deploy/kaggle/rtva_vision_server.ipynb`). Set `MODEL = "Qwen/Qwen3-VL-2B-Instruct"`, GPU T4 x2, Internet On, then **Run all**. Copy the `export ...` line it prints.
  2. Codespace terminal 1: paste the `export ...` line, then:
     ```
     git pull
     TTS_PROVIDER=deepgram VISION_MAX_SIDE=320 VISION_MAX_IMAGES=2 python -m uvicorn app.main:app --port 8000
     ```
     Wait for `[llm] local warmed up with ...`.
  3. Codespace terminal 2: warm everything up with `python -m bench.run_benchmark --runs 1 --gap 2`. Expect about 520–860 ms: Kaggle sessions and Deepgram connections vary.
  4. Open the **Ports** tab, then open port 8000 in the browser. Keep **Transport: WebSocket**.
  - Without Kaggle, the default works too: start the server with `LLM_PROVIDER=groq` instead (slower, 755 ms, with free-tier rate limits).
- **Browser timings:** the figures shown in the browser include one round trip between India and the US server, so expect them about 250 ms higher than the benchmark. Say this once in the video.
- **Headphones:** wear them, so the agent's voice doesn't reach the microphone and interrupt itself.
- **Objects:** have three within reach, each with something large and clear: a book or box with a **big** title, a brightly coloured cup or bottle, and a phone. Views are sent at 320 px, which is fine for large text. For small print, start the server with `VISION_MAX_SIDE=768`; answers will be slower.
- **Recorder:** on macOS press Cmd + Shift + 5 and choose **Record Entire Screen**, with the microphone on. Check that the agent's voice is captured too.

## Script

| Time | Show | Say or do |
| --- | --- | --- |
| 0:00–0:20 | Browser, README open in a second tab | "This is a real-time multimodal voice agent. It streams my webcam and microphone, and it answers out loud about what it sees." |
| 0:20–0:40 | Codespace terminal | Show the providers line: `deepgram`, `local:Qwen/Qwen3-VL-2B-Instruct`, `deepgram` (voice), `silero`. "The server runs in US East, next to the speech and voice services; the vision model is an open 2-billion-parameter model on a free GPU." |
| 0:40–1:05 | Browser | Click **Start conversation**. Hold up the book. Ask: "What is the title of this book?" Point at the time-to-first-audio number and the stage table. |
| 1:05–1:35 | Swap objects while asking | Show the cup, then switch to the phone while saying "...and now what am I holding?". The answer should name the phone. "It asks the browser for a fresh frame the moment I stop talking, so it answers about the newest view." |
| 1:35–1:55 | Memory | Put the objects down. Ask: "What was the first thing I showed you?" "What it said about earlier views stays in the conversation, so it can answer about things no longer on camera." |
| 1:55–2:25 | Barge-in | Ask: "Describe everything you can see in detail." After about 2 seconds say "Stop." "The voice pauses on the first audio frame that sounds like speech, and the reply is cancelled after two frames, about 35 milliseconds later." Point at the barge-in figure. |
| 2:25–2:50 | Vision stats line | Point at frames received vs keyframes, and images sent vs naive. "Most frames are skipped; each question sends one small tiled image, so the model has fewer pixels to read." |
| 2:50–3:35 | README results table | "Measured next to the server: with this self-hosted model, a median of about 520 milliseconds in its best session, with many answers under 500, though other sessions were slower, up to about 860. Every answer was correct. With Groq, which needs no GPU, it is 755. Interruptions stop the voice within about 2 milliseconds of the first speech frame. The target was 500 milliseconds: the best session came within about 20 milliseconds, but not consistently." |
| 3:35–3:50 | Report, section 12 | "The report breaks down every stage: moving next to the services, smaller pictures, a different voice, a smaller model and warm-up each cut the time from 991 to about 520 milliseconds. A faster GPU than the free T4 is the clearest way under 500." |
| 3:50–4:00 | Repository page | "Everything is reproducible: the benchmark, the Codespaces setup, the Kaggle notebook and the tests are in the repository." |

**If a rate-limit notice plays:** keep recording. It shows the graceful handling. Wait the seconds it says, then continue.

**If an answer is wrong:** keep it in the video if you like, and say what happened. Honest handling of a miss looks better than a cut.
