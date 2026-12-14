# Real-time multimodal voice agent

A streaming voice assistant that **sees through your webcam and talks back**. Microphone audio and camera frames stream to the server over a WebSocket or WebRTC. The server runs voice-activity detection, streaming speech recognition, a vision-language model (VLM) and streaming text-to-speech as one event-driven pipeline. It speaks the answer phrase by phrase and stops right away when you talk over it.

Built for the Topcoder challenge *Real-Time Multimodal Voice Agent (Sub-500 ms Video-to-Speech Streaming)*. The full technical report is in [`docs/REPORT.md`](docs/REPORT.md).

## Results (live services, 13 December 2026)

Measured end to end with the benchmark client in this repo, using free-tier accounts. The server and the
benchmark client ran in a GitHub Codespace in **US East**, 4–6 ms from all four services
([raw results](docs/results/)). The browser in India adds one India–US round trip to every figure.

| Requirement | Target | Measured (best configuration) | Met |
|---|---|---|---|
| Time to first audio byte (TTFAB) | < 500 ms | **median 418 ms**, mean 413 ms, p95 491 ms, p99 521 ms, fastest 213 ms; **78 of 80 answers under 500 ms** (self-hosted Qwen3-VL-2B on a Modal L4 GPU, free credit; 80 questions). Without a GPU (Groq default): 755–818 ms | Yes |
| Barge-in: voice paused | < 150 ms | **0.7–2.9 ms** after the first frame of the interrupting speech, about 35 ms after its first sound (n = 10 in the final run) | Yes |
| Barge-in: generation and synthesis cancelled | < 150 ms | **31.5–34.4 ms** after the first frame, about 65 ms after the first sound (n = 10 in the final run) | Yes |
| Visual-verbal accuracy | correct answers | **70/70** in the final 80-question run and **48/48** on 24 different questions in four voices (Modal L4); 14/14 and 13/14 in the two Groq default runs (one real miss); synthetic test scenes | Yes |
| Frame filtering | save compute, keep information | 84% of frames not kept as keyframes; 99% within the change threshold of a kept keyframe (thumbnail proxy) | Yes |
| Images sent to the model | fewer tokens | 1 tiled image per question, 90% fewer than sending every frame | Yes |
| VAD precision (offline test) | precise detection | frame precision 0.975, F1 0.94; 9 / 9 utterances | Yes |

**Fastest configuration** (measured above, 80 questions): the self-hosted Qwen3-VL-2B on a Modal L4 GPU in
US East (`docs/MODAL.md`, free monthly credit), 320 px views, Deepgram voice, with first-draft speculation
and the first-phrase time limit switched on automatically. Where the time goes (median per turn):
transcript final 70 ms, model first word 172 ms, phrase buffering 72 ms, voice first audio 99 ms. Starting
on the transcript's first draft overlaps part of this, so the stages add up to more than the total.

**No-GPU default:** Groq `qwen/qwen3.8-27b` with the same settings, 755–818 ms depending on the day; it needs
only free API keys.

How each change moved the median:

