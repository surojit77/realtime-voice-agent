# Real-time multimodal voice agent: technical report

Topcoder challenge: Real-Time Multimodal Voice Agent (Sub-500 ms Video-to-Speech Streaming). Report date: 15 December 2026 (first version 11 December). Sections 4–9 describe the first benchmark and are kept as the historical baseline; sections 10–12 add later experiments; section 13 covers the live browser demonstration and section 14 concludes. Final results are in section 1 and section 12.

## 1. Summary

The agent streams webcam video and microphone audio over WebSockets (or WebRTC) and answers questions about what the camera sees in spoken replies. When the user talks over it, the server sends a pause signal within about 3 ms of the first frame of their speech and confirms cancellation of generation and synthesis within about 34 ms (benchmark client next to the server; this measures the arrival of the control messages and the local cancellation, not the instant a remote GPU stops computing or a speaker goes silent).

The final benchmarks ran on 14 December, with the server and benchmark client in a GitHub Codespace in US East, 4–30 ms from all services. In the fastest tested configuration, a self-hosted Qwen3-VL-2B on a Modal L4 GPU in US East (free monthly credit), the **median time to first audio byte (TTFAB) was 418 ms** over 80 benchmark turns (mean 413 ms, p95 491 ms, p99 528 ms, fastest 213 ms, slowest 556 ms), with **78 of 80 answers under 500 ms** and all 70 graded answers correct. On a second suite of 24 different questions in four voices, the same setup had a median of 450 ms (p95 543 ms, 36 of 48 under 500 ms) with 48 of 48 correct. The no-GPU default (Groq, 320 px views, Deepgram voice) measured 755 ms and 818 ms on two days, with 14/14 and 13/14 correct. Section 12 shows how hosting, picture size, the voice service, the model, the GPU and turn-taking each changed the result.

| Requirement | Target | Measured | Met |
| --- | --- | --- | --- |
| TTFAB | < 500 ms | Main suite: median 418 ms, mean 413 ms, p95 491 ms, p99 528 ms, 78 of 80 answers under 500 ms. Varied suite: median 450 ms, p95 543 ms, 36 of 48 under 500 ms (both Modal L4, Qwen3-VL-2B, US East). No-GPU default (Groq): 755–818 ms. From India on 11 December: 991 ms | Median yes, in the tested GPU configuration; not every answer |
| Barge-in: pause signal received | < 150 ms | 0.7–2.9 ms after the first frame of the interrupting speech (n = 10, final run); about 35 ms after its first sound, counting the 32 ms frame | Yes |
| Barge-in: cancel confirmed (`interrupt` received) | < 150 ms | 31.5–34.4 ms after the first frame (n = 10, final run); about 65 ms after the first sound | Yes |
| Server cancel of generation + synthesis | as fast as possible | 0.3 ms | Yes |
| Visual-verbal accuracy | correct answers | On synthetic test scenes: 70/70 in the final 80-turn run and 48/48 on a second set of 24 different questions in four voices (Modal L4; 38/48 before a turn-taking fix); 14/14 and 13/14 in the two Groq default runs | Yes, on these suites |
| Keyframe reduction (compute-saving proxy) | fewer frames processed | 84.4% of frames not kept as keyframes in the first benchmark; 99% within the change threshold of a kept keyframe (thumbnail-similarity proxy) | Yes |
| Images sent to the model | fewer tokens | 1 tiled image per turn, 90% fewer than sending every frame | Yes |
| VAD precision (offline test) | precise detection | frame precision 0.975, F1 0.938; 9 / 9 utterances detected | Yes |

Stack: Silero VAD (local ONNX), Deepgram Nova-3 streaming speech-to-text, a vision-language model (default without a GPU: Groq `qwen/qwen3.8-27b`, reasoning off, Gemini as a fallback in a provider race; fastest tested: self-hosted Qwen3-VL-2B on vLLM), Deepgram Aura streaming TTS (Cartesia Sonic optional; it was the voice in sections 4–11). Python asyncio + FastAPI server; browser client with AudioWorklets.

Sections 4–9 describe the first live benchmark (11 December, laptop in Kolkata) and use the configuration of that day (Cartesia voice, up to 3 views at 768 px). Sections 10–12 cover what changed since.

## 2. System architecture

Each stage runs as its own asyncio task and communicates through an event bus, so ingestion, inference and rendering never wait on each other.

```
 Browser                                    Server (one Session per WebSocket)
 mic  -> 16 kHz PCM, 32 ms frames -------+
 cam  -> JPEG at server-set fps ---------+-> transport -> event bus -+-> audio loop: Silero VAD + Deepgram ASR
                                         |                           +-> vision loop: change detection, keyframes, fps
                                         |                           +-> turn manager: end of turn, speculation, barge-in
 speaker <- flushable playback <---------+<- output writer <- response run: pick views -> Qwen VLM -> chunker -> Deepgram Aura TTS
```

The turn manager is a single coroutine that handles every control event in order, which serialises changes to turn state and avoids races between events. Each reply runs as one cancellable task, which is what makes a 0.3 ms server-side cancel possible. One output-writer task owns the socket, so an interrupt can jump ahead of queued audio.

## 3. Implementation by phase

### Phase 1: streaming ingestion and voice activity detection

- **Transport.** One WebSocket per session with compact binary framing: 32 ms PCM frames (16 kHz mono) and JPEG frames, each with a client sequence number. The server reports latencies against those numbers, so the client can measure end-to-end delay on its own clock with no clock sync. Browser connections are accepted only from localhost or listed origins.
- **VAD.** Silero VAD v6 runs directly on onnxruntime (no PyTorch), at about 0.1 to 0.3 ms per 32 ms window. A hysteresis segmenter confirms speech after 3 voiced frames (rejecting clicks) and marks a pause on the first frame below 0.35.
- **End of turn.** 220 ms of silence ends the user's turn, with two guards. If voice is returning but not yet confirmed, the check repeats 64 ms later. If the transcript ends mid-thought ("...and the"), the wait is extended by 400 ms.

### Phase 2: dynamic visual buffering and token optimisation

