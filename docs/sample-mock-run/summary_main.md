# Benchmark (main)

Config: `{"asr": "mock", "llm": "mock:mock", "tts": "mock", "vad": "silero", "vision_strategy": "adaptive", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 16 | 439.9 | 443.8 | 476.5 | 476.9 | 321.0 | 477.6 |
| ttfab_vad_ms | 16 | 447.7 | 443.8 | 462.9 | 476.9 | 440.7 | 477.6 |
| barge_in_ms | 2 | 64.9 | 64.9 | 65.7 | 65.8 | 63.9 | 65.9 |
| barge_in_vad_ms | 2 | 64.9 | 64.9 | 65.7 | 65.8 | 63.9 | 65.9 |
| barge_in_server_cancel_ms | 2 | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 96.9 | 93.1 | 125.6 |
| eou_commit_ms | 220.5 | 220.2 | 221.4 |
| run_start_ms | 97.0 | 93.2 | 125.7 |
| vision_select_ms | 0.3 | 0.3 | 0.4 |
| llm_ttft_ms | 180.7 | 180.6 | 181.3 |
| first_phrase_ms | 364.6 | 360.5 | 393.5 |
| tts_ttfb_ms | 81.9 | 81.8 | 83.0 |
| ttfab_server_ms | 446.5 | 442.6 | 475.9 |
| images | 1.9 | 2.0 | 3.0 |

- TTFAB under 500 ms: **1.0** of turns
- Visual-verbal accuracy: **0.0** (n=14)
- Network RTT to server: p50 0.6 ms
- Vision stats: `{"type": "vision_stats", "frames_in": 467, "keyframes": 65, "keyframe_ratio": 0.139, "compute_saving": 0.861, "retention": 0.983, "images_sent": 100, "naive_images": 372, "image_saving": 0.731, "image_kb_sent": 682.7, "avg_analyze_ms": 1.255, "fps_target": 1.5}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 321.0 |  | False | I am a mock model and received 2 camera images. You asked: What number is written on the c |
| 1 | shape_color | 476.3 |  | False | I am a mock model and received 1 camera image. You asked: What color is the circle?. |
| 1 | read_word | 444.0 |  | False | I am a mock model and received 1 camera image. You asked: Can you read the word on the scr |
| 1 | scene_change | 446.0 |  | False | I am a mock model and received 3 camera images. You asked: Now what shape am I showing you |
| 1 | two_views | 476.7 |  | False | I am a mock model and received 3 camera images. You asked: Which two colors did the shapes |
| 1 | memory_set | 443.2 |  | False | I am a mock model and received 1 camera image. You asked: Please remember the number on th |
| 1 | memory_recall | 444.3 |  | False | I am a mock model and received 2 camera images. You asked: What number did I show you a mo |
| 1 | barge_in | 444.8 | 65.9 |  | I am a mock model a |
| 2 | number_card | 377.6 |  | False | I am a mock model and received 2 camera images. You asked: What number is written on the c |
| 2 | shape_color | 475.9 |  | False | I am a mock model and received 1 camera image. You asked: What color is the circle?. |
| 2 | read_word | 443.5 |  | False | I am a mock model and received 1 camera image. You asked: Can you read the word on the scr |
| 2 | scene_change | 440.9 |  | False | I am a mock model and received 3 camera images. You asked: Now what shape am I showing you |
| 2 | two_views | 477.6 |  | False | I am a mock model and received 3 camera images. You asked: Which two colors did the shapes |
| 2 | memory_set | 441.8 |  | False | I am a mock model and received 1 camera image. You asked: Please remember the number on th |
| 2 | memory_recall | 441.0 |  | False | I am a mock model and received 2 camera images. You asked: What number did I show you a mo |
| 2 | barge_in | 443.1 | 63.9 |  | I am a mock model a |