| Setup | Median TTFAB | Accuracy |
|---|---|---|
| Laptop in Kolkata, Groq, 768 px / 3 views (11 Dec) | 991 ms | 13/13 |
| Codespace in US East, Groq, 768 px / 3 views | 872 ms | 13/13 |
| Codespace in US East, Groq, 320 px / 2 views, Cartesia voice | 749 ms | 11/11 (`scene_change` rate-limited) |
| **same, Deepgram Aura voice (default)** | **755 ms** (p95 919 ms) | **14/14** |
| same, repeated on 14 December (new codespace) | 818 ms (p95 1,334 ms) | 13/14 |
| Codespace + self-hosted Qwen3-VL-4B on a Kaggle T4 GPU, 768 px | 1,377 ms | 14/14 |
| same, 448 px | 1,049 ms | 7/7 |
| same, 320 px / 2 views | 867 ms | 7/7 |
| Codespace + self-hosted **Qwen3-VL-2B** on Kaggle T4, 320 px / 2 views, Deepgram voice, first run | 665 ms | 14/14 |
| **same, model warmed up** (two runs, first phrase after 4 or 8 words) | **532–537 ms** (p95 562–639 ms, fastest 375 ms) | **28/28** |
| same, agent restarted with startup warm-up (model on Kaggle already warm) | 517 ms (p95 586 ms, 3 of 8 under 500 ms) | 7/7 |
| **Codespace + Qwen3-VL-2B on a Modal L4 GPU** (US East), first run | 480 ms (p95 537 ms) | 18/21 (`scene_change` answered too early, fixed) |
| same, after the end-of-turn fix | 472 ms (mean 452, p95 535 ms, 16 of 24 under 500 ms) | 21/21 |
| **same, after the first-phrase timer fix, 80 questions** | **418 ms** (mean 413, p95 491 ms, 78 of 80 under 500 ms) | **70/70** |

Side-by-side tuning comparisons, self-hosted Qwen3-VL-2B (one Kaggle session, 2 runs each, every answer correct). Deepgram's connection speed also varied between runs (see above), so differences under about 100 ms are not conclusive:

