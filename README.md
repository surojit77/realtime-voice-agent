# Real-time multimodal voice agent

A streaming voice assistant that **sees through your webcam and talks back**. Microphone audio and camera frames stream to the server over a WebSocket or WebRTC. The server runs voice-activity detection, streaming speech recognition, a vision-language model (VLM) and streaming text-to-speech as one event-driven pipeline. It speaks the answer phrase by phrase and stops right away when you talk over it.

Built for the Topcoder challenge *Real-Time Multimodal Voice Agent (Sub-500 ms Video-to-Speech Streaming)*. The full technical report is in [`docs/REPORT.md`](docs/REPORT.md).

## Results (live services, 13 December 2026)

Measured end to end with the benchmark client in this repo, using free-tier accounts. The server and the
benchmark client ran in a GitHub Codespace in **US East**, 4–6 ms from all four services
([raw results](docs/results/)). The browser in India adds one India–US round trip to every figure.

| Requirement | Target | Measured (best configuration) | Met |
|---|---|---|---|
| Time to first audio byte (TTFAB) | < 500 ms | median **749 ms**, p95 991 ms, fastest 602 ms (n = 12) | No |
| Barge-in: voice paused | < 150 ms | **0.7–2.5 ms** after the first frame of the interrupting speech, about 35 ms after its first sound (n = 8) | Yes |
| Barge-in: generation and synthesis cancelled | < 150 ms | **31.5–34.4 ms** after the first frame, about 65 ms after the first sound (n = 8) | Yes |
| Visual-verbal accuracy | correct answers | **100%** in every run on 13 December (12/12 in the best configuration; 53/53 over five runs) on synthetic test scenes | Yes |
| Frame filtering | save compute, keep information | 84% of frames not kept as keyframes; 99% within the change threshold of a kept keyframe (thumbnail proxy) | Yes |
| Images sent to the model | fewer tokens | 1 tiled image per question, 90% fewer than sending every frame | Yes |
| VAD precision (offline test) | precise detection | frame precision 0.975, F1 0.94; 9 / 9 utterances | Yes |

**Best configuration:** Groq `qwen/qwen3.8-27b`, views downscaled to 320 px, at most 2 views per question
(now the defaults). Where the time goes (median per turn): speech-to-text finishing about 113 ms,
**vision model first token about 450 ms**, first phrase about 40 ms, voice first audio about 145 ms. Even an
instant model would leave about 300 ms, so under 500 ms needs a vision model that answers an image
question in under about 200 ms.

How each change moved the median:

| Setup | Median TTFAB | Accuracy |
|---|---|---|
| Laptop in Kolkata, Groq, 768 px / 3 views (11 Dec) | 991 ms | 13/13 |
| Codespace in US East, Groq, 768 px / 3 views | 872 ms | 13/13 |
| **Codespace in US East, Groq, 320 px / 2 views** | **749 ms** | **12/12** |
| Codespace + self-hosted Qwen3-VL-4B on a Kaggle T4 GPU, 768 px | 1,377 ms | 14/14 |
| same, 448 px | 1,049 ms | 7/7 |
| same, 320 px / 2 views | 867 ms | 7/7 |

- **Moving the server to the US** cut speech-to-text finishing from about 343 ms to about 113 ms. Network trips to the services fell from hundreds of milliseconds to 4–6 ms.
- **Smaller pictures** cut the vision model's work with no loss of accuracy on the test scenes. For small text on a real webcam, raise `VISION_MAX_SIDE`.
- **A self-hosted model** (no rate limits) on Kaggle's free T4 GPU matched Groq at 867 ms. The T4 needs several hundred milliseconds to read each new image; a test that reuses the same image measured a misleading 95–136 ms because vLLM caches processed images. A faster GPU (A10G, L4) is the most likely way under 500 ms. See [docs/REPORT.md](docs/REPORT.md) section 12.

Earlier history (11–12 December, from India): median 991 ms and 970 ms; Deepgram Flux turn detection
1,091 ms (VAD stays the default); Gemini 1.1 s to first token, used only as a fallback in the provider race;
two-stage barge-in and a fix to the benchmark's test clips. Details are in the report, sections 10–11.