- **Source-side downsampling.** The server tells the browser what frame rate to send: 1 fps for a static scene, up to 5 fps with motion or while the user is talking.
- **Change detection.** Each JPEG is decoded at 1/8 scale into a 64 x 48 YCbCr thumbnail (0.7 ms per frame measured). Luma is mean-normalised to ignore auto-exposure drift. Chroma is kept, so a red-to-blue swap of equal brightness still registers. A frame becomes a keyframe only if it differs from the last one beyond a threshold; motion-blurred candidates wait up to 300 ms for a sharper frame.
- **Turn-time selection.** For each question the agent takes the view on screen when the user started speaking plus every change since. Farthest-point selection caps this at 2 views by default (`VISION_MAX_IMAGES`; 3 in the first benchmark), always including the newest. Views are scaled to 320 px on the long side (768 px in the first benchmark).
- **Tiling.** The views are placed side by side in a single image, labelled "earlier" and "NOW", and the question tells the model which view is current. Groq bills a flat 2,048 tokens per image, so several tiled views cost the same as one.

### Phase 3: pipelined streaming inference (VLM + TTS)

- **Streaming ASR.** Audio streams to Deepgram continuously; a `Finalize` message at the first silent frame flushes the last words.
- **Speculative response.** The VLM and TTS run starts during the end-of-turn wait: on the final transcript for hosted models, and already on the interim transcript for a self-hosted model (`SPECULATE_ON_INTERIM=auto`). Its audio is held behind a gate and released only when the pause is confirmed and the final transcript matches; otherwise it is discarded.
- **Phrase chunking.** VLM tokens stream into a chunker that cuts the first phrase at the first clause boundary (3 or more words) and later phrases at sentence ends. For a self-hosted model, a 60 ms first-phrase timer (`CHUNK_FIRST_FLUSH_MS=auto`) sends the finished words to the voice once at least two whole words have arrived, if no boundary has come by then. Each phrase goes to TTS as soon as it is complete.
- **Warm connections.** One pooled keep-alive HTTP client for the VLM, and a persistent TTS WebSocket (Deepgram Aura by default; Cartesia contexts when Cartesia is selected). The TTS socket is re-opened while the user is still speaking if it dropped.
- **Baseline.** `PIPELINE=sequential` waits for the whole reply before synthesis, so the benefit of streaming can be measured with identical services.

### Phase 4: interruption handling (barge-in) and final optimisation

- **Cancel order.** On a confirmed speech onset while the agent is speaking: queued socket audio is dropped, an `interrupt` message is sent (the browser flushes its playback buffer on the next 5 ms render quantum), the TTS context is cancelled, and the VLM stream is closed.
- **History.** Only the part of the reply the user probably heard is kept, marked as interrupted, so the next answer has the right context.
- **Graceful degradation.** A provider rate-limit error is answered with a short spoken notice. The session cools down for the time the provider asks, and sends no speculative requests until then.

## 4. Benchmark method

A scripted client (`bench/run_benchmark.py`) plays the role of the browser over the same WebSocket protocol, so every number is measured end to end. It streams a real-time microphone (spoken questions made with Deepgram Aura in a different voice, padded with room tone, sent as 32 ms frames) and a synthetic webcam whose scenes have known answers.

| Scenario | What it tests | Correct answer must contain |
| --- | --- | --- |
| number_card | Reading a number on a held card | 7 |
| shape_color | Colour grounding | red |
| read_word | Reading a word | banana |
| scene_change | The view changes while the user is asking | triangle (the newest view) |
| two_views | Two views shown in sequence | red and blue |
| memory_set, memory_recall | Remembering across turns | 42 |
| barge_in | Interrupting a long answer after 1.2 s | (timing only) |

Definitions, all on the client clock unless noted:

- **TTFAB** = arrival of the first reply audio byte minus the send time of the last frame of the spoken question. It does not depend on the VAD, so it is the headline figure.
- **Barge-in (from detected speech)** = arrival of the `interrupt` message minus the send time of the frame where the VAD detected speech onset.
- **Barge-in (from first sound)** = the same, measured from the first frame of the interrupting audio file.
- **Stage timings** are server-side, in ms after the user's last voiced frame.

Run: 3 rounds of 8 scenarios, 20 s gap between questions. Groq's free tier allows 7,000 input tokens per minute; 10 of 24 turns hit that limit and were excluded rather than counted as slow. Client and server ran on the same laptop, so client-server network time is under 1 ms; all three AI services are reached over the internet from Kolkata. Raw results: [`docs/results/live-2026-12-11/summary_main.md`](results/live-2026-12-11/summary_main.md).

## 5. Results of the first benchmark (11 December, historical)

These are the initial results that the later sections improve on. The final results are in section 1 and section 12.

### Response time

All 14 measured turns took 809 to 1,284 ms to the first audio byte, with a median of 991 ms (mean 988, p90 1,136, p95 1,190). The spread is narrow, so the delay is a steady cost of the services used, not occasional stalls. Measured from the VAD's end-of-speech frame instead of the true end of the audio, the median is the same.

| Scenario | Run 1 (ms) | Run 2 (ms) |
| --- | --- | --- |
| number_card | 1,054 | 1,050 |
| shape_color | 903 | 965 |
| read_word | 1,284 | 1,127 |
| scene_change | 819 | 831 |
| two_views | 809 | 850 |
| memory_set | 1,140 | 1,090 |
| memory_recall | 1,017 | rate-limited |
| barge_in (reply before interruption) | 893 | rate-limited |

### Where the time goes

Mean time after the user stops speaking (14 turns):

| Stage | Service | Mean (ms) | Running total (ms) |
| --- | --- | --- | --- |
| Final transcript | Deepgram | 343 | 343 |
| Frame selection | this pipeline | 2 | 345 |
| VLM first token | Groq | 472 | 817 |
| First phrase complete | Groq (streaming) | 44 | 861 |
| TTS first audio | Cartesia | 125 | 986 |

The 220 ms end-of-turn wait does not appear in this budget: the response starts speculatively while the agent is still confirming that the user stopped, so the wait is hidden behind the transcript wait.

### Streaming vs sequential

With identical (mock) services, streaming reached a median TTFAB of 447 ms against 649 ms for the sequential baseline (3 turns each; [`docs/sample-mock-run`](sample-mock-run/)). Overlapping VLM generation with speech synthesis saves about 200 ms per turn, even for one-sentence replies; the saving grows with reply length.

