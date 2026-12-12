# Benchmark (stream)

Config: `{"asr": "mock", "llm": "mock:mock", "tts": "mock", "vad": "silero", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 3 | 459.1 | 446.9 | 503.2 | 510.3 | 413.1 | 517.3 |
| ttfab_vad_ms | 3 | 469.9 | 477.3 | 483.8 | 484.6 | 446.9 | 485.4 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 115.5 | 125.2 | 127.2 |
| eou_commit_ms | 220.6 | 220.6 | 220.9 |
| run_start_ms | 115.8 | 125.3 | 127.7 |
| vision_select_ms | 1.3 | 1.0 | 2.6 |
| llm_ttft_ms | 181.4 | 181.6 | 181.8 |
| first_phrase_ms | 386.0 | 394.2 | 400.5 |
| tts_ttfb_ms | 82.9 | 83.2 | 83.4 |
| ttfab_server_ms | 468.9 | 476.3 | 483.6 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.667** of turns
- Visual-verbal accuracy: **0.0** (n=3) - mock LLM, so accuracy is not meaningful
- Network RTT to server: p50 0.8 ms
- Vision stats: `{"type": "vision_stats", "frames_in": 71, "keyframes": 11, "keyframe_ratio": 0.155, "compute_saving": 0.845, "retention": 0.986, "images_sent": 8, "naive_images": 48, "image_saving": 0.833, "image_kb_sent": 96.8, "avg_analyze_ms": 1.493, "fps_target": 2.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | shape_color | 517.3 |  | False | I am a mock model and received 1 camera image. You asked: Camera: current view. What color |
| 1 | read_word | 446.9 |  | False | I am a mock model and received 1 camera image. You asked: Camera: current view. Can you re |
| 1 | number_card | 413.1 |  | False | I am a mock model and received 1 camera image. You asked: Camera: current view. What numbe |