---|---|---|---|
| Time to first audio byte (TTFAB) | < 500 ms | median **991 ms**, p95 1,190 ms (n = 14) | No |
| Barge-in, from the first sound of the interruption | < 150 ms | **258 ms** (n = 3; V3 rule, before the two-stage barge-in below) | No |
| Barge-in, from the frame where speech was detected | < 150 ms | 66 ms (n = 3); 63 to 73 ms in the browser | Yes |
| Server cancel of generation + synthesis | as fast as possible | 0.3 ms (n = 1) | Yes |
| Visual-verbal accuracy | correct answers | **13 / 13** on synthetic test scenes (small sample) | Yes |
| Frame filtering | save compute, keep information | **84%** of frames not kept as keyframes; **99%** of frames within the change threshold of a kept keyframe (thumbnail-similarity proxy, not a semantic measure) | Yes |
| Images sent to the model | fewer tokens | **1** tiled image per question, 90% fewer than sending every frame | Yes |
| VAD precision (offline test) | precise detection | frame precision **0.975**, F1 0.94; 9 / 9 utterances; 1 false start in 5 noise clips | Yes |

10 of 24 turns in this run hit Groq's free-tier limit and were excluded; the provider race added since then answers those turns with Gemini instead. The raw per-turn JSON files are written to `bench/results/<timestamp>/` on the machine that runs the benchmark.

The three cloud services take **984 of the 986 ms** mean latency; the pipeline's own work adds about 2 ms. With faster simulated services, the same pipeline reaches a **447 ms** median (mock run, [summary](docs/sample-mock-run/summary_stream.md)). The report explains the gap and how to close it.

**Measured follow-ups** (12 December, [summary](docs/results/live-2026-12-12/summary_turn_detection.md)):

- **Second day, same setup:** median TTFAB 970 ms, 7/7 correct. This confirms the first result.
- **Deepgram Flux turn detection** (`TURN_DETECTION=flux`): median 1,091 ms, 6/6 correct. It is about 120 ms *slower* from India, because Flux confirms the end of turn 370 to 950 ms after speech against 220 ms for the VAD path. VAD stays the default.
- **Gemini as a second model:** first token 1.1 s (`gemini-flash-lite-latest`) against 0.7 s for Groq, and up to 13.7 s when Gemini's free tier was busy. It is used only in the **provider race**, where the faster answer wins. In practice Gemini answers when Groq is rate-limited, so turns are no longer skipped.
- **No long silences:** if the model has not started within 4 s, the agent says so and listens again.
- **WebRTC transport** (choose it on the page): Opus audio with a jitter buffer and browser echo cancellation; verified in headless Chrome, with barge-in at 62 ms.

**V4: two-stage barge-in** (needs a live re-measure with `--scenarios barge_in`):

