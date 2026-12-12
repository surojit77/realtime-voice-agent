# Benchmark (sequential)

Config: `{"asr": "mock", "llm": "mock:mock", "tts": "mock", "vad": "silero", "vision_strategy": "adaptive", "pipeline": "sequential", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 3 | 656.3 | 648.6 | 669.8 | 672.4 | 645.1 | 675.1 |
| ttfab_vad_ms | 3 | 667.3 | 648.6 | 697.8 | 704.0 | 643.1 | 710.1 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 115.0 | 124.9 | 125.8 |
| eou_commit_ms | 220.7 | 220.3 | 221.6 |
| run_start_ms | 115.1 | 125.0 | 125.9 |
| vision_select_ms | 0.3 | 0.3 | 0.3 |
| llm_ttft_ms | 180.7 | 180.6 | 181.0 |
| first_phrase_ms | 579.8 | 562.6 | 616.2 |
| tts_ttfb_ms | 86.4 | 86.8 | 87.2 |
| ttfab_server_ms | 666.2 | 647.6 | 702.8 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **0.0** (n=3) - mock LLM, so accuracy is not meaningful
- Network RTT to server: p50 0.8 ms
- Vision stats: `{"type": "vision_stats", "frames_in": 71, "keyframes": 11, "keyframe_ratio": 0.155, "compute_saving": 0.845, "retention": 0.986, "images_sent": 8, "naive_images": 47, "image_saving": 0.83, "image_kb_sent": 96.5, "avg_analyze_ms": 1.471, "fps_target": 1.5}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | shape_color | 675.1 |  | False | I am a mock model and received 1 camera image. You asked: Camera: current view. What color |
| 1 | read_word | 648.6 |  | False | I am a mock model and received 1 camera image. You asked: Camera: current view. Can you re |
| 1 | number_card | 645.1 |  | False | I am a mock model and received 1 camera image. You asked: Camera: current view. What numbe |