### Barge-in

| Measurement | Median | n |
| --- | --- | --- |
| Detected speech onset to `interrupt` received (benchmark) | 66 ms | 3 |
| Detected speech onset to playback flushed (live browser) | 63 to 73 ms | 2 sessions |
| Server: detection to generation and synthesis cancelled | 0.3 ms | 1 |
| First sound of the interrupting audio to `interrupt` received | 258 ms | 3 |

From detected speech, the agent stops well within the 150 ms target. The 258 ms figure includes about 190 ms before the VAD recognises the soft start of "Okay, stop" as speech. Detecting speech sooner would trade against false interruptions from breathing and room noise.

### Voice activity detection accuracy

`bench/vad_eval.py` scores the VAD against a 45 s labelled signal: 9 spoken questions (half over background noise at about 10 dB SNR) and 5 noise-only clips (white noise, rumble, fan hum, keyboard taps, music tones). Offline run with the espeak voice ([details](results/vad-offline/vad_summary.md)):

| Metric | Silero (used) | Energy baseline |
| --- | --- | --- |
| Frame precision | 0.975 | 0.752 |
| Frame recall | 0.903 | 0.927 |
| Frame F1 | 0.938 | 0.830 |
| Utterances detected | 9 / 9 | 9 / 9 |
| False speech starts on noise clips | 1 (fan hum) | 4 |
| Onset delay p50 / p95 | 92 / 176 ms | 88 / 97 ms |
| End-of-speech delay p50 / p95 | 58 / 84 ms | 42 / 57 ms |

Silero cuts false triggers by three quarters compared with an energy threshold, which is what keeps barge-in from firing on room noise.

### Vision efficiency

| Measure | Value |
| --- | --- |
| Frames received | 1,434 |
| Keyframes kept | 224 (15.6%) |
| Frames not kept as keyframes (compute-saving proxy; no FLOPs measured) | 84.4% |
| Frames within the change threshold of a kept keyframe (retention proxy on 64 x 48 thumbnails; semantic retention is tested by the scene_change and two_views questions) | 99.2% |
| Images sent to the model | 27, against 270 if every frame in each question's window were sent (90% fewer) |
| Analysis time per frame | 0.71 ms |

### Accuracy

All 13 graded answers were correct, including the two scenarios where the view changes during the question. Examples: "You're showing me a yellow triangle right now" (`scene_change`) and "The shapes were red and blue" (`two_views`).

## 6. Initial bottleneck analysis (first benchmark)

The three cloud services account for 984 of the 986 ms mean. The offline mock run supports this: with a simulated 180 ms model and 80 ms voice on the same machine, the identical pipeline reached a 447 ms median TTFAB. Reaching the target with real services depends on the services, not the pipeline design. Options, from least to most change:

1. **Run the server near the providers.** Hosting the server in a US region removes the international round trips from every service call; the browser connection then carries the only long-distance hop.
2. **Faster transcript finalisation.** The transcript is the first wait (343 ms). A speech-to-text service with built-in end-of-turn detection, or an on-device model, would shorten it.
3. **A faster vision model.** The VLM's first token is the largest segment (472 ms). A smaller vision model, a paid tier with priority, or a self-hosted model with a cached system prompt would cut it.
4. **A speech-to-speech model.** A single realtime multimodal model (audio and video in, audio out) removes the separate transcript and voice steps, at the cost of less control over each stage.

## 7. Issues found and fixed during testing

Testing against live services found five problems that the offline mock tests could not; each is fixed in the submitted code.

| Issue | Symptom | Fix | Result |
| --- | --- | --- | --- |
| Wrong frames chosen for changing scenes | Earlier benchmark: `scene_change` failed 2 of 2, `two_views` 1 of 1 | Select the view at speech start plus every change since; label tiled views "earlier" / "NOW"; tell the model which view is current | Both scenarios correct in every measured run |
| VLM errors hung the turn | A failed VLM call left the turn waiting forever with no message | TTS stream ends when its text source fails; error reaches the user | Turns always end; errors are visible |
| Free-tier rate limits | Raw HTTP 429 text shown in the chat | Spoken notice, cooldown for the provider's retry time, no speculative calls while cooling down | Clean recovery; benchmark excludes these turns |
| Image token cost | Each question cost about 4,200 input tokens | Tile up to 3 views into one image (flat 2,048 tokens) | About half the tokens per question |
| Retired model | `meta-llama/llama-4-scout-17b-16e-instruct` returned 404 (shut down by Groq in July 2026) | Switched to `qwen/qwen3.8-27b` with `reasoning_effort: none` | Working, no reasoning delay |

One optimisation was tried and turned off: starting the response on the interim transcript (`SPECULATE_ON_INTERIM`). On the free tier, mismatches between interim and final transcripts re-sent the images and used up quota, and the median TTFAB did not improve.

## 8. Reproducing the results

See the README for full instructions. In short:

```bash
uv venv --python 3.12 && source .venv/bin/activate
uv pip install -r requirements.lock   # exact tested versions
python scripts/check_providers.py
python -m uvicorn app.main:app --port 8000
python -m bench.run_benchmark --runs 10 --gap 20                # main suite, 8 scenarios
python -m bench.run_benchmark --runs 2 --gap 20 --suite varied  # 24 further questions
python -m bench.run_benchmark --runs 2 --gap 20 --compare-pipeline stream,sequential
python -m bench.vad_eval
```

`pytest` runs 38 tests, including end-to-end tests that start the server, ask a question and interrupt the reply over WebSocket, and connect over WebRTC. `docker compose up --build` builds a self-contained image (the Dockerfile was not built in the final test environment). For the self-hosted model, see `docs/MODAL.md`.

## 9. Limitations of the first benchmark

Limitations of the final runs are listed at the end of section 12.