- The first audio frame that is *probably* speech (VAD ≥ 0.25) **pauses** the agent's voice at once. On test speech that fires 24 to 56 ms after speech starts, against 88 to 120 ms for the old rule.
- 2 frames of clear speech (64 ms) **confirm** the interruption: generation and synthesis are cancelled without waiting on any network call, and the queued voice is dropped.
- If speech is not confirmed within 300 ms (a cough, a knock), the voice **resumes** where it paused.
- In mock tests: voice paused within 1 ms of the interrupting speech's first frame, cancel confirmed at 33 ms, no pauses during uninterrupted replies.
- **Measurement fix:** the spoken test clips were trimmed with a fixed loudness threshold, which a click at the start of the Deepgram clip fooled. The "Okay, stop" clip began with **200 ms of near-silence** (−50 to −60 dBFS, no zero crossings) that the benchmark counted as speech. The first live V4 run gave 194 ms (pause) and 258 ms (cancel) measured from the file start, which is about 0–10 ms and 60 ms from where the voice really begins. Clips are now trimmed to the real voice onset and end (within 30 dB of the clip's peak for 30 ms); re-run the benchmark to replace both the barge-in and TTFAB figures.

---

## 1. Quick start

You need Python 3.12 and Chrome. Browsers only allow camera and microphone on `localhost` or HTTPS.

```bash
# 1. environment (uv installs Python 3.12 for you: curl -LsSf https://astral.sh/uv/install.sh | sh)
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.lock      # exact tested versions (requirements.txt has the ranges)
python scripts/fetch_vad_model.py        # Silero VAD model (already in models/ if you cloned the repo)

# 2. keys
cp .env.example .env                     # then paste your keys into .env

# 3. check every key and service
python scripts/check_providers.py        # expect [LLM OK] and [TTS OK]

# 4. run
python -m uvicorn app.main:app --port 8000
```

Open **http://localhost:8000**, click **Start conversation** and allow camera and microphone. **Use headphones**: without them, the agent can hear its own voice and interrupt itself.

**No keys?** Run `make run-mock`. The pipeline runs with mock speech recognition, model and voice. Transport, VAD, frame filtering, turn-taking, barge-in and metrics are all real.

**Docker:** `cp .env.example .env`, add keys, then `docker compose up --build` and open http://localhost:8000.

### API keys (free tiers are enough)

| Service | Used for | Sign-up |
|---|---|---|
| Groq | Vision-language model `qwen/qwen3.8-27b`, reasoning off | console.groq.com |
| Google Gemini (optional) | Backup vision model `gemini-flash-lite-latest` for the provider race | aistudio.google.com |
| Deepgram | Streaming speech recognition (Nova-3); also Aura voice if no Cartesia key | console.deepgram.com |
| Cartesia (recommended) | Low-latency streaming voice (Sonic) | play.cartesia.ai |

To find the fastest Gemini model from your network, run `python scripts/check_providers.py --list-gemini` (lists the models your key can use), then `python scripts/check_providers.py --gemini-models <a>,<b> --rounds 3`, and set `GEMINI_MODEL` to the fastest correct one.

Groq's free tier allows about 7,000 input tokens per minute, roughly 2 to 3 questions per minute here. When the limit is hit, the agent says so out loud and recovers once the quota refills. The model client works with any OpenAI-compatible endpoint that accepts images: set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`.

---

### Running in the cloud (optional, lower latency)

[docs/CODESPACES.md](docs/CODESPACES.md) runs the agent for free in a GitHub Codespace in US East,
next to the APIs (the repository includes a `.devcontainer`; keys go in Codespaces secrets).
[docs/AWS.md](docs/AWS.md) has two setups. The first runs the agent on a small US server next to the
speech, vision and voice APIs, which works on the AWS Free plan. The second also runs an open vision
model (Qwen3-VL through vLLM) on the same GPU machine, which removes the network hop and the
rate limits of free APIs. Set `LOCAL_LLM_URL` to any OpenAI-compatible server (vLLM, llama.cpp,
Ollama) to use a self-hosted model; `python scripts/check_providers.py --ping-only` measures how far
you are from each service.

## 2. Architecture

```
 Browser                                    Server (one Session per WebSocket, all asyncio)
 mic  -> AudioWorklet -> 16 kHz PCM, 32 ms -+
 cam  -> canvas -> JPEG at server-set fps --+-> transport -> event bus -+-> audio loop: Silero VAD + Deepgram ASR
                                            |                           +-> vision loop: change detection, keyframes, fps control
                                            |                           +-> turn manager: end of turn, speculation, barge-in
 speaker <- AudioWorklet (flushable) <------+<- output writer <- response run: pick views -> VLM stream -> phrase chunker -> TTS stream
```

- **Decoupled stages.** Ingestion, perception, the response and output rendering are separate asyncio tasks connected by an event bus. None of them waits on another.
- **One turn manager.** A single coroutine handles every control event in order, so turn state has no race conditions.
- **One cancellable task per reply.** Barge-in cancels it in about 0.3 ms.
- **One output writer.** A single task owns the socket. An `interrupt` jumps ahead of queued audio.

### What each phase does

| Phase | Key techniques | Code |
|---|---|---|
| 1. Streaming ingestion + VAD | Two transports: binary WebSocket protocol with client sequence numbers (latency measured on the client's own clock), or WebRTC (Opus mic and voice tracks, data channel for frames and control); Silero VAD v6 on onnxruntime (no PyTorch); hysteresis segmenter; 220 ms end of turn with resume and unfinished-sentence guards, or Deepgram Flux turn detection; origin check | `app/main.py`, `app/rtc.py`, `app/audio/vad.py` |
| 2. Visual buffering + tokens | Server sets the camera rate (1 to 5 fps); 1/8-scale JPEG decode into a YCbCr thumbnail (0.7 ms per frame); keyframes on change, robust to exposure drift; views from the user's speech start, tiled into one labelled image (flat token cost) | `app/vision/frame_buffer.py` |
| 3. Pipelined inference | Streaming ASR flushed at the first silent frame; **speculative response** during the end-of-turn wait (or on Flux's eager end of turn), audio held behind a gate; **provider race** across Groq and Gemini; first phrase cut at the first clause; persistent TTS WebSocket; `PIPELINE=sequential` baseline for comparison | `app/session.py`, `app/chunker.py`, `app/providers/` |
| 4. Barge-in + optimisation | Two stages: the first likely-speech frame pauses the voice (resumes on a false alarm); 2 frames of clear speech cancel generation and synthesis without network waits, drop queued audio and flush the client buffer; history keeps only what was heard; rate-limit cooldown with a spoken notice; first-token timeout | `app/session.py`, `app/output.py`, `web/` |

---

## 3. Benchmarks and profiling

Every turn's stage timings are appended to `logs/turns.jsonl` and shown live in the browser panel.

```bash
python -m uvicorn app.main:app --port 8000                                     # terminal 1
python -m bench.run_benchmark --runs 3 --gap 20                                # terminal 2: TTFAB, accuracy, barge-in
python -m bench.run_benchmark --runs 2 --gap 20 --compare-pipeline stream,sequential
python -m bench.run_benchmark --runs 2 --gap 20 --compare-vision adaptive,latest,uniform
python -m bench.run_benchmark --runs 2 --gap 20 --compare-llm groq,gemini,race   # needs both keys
python -m bench.run_benchmark --runs 2 --gap 20 --compare-turn vad,flux
python -m bench.run_benchmark --runs 3 --gap 20 --scenarios barge_in           # barge-in only
python -m bench.run_benchmark --runs 2 --gap 20 --compare-config speculate_on_interim=false,true
python -m bench.vad_eval                                                       # no server needed
```

The benchmark client behaves like the browser. It streams a real-time "microphone" (spoken questions, padded with room tone) and a synthetic "webcam" whose scenes have known answers. It writes `summary_*.md`, `results_*.json` and charts to `bench/results/<timestamp>/`.

| Scenario | Tests |
|---|---|
| `number_card`, `read_word` | Reading text on a static view |
| `shape_color` | Colour grounding |
| `scene_change` | The view changes while the user is asking; the answer must use the newest view |
| `two_views` | Two views in sequence; both must survive frame filtering |
| `memory_set` then `memory_recall` | Conversation memory across turns |
| `barge_in` | A long answer interrupted after 1.2 s |

**Metric definitions** (client clock unless noted):

- **TTFAB** = first reply audio byte received − send time of the last frame of the spoken question.
- **Barge-in (from detected speech)** = `interrupt` received − send time of the frame where the VAD detected onset.
- **Barge-in (from first sound)** = the same, measured from the first frame of the interrupting audio. It includes the time the VAD needs to recognise a soft onset such as "Okay". This is the stricter, user-facing number.
- **Barge-in pause** = arrival of the `pause` message (the voice stops) − first frame of the interrupting audio.
- **Stage timings** are server-side, in ms after the user's last voiced frame.

**VAD evaluation** (`bench/vad_eval.py`) builds a 45 s labelled signal: 9 spoken questions, half of them over background noise at about 10 dB SNR, plus 5 noise-only clips (white noise, rumble, fan hum, keyboard taps, music tones). It scores the VAD against the known intervals. Offline result with the espeak voice ([details](docs/results/vad-offline/vad_summary.md)):

| | Silero (used) | Energy baseline |
|---|---|---|
| Frame precision / recall / F1 | 0.975 / 0.903 / 0.938 | 0.752 / 0.927 / 0.830 |
| Utterances detected | 9 / 9 | 9 / 9 |
| False starts on noise | 1 (fan hum) | 4 |
| Onset delay p50 / p95 | 92 / 176 ms | 88 / 97 ms |

**Streaming vs sequential** (mock services, [summary](docs/sample-mock-run/summary_stream.md)): streaming p50 447 ms against sequential p50 649 ms with identical services. Overlapping VLM generation with speech synthesis saves about 200 ms per turn, even with these short replies.

---

## 4. Configuration

All settings are environment variables; see `.env.example`.

| Variable | Default | Effect |
|---|---|---|
| `LLM_PROVIDER` | auto | `race` (Groq + Gemini, first answer wins), `groq`, `gemini` or `mock`; auto picks race when both keys are set |
| `LLM_MODEL` / `LLM_REASONING_EFFORT` | `qwen/qwen3.8-27b` / `none` | Groq model and its thinking step (keep `none` for latency) |
| `GEMINI_MODEL` / `GEMINI_REASONING_EFFORT` | `gemini-flash-lite-latest` / `auto` | Gemini model; auto = thinking off for 2.5 models, lowest accepted level (minimal, then low) for Gemini 3+ |
| `LLM_FIRST_TOKEN_TIMEOUT_S` | 4 | If the model has not started answering by then, the agent apologises and listens again |
| `TURN_DETECTION` | vad | `vad` (Silero pause + streaming transcript, faster in our tests) or `flux` (Deepgram Flux eager/final end of turn) |
| `FLUX_EAGER_EOT_THRESHOLD` / `FLUX_EOT_THRESHOLD` | 0.4 / 0.7 | Flux confidence for the early draft and the confirmed end of turn |
| `EOU_SILENCE_MS` | 220 | Silence that ends a turn; lower is faster but cuts slow talkers |
| `SPECULATIVE` | true | Start the reply during the end-of-turn wait |
| `PIPELINE` | stream | `sequential` = baseline that synthesises only after the full reply |
| `VAD_START_FRAMES` | 3 | 32 ms frames of speech needed to start a turn |
| `BARGE_PAUSE_THRESHOLD` / `BARGE_CONFIRM_FRAMES` / `BARGE_PAUSE_MAX_MS` | 0.25 / 2 / 300 | Barge-in: VAD level that pauses the voice, frames that confirm, how long a pause waits before resuming |
| `VISION_STRATEGY` | adaptive | `adaptive`, `latest` or `uniform` frame selection |
| `VISION_MAX_IMAGES` / `VISION_TILE` | 2 / true | Views per question, tiled into one image |
| `VISION_MAX_SIDE` | 320 | Pixel size per view sent to the model (768 for small text) |
| `VISION_FRESH_WAIT_MS` | 120 | Wait for the frame requested when the user pauses |
| `LOCAL_LLM_URL` / `LOCAL_LLM_MODEL` / `LOCAL_LLM_API_KEY` | (empty) | Self-hosted OpenAI-compatible vision model (vLLM); used automatically when set |
| `VISION_CHANGE_THRESHOLD` | 0.015 | Keyframe sensitivity (raise for noisy webcams) |
| `VISION_DEBUG_DIR` | (empty) | Save the exact image the model saw on each turn |
| `ALLOWED_ORIGINS` | (empty) | Extra browser origins allowed to connect; localhost is always allowed |
| `RTC_ICE_SERVERS` | (empty) | STUN/TURN URLs for WebRTC beyond localhost |

---

## 5. Project layout

```
app/
  main.py                 FastAPI app, WebSocket transport, WebRTC signalling, origin check, static UI
  rtc.py                  WebRTC transport: mic track in, voice track out, data channel
  session.py              turn manager, speculative response, barge-in, rate-limit cooldown, metrics
  events.py               event types + asyncio pub/sub bus
  output.py               single-writer output channel (an interrupt jumps the queue)
  chunker.py              token stream -> speakable phrases
  audio/vad.py            Silero ONNX VAD, energy fallback, hysteresis segmenter
  vision/frame_buffer.py  change detection, keyframes, fps control, view selection, tiling
  providers/asr.py        Deepgram streaming, Deepgram Flux turn detection, Groq Whisper, mocks
  providers/llm.py        OpenAI-compatible streaming VLM (Groq, Gemini), provider race, mock
  providers/tts.py        Cartesia and Deepgram Aura over WebSocket, mock
web/                      browser client: WebSocket or WebRTC, AudioWorklets, level meter, latency history, metrics export
bench/                    benchmark client, scenarios, synthetic scenes, VAD evaluation, charts
scripts/                  model download, provider self-check
tests/                    22 tests, including end-to-end mock tests over WebSocket (question + barge-in) and WebRTC
docs/                     report, demo script, measured results
```

`make test` (or `python -m pytest -q`) runs the tests. The end-to-end test starts the server with mocks, asks a question and interrupts the reply. It asserts TTFAB < 1 s, barge-in < 150 ms and a server cancel < 50 ms. The WebRTC test connects a Python WebRTC peer and checks that the session starts and sends audio back.

---

## 6. Limitations

- **Latency target.** Not met on free tiers: best median 749 ms with the server in US East (991 ms from India). The vision model's first token is the largest stage. See the report for the breakdown and options.
- **WebRTC measurements.** In WebRTC mode the page shows the server's latency figures: audio over RTP carries no frame sequence numbers, so the client-clock TTFAB is measured in WebSocket mode only.
- **Free tiers.** Groq's free tier has per-minute and per-day token limits; a full benchmark can use up the daily quota. Gemini's free tier was slow and uneven.
- **End of turn.** A fixed 220 ms pause can cut off a speaker who pauses mid-sentence.
- **Visual memory.** Earlier images are not kept in conversation history, only what the agent said about them.
- **Deployment.** No user authentication of its own. Run it on localhost, or behind a private tunnel or Codespaces port forwarding (private to your GitHub account); do not expose it publicly.
- **Test scenes.** Accuracy is measured on synthetic scenes with large shapes and text, a small sample. Real webcam scenes may need larger pictures.

**Privacy:** in live mode, microphone audio goes to Deepgram, selected frames and text to Groq, and reply text to Cartesia. Nothing is stored except per-turn timing metrics and transcripts in `logs/turns.jsonl`.