| Setting | A | B | Change |
|---|---|---|---|
| Start on the transcript's first draft | off: 847 ms | on: 705 ms | model starts ~50 ms earlier; the rest of the gap was Deepgram's speed (on for self-hosted models) |
| Pictures | 256 px: 764 ms | 320 px: 798 ms | −34 ms (kept 320 for small text on real webcams) |
| End-of-speech silence | 160 ms: 800 ms | 220 ms: 829 ms | −29 ms (kept 220 so slower speakers aren't cut off) |
| One view for simple questions | off: 708 ms | on: 777 ms | no gain |
| History kept | 2 turns: 822 ms | 8 turns: 837 ms | no real difference |

- **Moving the server to the US** cut speech-to-text finishing from about 343 ms to about 113 ms. Network trips to the services fell from hundreds of milliseconds to 4–6 ms.
- **Deepgram's voice** starts in 128 ms against Cartesia's 145 ms; the medians match (755 vs 749 ms) and Deepgram's slow tail is shorter (p95 919 vs 991 ms). It uses the same key as speech-to-text, and Cartesia's free credits ran out during benchmarking, so it is now the default.
- **A smaller self-hosted model** (Qwen3-VL-2B, free Kaggle T4) produced its first word in about 236 ms for fresh pictures, half of Groq's 458 ms. Its best session had a median of 517–537 ms with every answer correct; a later session on the same setup ran 150–250 ms slower throughout, so Kaggle machine and tunnel conditions vary a lot between sessions. Only comparisons run side by side in one session are reliable, and the table below uses those.
- **Starting the model on the transcript's first draft** (`SPECULATE_ON_INTERIM`) started the model about 50 ms earlier. The side-by-side medians differed by 142 ms (847 → 705 ms), but most of that came from Deepgram running faster during the second run (next point). It is on automatically for a self-hosted model, where a discarded attempt costs nothing. On Groq it hit the free per-minute limit on every second or third question, so it stays off there.
- **Deepgram's speed varies between connections.** Across all runs, speech-to-text finishing and the voice's first audio were either about 55 and 48 ms, or about 115 and 133 ms. The swing is about 140 ms per turn, and it is the largest source of difference between runs: bigger than the effect of most settings tested.
- **Phrase buffering on the self-hosted model takes about 170 ms**: the time from the model's first word until the first phrase is complete enough to speak. On Groq, which writes faster, it is about 70 ms. A time limit on the first phrase (speak the finished words after 60 ms) cut it from 195 to 126 ms and the median from 812 to 768 ms (speech-to-text was 50 ms slower during the 60 ms run, so the real gain is likely larger). It is now on automatically for a self-hosted model.
- **Picking the fastest of several Deepgram connections did not help:** connections opened at the same moment were equally fast or slow (129/130/130 ms, then 132/137/152 ms). Deepgram's speed changes over time, not per connection.
- **A faster GPU was the step that crossed 500 ms.** On a Modal L4 the 2B model's first word took 111 ms, against 220–399 ms on Kaggle's T4. The first run exposed a new problem: the agent now answered during the natural pause in "Now... what shape am I showing you?", because the recogniser wrote the first part as "Now." A lone opener like that now counts as an unfinished question, and all answers were correct.
- **The first-phrase time limit restarted itself** when the limit passed before two whole words had arrived, so phrase buffering stayed about 119 ms instead of about 60 ms. It now speaks as soon as the second word is complete. In the 80-question run phrase buffering fell from 119 to 72 ms. The median fell from 472 to 418 ms; part of that was Deepgram running faster that hour (transcript 113 → 70 ms, voice 130 → 99 ms), while the model's first word was slower (111 → 172 ms).
- **A wider test set** (`--suite varied`: 24 different questions in four other voices: counting, position, size, yes/no, reading, hard lighting, no-camera, memory and change over time). First run on the Modal L4 setup: 38 of 48. 8 misses were turn-taking (the agent answered the first half of a question split by a pause) and 2 were the small model confusing which of two views was the current one. After handling two of the split patterns: **48 of 48**, median 450 ms. Splits at a pause after a complete-sounding question ("Which circle is bigger? … The red one or the blue one?") can still happen.
- **Smaller pictures** cut the vision model's work with no loss of accuracy on the test scenes. For small text on a real webcam, raise `VISION_MAX_SIDE`.
- **A self-hosted model** (no rate limits) on Kaggle's free T4 GPU matched Groq at 867 ms. The T4 needs several hundred milliseconds to read each new image; a test that reuses the same image measured a misleading 95–136 ms because vLLM caches processed images. A faster GPU (A10G, L4) is the most likely way under 500 ms. See [docs/REPORT.md](docs/REPORT.md) section 12.

Earlier history (11–12 December, from India): median 991 ms and 970 ms; Deepgram Flux turn detection
1,091 ms (VAD stays the default); Gemini 1.1 s to first token, used only as a fallback in the provider race;
two-stage barge-in and a fix to the benchmark's test clips. Details are in the report, sections 10–11.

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
| Deepgram | Streaming speech recognition (Nova-3) and the default voice (Aura) | console.deepgram.com |
| Cartesia (optional) | Alternative streaming voice (Sonic); set `TTS_PROVIDER=cartesia` | play.cartesia.ai |

To find the fastest Gemini model from your network, run `python scripts/check_providers.py --list-gemini` (lists the models your key can use), then `python scripts/check_providers.py --gemini-models <a>,<b> --rounds 3`, and set `GEMINI_MODEL` to the fastest correct one.

Groq's free tier allows about 7,000 input tokens per minute, roughly 2 to 3 questions per minute here. When the limit is hit, the agent says so out loud and recovers once the quota refills. The model client works with any OpenAI-compatible endpoint that accepts images: set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`.

---

### Running in the cloud (optional, lower latency)

[docs/CODESPACES.md](docs/CODESPACES.md) runs the agent for free in a GitHub Codespace in US East,
next to the APIs (the repository includes a `.devcontainer`; keys go in Codespaces secrets).
[docs/MODAL.md](docs/MODAL.md) runs the self-hosted vision model on Modal (free monthly credits, an L4 GPU in US East, no waiting list): the alternative to the Kaggle notebook.
[docs/AWS.md](docs/AWS.md) has two setups. The first runs the agent on a small US server next to the
speech, vision and voice APIs, which works on the AWS Free plan. The second also runs an open vision
model (Qwen3-VL through vLLM) on the same GPU machine, which removes the network hop and the
rate limits of free APIs. Set `LOCAL_LLM_URL` to any OpenAI-compatible server (vLLM, llama.cpp,
Ollama) to use a self-hosted model; `python scripts/check_providers.py --ping-only` measures how far
you are from each service.

## 2. Architecture

```mermaid
flowchart TD
    CAM["Webcam<br/>JPEG frames, 1–5 fps set by the server"]
    MIC["Microphone<br/>16 kHz PCM, 32 ms frames"]
    VIS["Adaptive keyframes<br/>change detection · fresh frame when you pause<br/>up to 2 views tiled at 320 px"]
    ASR["Silero VAD + Deepgram Nova-3<br/>voice activity · streaming speech-to-text"]
    TURN["Turn manager<br/>end of turn · speculative start · barge-in"]
    VLM["Vision-language model<br/>Qwen3-VL-2B · vLLM on an NVIDIA L4 (Modal)<br/>or Groq qwen3.8-27b without a GPU"]
    CHUNK["Streaming phrase chunker<br/>first phrase within 60 ms"]
    TTS["Deepgram Aura TTS<br/>streaming voice"]
    OUT["Audio response<br/>flushable browser playback"]

    CAM --> VIS
    MIC --> ASR
    ASR --> TURN
    VIS --> VLM
    TURN --> VLM
    VLM --> CHUNK
    CHUNK --> TTS
    TTS --> OUT
    MIC -. "you talk over the agent" .-> TURN
    TURN -. "pause in ~1 ms · cancel in ~33 ms" .-> TTS

    classDef model fill:#e8f2f0,stroke:#7aa79c,color:#111
    class VLM model
```

Median time per stage in the final 80-question run (Modal L4): transcript final **70 ms**, model first word **172 ms**,
first phrase **72 ms** later, voice first audio **99 ms**. Total to first audio: **418 ms** median. The model starts on
the transcript's first draft, so the stages overlap.

<details>
<summary>Detailed data flow</summary>

```
 Browser                                    Server (one Session per WebSocket, all asyncio)
 mic  -> AudioWorklet -> 16 kHz PCM, 32 ms -+
 cam  -> canvas -> JPEG at server-set fps --+-> transport -> event bus -+-> audio loop: Silero VAD + Deepgram ASR
                                            |                           +-> vision loop: change detection, keyframes, fps control
                                            |                           +-> turn manager: end of turn, speculation, barge-in
 speaker <- AudioWorklet (flushable) <------+<- output writer <- response run: pick views -> VLM stream -> phrase chunker -> TTS stream
```

</details>

- **Decoupled stages.** Ingestion, perception, the response and output rendering are separate asyncio tasks connected by an event bus. None of them waits on another.
- **One turn manager.** A single coroutine handles every control event in order, so turn state has no race conditions.
- **One cancellable task per reply.** Barge-in cancels it in about 0.3 ms.
- **One output writer.** A single task owns the socket. An `interrupt` jumps ahead of queued audio.

### What each phase does

| Phase | Key techniques | Code |
|---|---|---|
| 1. Streaming ingestion + VAD | Two transports: binary WebSocket protocol with client sequence numbers (latency measured on the client's own clock), or WebRTC (Opus mic and voice tracks, data channel for frames and control); Silero VAD v6 on onnxruntime (no PyTorch); hysteresis segmenter; 220 ms end of turn with resume and unfinished-sentence guards (trailing words, lone openers like "Now.", short unpunctuated fragments wait 400 ms longer), or Deepgram Flux turn detection; origin check | `app/main.py`, `app/rtc.py`, `app/audio/vad.py` |
| 2. Visual buffering + tokens | Server sets the camera rate (1 to 5 fps); 1/8-scale JPEG decode into a YCbCr thumbnail (0.7 ms per frame); keyframes on change, robust to exposure drift; a fresh frame requested the moment the user pauses (`capture_now`); up to 2 views from the user's speech, at 320 px, tiled into one labelled image | `app/vision/frame_buffer.py` |
| 3. Pipelined inference | Streaming ASR flushed at the first silent frame; **speculative response** during the end-of-turn wait (with a self-hosted model, already on the transcript's first draft), audio held behind a gate; self-hosted **Qwen3-VL-2B on vLLM** (Modal L4 or Kaggle) or hosted Groq, with a **provider race** across Groq and Gemini; first phrase cut at the first clause or after at most 60 ms; one retry on a model server error; persistent TTS WebSocket; `PIPELINE=sequential` baseline for comparison | `app/session.py`, `app/chunker.py`, `app/providers/` |
| 4. Barge-in + optimisation | Two stages: the first likely-speech frame pauses the voice (resumes on a false alarm); 2 frames of clear speech cancel generation and synthesis without network waits, drop queued audio and flush the client buffer; history keeps only what was heard; rate-limit cooldown with a spoken notice; first-token timeout | `app/session.py`, `app/output.py`, `web/` |

---

## 3. Benchmarks and profiling

Every turn's stage timings are appended to `logs/turns.jsonl` and shown live in the browser panel.

```bash
python -m uvicorn app.main:app --port 8000                                     # terminal 1
python -m bench.run_benchmark --runs 3 --gap 20                                # terminal 2: TTFAB, accuracy, barge-in
python -m bench.run_benchmark --runs 1 --gap 2 --suite varied                   # 24 different questions, pictures and speakers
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
| `CHUNK_FIRST_MIN_WORDS` / `CHUNK_FIRST_MAX_WORDS` | 3 / 7 | First spoken phrase: clause boundary after MIN words, or cut after MAX words |
| `VISION_VIEWS_BY_QUESTION` | false | Send only the current view unless the question is about a change or several things ("which two", "what changed"). Measured: no gain with Groq at 320 px, so off |
| `CHUNK_FIRST_FLUSH_MS` | auto | Speak the first finished words if no phrase boundary arrives this long after the first token: 60 ms for a self-hosted model (measured −68 ms of phrase buffering), off for hosted models |
| `TTS_PROBE_CONNECTIONS` | 0 (off) | Deepgram voice: open this many connections at session start and keep the fastest. Measured: all connections were equally fast or slow, so it does not help and stays off |
| `SPECULATE_ON_INTERIM` | auto | Start the model on the transcript's first draft: on for a self-hosted model, off for hosted free tiers |
| `LLM_WARMUP_QUESTIONS` | 3 | Self-hosted model only: rounds of real-shaped warm-up questions at startup |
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

- **Latency target.** Met with a self-hosted model on a Modal L4 GPU: median 418 ms, p95 491 ms, 78 of 80 answers under 500 ms (the two above: 521 and 556 ms). It needs a GPU. Without a GPU (Groq): 755–818 ms with the server in US East (991 ms from India). The vision model's first token is the largest stage. See the report for the breakdown and options.
- **WebRTC measurements.** In WebRTC mode the page shows the server's latency figures: audio over RTP carries no frame sequence numbers, so the client-clock TTFAB is measured in WebSocket mode only.
- **Free tiers.** Groq's free tier has per-minute and per-day token limits; a full benchmark can use up the daily quota. Gemini's free tier was slow and uneven.
- **End of turn.** A fixed 220 ms pause can cut off a speaker who pauses mid-sentence.
- **Visual memory.** Earlier images are not kept in conversation history, only what the agent said about them.
- **Deployment.** No user authentication of its own. Run it on localhost, or behind a private tunnel or Codespaces port forwarding (private to your GitHub account); do not expose it publicly.
- **Test scenes.** Accuracy is measured on synthetic scenes with large shapes and text, a small sample. Real webcam scenes may need larger pictures.

**Privacy:** in live mode, microphone audio goes to Deepgram, selected frames and text to Groq, and reply text to Deepgram (or Cartesia, if selected). Nothing is stored except per-turn timing metrics and transcripts in `logs/turns.jsonl`.