- **Sample size.** 14 TTFAB measurements and 3 barge-in measurements, limited by Groq's free-tier quota.
- **WebRTC measurements.** The live benchmark used the WebSocket transport. In WebRTC mode, audio packets carry no frame sequence numbers, so latency is reported from the server's clock only.
- **End of turn.** A fixed 220 ms silence is fast but can cut off a speaker who pauses mid-sentence.
- **Visual memory.** Earlier images are not kept in the conversation history, only what the agent said about them, to keep later turns fast.
- **Echo.** Without headphones, speaker audio can reach the microphone and trigger a false interruption, despite browser echo cancellation.
- **VAD test voice.** The offline VAD evaluation used a synthetic voice; with a Deepgram key the same script uses Deepgram's voice instead.

## 10. Follow-up experiments (12 December 2026)

After the first benchmark, three changes were added to attack the response-time gap and improve robustness, then measured with the live services. Raw results: [`docs/results/live-2026-12-12/summary_turn_detection.md`](results/live-2026-12-12/summary_turn_detection.md).

| Change | Measured result | Decision |
| --- | --- | --- |
| Deepgram Flux model-based turn detection: the response starts on Flux's eager end-of-turn signal and is released on the confirmed end of turn | Median TTFAB 1,091 ms (n = 6, 6/6 correct) against 970 ms for the VAD path in the same session (n = 7, 7/7 correct). Flux confirmed end of turn 370 to 950 ms after speech ended, against 220 ms for the VAD path | Kept as an option (`TURN_DETECTION=flux`); VAD stays the default |
| Gemini as a second vision model, raced against Groq (first token wins, the other stream is cancelled) | Gemini first token 1.1 s (`gemini-flash-lite-latest`) against 0.7 s for Groq; 1.2 to 13.7 s when Gemini's free tier was busy | Kept as a fallback: Groq wins almost every race, and Gemini answers when Groq is rate-limited, so turns are no longer skipped |
| First-token timeout (4 s) | A slow model now produces a short spoken apology instead of silence (verified with a deliberately slow mock model) | Kept |
| WebRTC transport (Opus mic and voice tracks, data channel for frames and control) | Verified in headless Chrome: full turns, agent voice received with a 29 ms jitter buffer, barge-in 62 ms from onset to cancel; automated test with a Python WebRTC peer | Kept as an option; the benchmark uses WebSocket because it measures on the client clock |

The second-day VAD result (median 970 ms) matches the first benchmark (991 ms), which confirms that the measurement is stable. Neither change reduced latency from India on free tiers: both add a network round trip to a US service on the critical path. This supports the analysis in section 6. The remaining levers are hosting the server close to the providers and using faster paid tiers.

Two provider problems were found and handled along the way:

- **Gemini thinking levels.** Gemini 3 models cannot switch thinking off, and `gemini-3.8-flash` refused the "minimal" level. Dropping the setting made it think at its default level (11.3 s to first token). The client now steps to the next low level ("low") instead, and uses "none" for Gemini 2.5 models.
- **Groq daily limit.** Groq's daily limit returns retry hints such as "try again in 7m12s". The race now parses them and skips a rate-limited provider until the limit lifts.

## 11. Barge-in and reliability changes (V4)

An external review raised that the user-facing barge-in figure (258 ms from the first sound of the interruption) misses the 150 ms target, and that generation cancellation waited on a network call. Changes:

| Change | Detail | Verified so far |
| --- | --- | --- |
| Two-stage barge-in | Stage 1: the first frame with VAD ≥ 0.25 while the agent speaks sends an urgent `pause` (the client stops output at once, keeping the queued voice). Stage 2: 2 frames ≥ 0.5 confirm, cancel generation and synthesis and flush. No confirmation within 300 ms: `resume` | On test speech, stage 1 fires 24 to 56 ms after speech starts (old rule: 88 to 120 ms) with no fires on room tone. Mock benchmark: voice paused within 1 ms of the first interrupting frame, cancel confirmed at 33 ms, 0 pauses during uninterrupted replies |
| Non-blocking cancellation | The TTS's local state is cancelled first (so no stale audio reaches the next turn), the VLM task is cancelled in the same step, and the provider's cancel message is sent in the background | Mock: detection to cancel 0.1 ms; generation stopped 0.3 ms |
| Urgent control messages | `pause` and `interrupt` are placed ahead of any queued audio on the socket | Unit and end-to-end tests |
| Bounded camera queue | Camera frames use a 4-frame queue that drops the oldest; the audio loop warns when it falls more than 320 ms behind | Unit test |
| Reproducibility | `requirements.lock` pins exact versions (Docker uses it); `--compare-config` benchmarks any session setting, e.g. interim speculation | Fresh install and the 22 tests of that version |

The live barge-in figures were re-measured with the corrected clips (section 12): pause 0.7–2.5 ms and cancel 31.5–34.4 ms after the first frame of the interrupting speech.

### Benchmark measurement fix (12 December 2026)

The first live V4 barge-in run (n = 3) measured the voice pausing 194 ms and generation being cancelled 258 ms after the first frame of the interrupting clip. Frame-by-frame analysis of that clip showed that its first 200 ms were near-silence after a click (−50 to −60 dBFS, zero-crossing rate about 0, Silero probability 0.01); the voice begins at 200 ms. The old fixed −45 dBFS trim kept the click and everything after it. Measured from the real voice onset, the pause comes about 0 to 10 ms and the cancellation about 60 ms after the user starts speaking.

The clips are now trimmed to the real voice onset and end: windows within 30 dB of the clip's loudest 10 ms window, for at least 30 ms, with a 10 ms margin. The same fix removes about 40 ms of fade at the end of clips, so earlier TTFAB figures, which were measured from the last frame of the clip, may be up to about 40 ms optimistic. The benchmark also now ignores interruptions that fire before the test speech, which explains one implausible 6 ms reading. All figures in section 12 use the corrected clips.

## 12. Hosting, picture size and a self-hosted model (13–14 December 2026)

All runs on 13 and 14 December used the corrected test clips. The server and the benchmark client ran in a GitHub Codespace (2 cores) in US East. Measured round trip from the codespace: Groq 3.7 ms, Gemini 4.0 ms, Deepgram 4.6 ms, Cartesia 5.5 ms. Raw results are in [`docs/results/`](results/).

### Changes before these runs

| Change | Why |
| --- | --- |
| Fresh frame on demand | At the user's pause the server asks the client for a frame immediately (`capture_now`), then waits up to 120 ms for it (`VISION_FRESH_WAIT_MS`). Without this, the fast US setup sometimes answered before the newest view arrived ("green square" when a triangle was showing). The frame arrived in time on every measured turn |
| Questions about earlier views | When a question refers to the past ("a moment ago", "earlier", "did I show"), the model is told to answer from the conversation. The small self-hosted model otherwise answered "I don't see any number in the current view"; with the hint, `memory_recall` was correct 3 of 3 times, then in every later run |
| Self-hosted model option | `LOCAL_LLM_URL` points the agent at any OpenAI-compatible server, for example vLLM. `deploy/kaggle/rtva_vision_server.ipynb` runs Qwen3-VL-4B on Kaggle's free T4 GPU behind a temporary HTTPS tunnel with an API key |
| Provider race | The winner's first token is no longer held back while the losing streams close; they close in the background (regression test: a loser with a 0.5 s teardown no longer delays the first token). A provider that answers in the same instant as the winner is now closed too, and the winner's stream is closed when its reply is cancelled (regression test with an exact tie). This affects only the race mode (`LLM_PROVIDER=auto` with two keys), not the Groq-only runs below |
| Question-aware views (option, off) | `VISION_VIEWS_BY_QUESTION=true` sends only the current view unless the question is about a change or several things ("which two", "what changed"). Measured with Groq at 320 px (2 runs each, 12/12 correct both ways): median 853 ms against 801 ms for up to 2 views, within Groq's run-to-run spread (single turns 634 to 1,633 ms). At 320 px the images are already small enough that halving them does not speed up Groq, so it stays off ([raw results](results/codespaces-groq-views-by-question/)) |
| Default voice: Deepgram Aura | Measured against Cartesia in the same setup (below). Same median, shorter tail, no separate credits |
| Two options from the stage timings | `CHUNK_FIRST_FLUSH_MS`: if no phrase boundary arrives that long after the model's first token, the finished words so far (at least two, never part of a word) go to the voice. `TTS_PROBE_CONNECTIONS`: at session start, open several Deepgram voice connections, time a two-character test phrase on each and keep the fastest. Both are covered by unit tests, including a stand-in Deepgram server with connections of different speeds |
| Stricter answer grading | A keyword now counts only if it is not negated in the same clause ("the circle is not red" no longer counts as "red"). Regrading all 300 recorded answers with the stricter rule changed none of them |
| Benchmark retries rate-limited questions | In every run, the fourth question (`scene_change`) hit Groq's per-minute token limit and was skipped. The benchmark now waits 30 s and asks a rate-limited question once more (`--retry-rate-limited`, 0 turns it off), so every scenario gets a result |
| Measurement guard | Cancel readings faster than one 32 ms audio frame after the interrupting speech began (seen twice, 3.5 and 4.3 ms) cannot come from that speech. They are kept in the raw results, marked as suspect, and left out of the statistics |

### Results

| Setup | Median TTFAB | p95 | n | Accuracy |
| --- | --- | --- | --- | --- |
| Laptop in Kolkata, Groq, 768 px / 3 views (11 Dec, section 5) | 991 ms | 1,190 ms | 14 | 13/13 |
| Codespace US East, Groq, 768 px / 3 views | 872 ms | 1,059 ms | 15 | 13/13 |
| Codespace US East, Groq, 320 px / 2 views, Cartesia voice | 749 ms | 991 ms | 12 | 11/11 |
| **same, Deepgram Aura voice (default)** | **755 ms** | **919 ms** | **16** | **14/14** |
| same, repeated 14 December in a new codespace | 818 ms | 1,334 ms | 16 | 13/14 |
| Codespace + Qwen3-VL-2B on Kaggle T4, 320 px / 2 views, Deepgram voice, first run | 665 ms | 746 ms | 16 | 14/14 |
| same, warmed up, first phrase after 8 words | 532 ms | 562 ms | 14 | 14/14 |
| same, warmed up, first phrase after 4 words | 537 ms | 639 ms | 14 | 14/14 |
| same, agent restarted with startup warm-up (model already warm on Kaggle) | 517 ms | 586 ms | 8 | 7/7 |
| Codespace + Qwen3-VL-4B on Kaggle T4, 768 px / 3 views | 1,377 ms | 1,747 ms | 16 | 14/14 |
| same, 448 px / 3 views | 1,049 ms | 1,244 ms | 8 | 7/7 |
| same, 320 px / 2 views | 867 ms | 1,159 ms | 8 | 7/7 |

Rate-limited turns are excluded rather than counted as slow (1 of 16 and 4 of 16 in the two Groq runs). The n column counts TTFAB measurements, including the replies before an interruption, which are not graded. In the 320 px Groq run both `scene_change` turns were rate-limited, so that configuration has no `scene_change` result yet; `scene_change` was correct in every other run on 13 December.

### Where the time goes (US East, Groq)

| Stage | 768 px / 3 views, Cartesia | 320 px / 2 views, Cartesia | 320 px / 2 views, Deepgram Aura (default) |
| --- | --- | --- | --- |
| Speech-to-text finishing (Deepgram) | 113 ms | 113 ms | 114 ms |
| Vision model first token (Groq) | 530 ms (400–840) | 450 ms (304–722) | 458 ms (360–736) |
| First phrase complete | about 40 ms | about 40 ms | about 40 ms |
| Voice first audio | 145 ms | 145 ms | 128 ms (121–136) |

From Kolkata, speech-to-text finishing took 343 ms; in US East it takes about 113 ms. Cartesia's first audio stayed at 120–160 ms in both places, so that is the service's own synthesis time. With Groq, the vision model's first token is now about 60% of the total.

### The self-hosted model

The Kaggle notebook's quick test and `check_providers` reported a first token in 95 ms on the GPU, and 136 ms from the codespace through the tunnel. Those tests send the same picture every time, and vLLM caches processed images (its log showed a 75% multimodal cache hit rate). In the benchmark every turn brings new camera views, so the T4 must encode each image and process about 500–950 prompt tokens. That took several hundred milliseconds, and the more pixels, the longer. Shrinking views from 768 to 320 px cut the median from 1,377 to 867 ms with no loss of accuracy.

The free T4 thus matched Groq (867 against 872 ms at comparable settings) without any rate limits. It could not beat Groq at 320 px (749–755 ms). Two operational lessons from the notebook:
- Cloudflare's free tunnels sometimes refuse new tunnels (HTTP 429) or answer 502 for the first seconds. The notebook retries and falls back to localhost.run.
- An interrupt in the notebook kills child processes, so the model server now runs in its own session.

### The smaller self-hosted model and warm-up

Qwen3-VL-2B on the same Kaggle T4, behind the same tunnel, produced its first token in a median of about 236 ms with fresh pictures (135–336 ms), half of Groq's 458 ms. Its first full benchmark run had a median of 665 ms. Two runs straight after, with the model now warm, came in at 532 and 537 ms, every answer correct ([raw results](results/codespaces-kaggle-t4-qwen3vl2b-320px/), [warm runs](results/codespaces-kaggle-2b-first-phrase/)).

The roughly 130 ms difference first looked like warm-up: vLLM compiles GPU kernels the first time it meets a new input shape, and its log on Kaggle warned about this. The agent now sends a few warm-up questions to a self-hosted model at startup (`LLM_WARMUP_QUESTIONS`, default 3 rounds), using random pictures in the sizes a turn sends. A later test did not support warm-up as the main cause. On a freshly started Kaggle session, a run straight after the agent's warm-up had a median of 696 ms ([raw results](results/kaggle-2b-tuning/fresh-start/)). That whole session then stayed 150–250 ms slower than the earlier one, however many requests it served. The more likely explanation is variation between Kaggle machines and tunnel routes. Single runs from different sessions are therefore not comparable within about ±150 ms. Settings are compared side by side within one session (below).

The first spoken phrase was compared at "after 4 words" against the default "after 8 words" (`chunk_first_max_words=3,7`): 537 against 532 ms, so no gain from the word limit. The stage timings show phrase buffering is still large, though: about 170 ms from the 2B model's first token to a complete first phrase (next section).

### Tuning comparisons (self-hosted Qwen3-VL-2B, one Kaggle session)

Each setting was compared side by side, 2 runs per value, 14 graded answers each, all correct ([raw results](results/kaggle-2b-tuning/)).

| Setting | A | B | Median change | Decision |
| --- | --- | --- | --- | --- |
| Start on the transcript's first draft (`speculate_on_interim`) | off: 847 ms (p90 974) | on: 705 ms (p90 774) | −142 ms in total, but only about −50 ms from speculation itself | On for self-hosted models (`SPECULATE_ON_INTERIM=auto`): the answer is used only if the final transcript matches, and a discarded attempt costs no API fee or quota on your own GPU (it still uses GPU time). The stage timings show the model started about 50 ms earlier (run start 117 → 66 ms). Most of the remaining gap was Deepgram's voice starting in 48 ms instead of 133 ms in the second run, which speculation does not affect. Off for Groq (see below) |
| Picture size (`vision_max_side`) | 256 px: 764 ms | 320 px: 798 ms | −34 ms | Kept 320 px. A small gain, and 256 px risks small text on real webcams |
| End-of-speech silence (`eou_silence_ms`) | 160 ms: 800 ms | 220 ms: 829 ms | −29 ms | Kept 220 ms, so slower speakers are not cut off mid-sentence |
| One view for simple questions (`vision_views_by_question`) | off: 708 ms | on: 777 ms | no gain | Off |
| History kept (`llm_history_turns`) | 2: 822 ms | 8: 837 ms | no real difference | Kept 8 |

Two follow-up runs the same night:
- **Groq with first-draft speculation:** without it, the median was 821 ms (14/14). With it, every second or third question hit Groq's free per-minute token limit, because each discarded attempt is a full request. The answers that got through took 678–1,447 ms, and the daily quota then ran out mid-run (the run was stopped, so it has no saved summary). Speculation therefore stays off for hosted free tiers, which the `auto` setting already does.
- **Full self-hosted run with speculation on:** median 860 ms, p95 1,101 ms, 14/14 correct, cancel 32.2–32.7 ms ([raw results](results/kaggle-2b-tuning/full-run-speculation-on/)). The same setting measured 705 ms an hour earlier in the same session. The session as a whole slowed down over the night, so this run is not used as a headline figure.

### What the stage timings show

Computed from the raw results (medians per run, ms; the model's first token is measured from its own request, and phrase buffering from that first token to a complete first phrase):

| Run | Transcript final | Model first token | Phrase buffering | Voice first audio | Total |
| --- | --- | --- | --- | --- | --- |
| Groq, Deepgram voice (default) | 114 | 449 | about 70 | 128 | 755 |
| 2B, fastest session (warm restart) | 63 | 220 | about 170 | 47 | 517 |
| 2B, slowest session (late full run) | 72 | 399 | about 220 | 137 | 860 |

Three findings:
1. **Deepgram is either fast or slow, per connection.** Across all 2B runs, the transcript finished in about 55–66 ms whenever the voice started in about 48 ms, and in about 112–117 ms whenever the voice took about 100–137 ms. That swing (about 140 ms per turn) changes between runs, even within one session. It explains much of the run-to-run variation and confounds the side-by-side comparisons above. The cause is not known; picking the faster of two connections at session start is a possible fix that has not been tried.
2. **The self-hosted model's first token also varied** between sessions (220 against 399 ms), so the Kaggle machine or tunnel varies too.
3. **Phrase buffering on the 2B model takes 160–220 ms**, against about 70 ms on Groq. The 2B model, or the tunnel, delivers words more slowly. A time-based first-phrase flush (speak the first few words if no phrase boundary has arrived within a short time) could cut this; the word-count limit alone did not.

### Two fixes tested from the stage timings

Same Kaggle session, side by side (`--compare-config chunk_first_flush_ms=0,60`, 2 runs each), with the voice-connection probe on ([raw results](results/kaggle-2b-tuning/first-phrase-flush/)):

| | Transcript final | Model first token | Phrase buffering | Voice first audio | Total median | Accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| No time limit | 62 ms | 378 ms | 195 ms | 132 ms | 812 ms | 14/14 |
| First phrase after at most 60 ms | 112 ms | 370 ms | **126 ms** | 130 ms | **768 ms** | 12/13 |

- **The time limit on the first phrase works:** −68 ms of phrase buffering. The transcript happened to finish 50 ms later during that run, so the total understates the gain. It is now on automatically for a self-hosted model (`CHUNK_FIRST_FLUSH_MS=auto` → 60 ms). Hosted models write fast enough that it rarely triggers, so it stays off for them.
- **The one miss was the model server, not the time limit.** For `memory_set`, the Kaggle server answered "Internal server error" before any word, so that turn had no audio, and the following `memory_recall` correctly had no number to recall. The agent now retries once when a server error arrives before the first token (rate limits are never retried).
- **Picking the fastest Deepgram voice connection does not help.** Three connections opened together answered the test phrase in 129, 130 and 130 ms, and in a second session in 132, 137 and 152 ms. Deepgram's fast and slow phases change over time, not per connection, so `TTS_PROBE_CONNECTIONS` stays off.

### Repeat of the default configuration (14 December)

The default setup (Groq, 320 px, Deepgram voice) was run again the next day in a newly created codespace, also in US East. Measured round trips: Groq 3.7 ms, Gemini 7.7 ms, Cartesia 8.8 ms, Deepgram 29.6 ms ([raw results](results/codespaces-groq-default-2026-12-14/)).

- Median 818 ms, p95 1,334 ms, fastest 446 ms (n = 16), against 755 ms and 919 ms the day before.
- Speech-to-text finishing (about 110 ms) and the voice's first audio (about 135 ms) were unchanged. Groq's first token was slower and more spread out: 327–988 ms, median about 535 ms, against 360–736 ms and 449 ms the day before. The server also logged Groq's per-minute token limit several times. Each question uses about 2,000 of the free tier's 7,000 input tokens per minute.
- Accuracy 13/14. The miss was a real vision error: for the red and blue shapes Groq answered "red and yellow". The same question was answered correctly in every earlier run.

So on free tiers the default setup's median ranges from about 755 to 820 ms from one day to the next, depending mostly on Groq.

### A faster GPU: Modal L4 (14 December)

The same Qwen3-VL-2B model ran on an NVIDIA L4 on Modal in US East (`deploy/modal/vision_server.py`, free monthly credit), next to the codespace. Same settings as the Kaggle runs ([first run](results/modal-l4-qwen3vl2b-first/), [final run](results/modal-l4-qwen3vl2b-final/)):

| Run | Median | Mean | p95 | Fastest | Under 500 ms | Accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| First | 480 ms | 464 ms | 537 ms | 280 ms | 13 of 21 | 18/21 |
| After the end-of-turn fix | 472 ms | 452 ms | 535 ms | 285 ms | 16 of 24 | 21/21 |
| **After the first-phrase timer fix, 80 benchmark turns** | **418 ms** | **413 ms** | **491 ms** | **213 ms** | **78 of 80** | **70/70** |

Stage medians of the 24-turn run after the end-of-turn fix: transcript final 113 ms, the model's first token **111 ms** (against 220–399 ms on Kaggle's T4), phrase buffering 119 ms, voice first audio 130 ms. Starting on the transcript's first draft overlaps the transcript with the model, so the stages add up to more than the total. Slowest questions on average: `two_views` (536 ms, two views to read) and the reply before an interruption (521 ms); fastest `number_card` (318 ms).

**A turn-taking problem the speed exposed.** In the first run all three `scene_change` questions failed with "agent answered before the question ended". The test question is "Now... what shape am I showing you right now?", with a natural pause after "Now". The recogniser wrote that first part as "Now." with a full stop, so the agent treated it as a finished question. On slower setups the speaker had resumed before any audio was ready; on the L4 the answer was ready within the pause. A lone opener ("Now", "So", "Okay", "Well" ...) now counts as an unfinished question whatever its punctuation, so the agent waits the extra 400 ms (`EOU_INCOMPLETE_EXTRA_MS`) for the rest. After the fix all three passed, in 379–386 ms.

**The first-phrase time limit restarted itself.** Phrase buffering stayed about 119 ms even with the 60 ms limit. When the limit passed before two whole words had arrived, the code started a new 60 ms wait instead of speaking at the next word. It now speaks as soon as the second word is complete (regression test).

**Final run, 80 benchmark turns** (10 runs of the 8 scenarios, [raw results](results/modal-l4-final-80/)). Stage medians: transcript final 70 ms, model first token 172 ms, phrase buffering **72 ms** (119 ms before the timer fix), voice first audio 99 ms. Interruptions: voice paused 0.7–2.9 ms and reply cancelled 31.5–34.4 ms after the first speech frame (n = 10). Per question, median (slowest): `number_card` 269 (362), `scene_change` 396 (426), `shape_color` 407 (417), `memory_recall` 424 (472), `memory_set` 424 (468), `read_word` 449 (494), `two_views` 465 (556), reply before an interruption 469 (521) ms. Only two answers took longer than 500 ms: one `two_views` (556 ms, two views to read) and one reply before an interruption (521 ms).

What changed from the 472 ms run: the timer fix took about 47 ms off phrase buffering, and Deepgram was in a faster phase (transcript 113 → 70 ms, voice 130 → 99 ms). The model's first token was slower (111 → 172 ms). Part of the 54 ms improvement is therefore the fix and part is Deepgram's hour-to-hour speed, as seen throughout this section.

### A wider test set (`--suite varied`)

The main suite repeats 8 questions, so its accuracy says little about questions it does not contain. A second suite has 24 different questions, each asked once per run in one of four other voices (Deepgram Aura Luna, Apollo, Helena and Orion):
- counting, alone and among other shapes;
- left/right, top/bottom and size comparison;
- yes/no, with the object absent or present;
- multi-word signs, a three-digit number, small white text on black, a long word and text colour;
- dim lighting (35% brightness), low contrast, heavy noise and a dark background;
- two questions that need no visual information (general knowledge, arithmetic);
- a colour memory across turns, a colour change while speaking, and the order of two views.

**Results on the Modal L4 setup** (2 runs, 48 graded answers, [raw results](results/modal-l4-varied/)): median TTFAB 300 ms (p95 379 ms) on the answers that completed, and **38 of 48 correct (79%)**.
- **Correct every time:** all counting, left/right, size, yes/no, reading (including small white "EXIT" on black), dim/low-contrast/noisy/dark pictures, both questions that need no visual information and the colour memory, whenever the question reached the agent whole.
- **8 misses were turn-taking, not vision.** The new voices pause mid-sentence, and the agent answered the first half:

  | First part heard | Rest of the question | Status |
  | --- | --- | --- |
  | "What shape" (2 words, no punctuation) | "is that the top?" | Fixed: a short unpunctuated fragment now counts as unfinished |
  | "What?" (one word) | "Color was the card I showed you before" | Fixed: a lone word counts as unfinished, except complete one-word replies ("Yes", "Stop") |
  | "Can you read the word" | "On the sign?" | Not fixed: longer phrases without a question mark are left alone, because complete questions such as "Is the square blue" often arrive unpunctuated, and waiting on them would slow normal answers |
  | "Which circle is bigger?" | "The red one or the blue one?" | Not fixed: the first part is a complete question; telling it apart needs intonation |
  | "What did I show you first?" | "And what came after?" | Not fixed, same reason |

  In these cases the agent recovers: the continuation interrupts its first words, and it then answers the whole question correctly ("The blue one is bigger").

**Rerun after the two fixes** (2 runs, same 24 questions and voices, [raw results](results/modal-l4-varied-2/)): **48 of 48 correct**, no question answered early, median TTFAB 450 ms (p95 543 ms), 36 of 48 answers under 500 ms. The unfixed patterns did not occur this time, most likely because the recogniser punctuated the pauses differently, so they can still happen. The slower median than the first varied run (300 ms) is not the fix: the voice's first audio took 130 ms against 48 ms (Deepgram's slow and fast phases), and the model's first token 166 against 125 ms. The fix only adds waiting time to very short fragments.
- **2 real errors, both about change over time, in the first run only.** "The shape is red" when it had just turned blue, and "the same red circle again" instead of a blue square. The small 2B model sometimes mixes up which of two side-by-side views is the current one. The same questions were answered correctly in the second run, and the main suite's `scene_change` and `two_views` passed 10 out of 10.

### Decision and remaining gap

The defaults are now Groq with 320 px views, at most 2 views per question, and the Deepgram Aura voice; they work for anyone with free API keys and no GPU. Deepgram's voice starts about 17 ms sooner than Cartesia's, has a shorter slow tail, needs no separate account, and Cartesia's free credits ran out during benchmarking (every reply failed with HTTP 402 once they did). The fastest measured setup is the self-hosted Qwen3-VL-2B on a Modal L4 (median 418 ms, 78 of 80 answers under 500 ms), which needs a GPU (Modal's free monthly credit covers about 35 hours on an L4).

Speech-to-text, the first phrase and the voice add up to about 250–300 ms, so under 500 ms needs a vision model that returns its first token for a new image question in under about 200 ms. Moving the self-hosted model from Kaggle's T4 to an L4 did this (first token 111–172 ms against 220–399 ms). Remaining options, not tested because they need paid resources:
1. A paid low-latency tier of a hosted vision model, so the no-GPU default could also reach the target.
2. Other GPU configurations (for example A10G or A100) to keep the tail under 500 ms on questions with two views.
3. A voice service with a faster first audio (Deepgram Aura takes about 50–130 ms depending on its phase, Cartesia about 145 ms).

Limitations of these runs:
- **Samples.** The final runs have 80 (main) and 48 (varied) turns; the Groq and Kaggle runs 8 to 16 turns each.
- **Synthetic scenes.** Large shapes and text on plain backgrounds; real webcam scenes are only covered by the live demonstration (section 13).
- **Benchmark client next to the server.** The figures leave out the round trip between a user's browser and the server, which section 13 shows separately.
- **Variation between runs.** Deepgram's fast and slow phases and the GPU host move the median by up to about 150 ms between sessions.
- **Turn-taking.** Some mid-sentence pauses after a complete-sounding phrase are still answered early (see the varied suite above).
- **Docker.** The image was not built in the final test environment.

## 13. Live browser demonstration (15 December 2026)

The system was also used live from a browser on a MacBook in India, connected to the server in a GitHub Codespace in US East, with the self-hosted Qwen3-VL-2B on the Modal L4. This is a recorded demonstration, not a controlled benchmark.

- **Covered:** naming a held object (a black water bottle), a colour (a red pen), reading a printed book title, a scene change (a smartphone), recalling an earlier view ("The water bottle you showed earlier was black") and interrupting a long answer, after which the agent answered the new request.
- **Browser dashboard:** TTFAB median 792 ms and p95 822 ms over 7 turns (single turns about 690–820 ms); network round trip 273–354 ms; "barge-in: voice stopped" 267 and 272 ms.
- **Why these figures are higher:** the browser measures on its own clock, so every figure includes the India–US round trip (about 300 ms) and the browser's audio buffering. The barge-in figure runs from sending the audio frame where speech began until the browser's audio worklet confirms that playback is paused or flushed. It therefore includes the network round trip, the server's detection (the few milliseconds measured in section 12) and the browser's acknowledgement, but not the physical silence of the speaker. Hosting the server and the model in the same region as the user would remove most of the gap.

## 14. Conclusion

The agent ingests audio and video continuously, filters camera frames into a few keyframes, starts its reply speculatively before the end of turn is confirmed, streams the model's words into the voice phrase by phrase, and stops in two stages when the user talks over it.

Over the project the median TTFAB fell from 991 ms (first benchmark: laptop in India, Groq, 768 px views) to 418 ms (server in US East, self-hosted Qwen3-VL-2B on an L4, 320 px views, first-phrase timer). These two figures come from different hosting and models, so the 58% reduction reflects the whole set of changes rather than any single one; section 12 measures the contribution of each step. In the final configuration 78 of 80 answers arrived in under 500 ms (p95 491 ms) and all 70 graded answers were correct; on 24 further questions in four voices the median was 450 ms with 48 of 48 correct. The pause and cancel signals for an interruption arrive within 3 and 35 ms of the user's first speech frame.

The no-GPU default (Groq) does not reach the target (755–818 ms), because a hosted model's first token takes about 450–550 ms. The main open problems are the network distance between user and server, end-of-turn detection when a speaker pauses after a complete-sounding phrase, and performance on real, cluttered scenes beyond the synthetic test set.
