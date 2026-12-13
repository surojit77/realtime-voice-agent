# Benchmark (true)

Config: `{"asr": "deepgram", "llm": "groq:qwen/qwen3.8-27b", "tts": "cartesia", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220, "vision_views_by_question": "true"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 12 | 921.6 | 852.9 | 1188.9 | 1286.7 | 683.3 | 1406.1 |
| ttfab_vad_ms | 12 | 918.9 | 829.1 | 1188.9 | 1286.7 | 683.3 | 1406.1 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 118.3 | 111.5 | 142.9 |
| eou_commit_ms | 220.2 | 219.9 | 222.3 |
| run_start_ms | 118.4 | 111.6 | 143.0 |
| vision_select_ms | 1.6 | 0.2 | 8.4 |
| llm_ttft_ms | 619.1 | 518.6 | 1001.1 |
| first_phrase_ms | 777.3 | 683.3 | 1157.2 |
| tts_ttfb_ms | 140.6 | 143.0 | 154.6 |
| ttfab_server_ms | 918.0 | 828.2 | 1285.6 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=12)
- Network RTT to server: p50 0.4 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 1051, "keyframes": 133, "keyframe_ratio": 0.127, "compute_saving": 0.873, "retention": 0.963, "images_sent": 20, "naive_images": 269, "image_saving": 0.926, "image_kb_sent": 76.3, "avg_analyze_ms": 1.0, "fps_target": 1.0}`

Errors:
- scene_change: provider rate limit
- scene_change: provider rate limit

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 733.6 |  | True | The number written on the card is 7. |
| 1 | shape_color | 925.0 |  | True | The circle is red. |
| 1 | read_word | 919.7 |  | True | Yes, the word on the screen is "BANANA." |
| 1 | scene_change |  |  |  | provider rate limit |
| 1 | two_views | 1187.9 |  | True | The shapes were red and blue. |
| 1 | memory_set | 764.4 |  | True | I remember the number 42. |
| 1 | memory_recall | 683.3 |  | True | 42. |
| 2 | number_card | 738.4 |  | True | The number on the card is 7. |
| 2 | shape_color | 763.8 |  | True | The circle is red. |
| 2 | read_word | 786.1 |  | True | The word on the screen is "BANANA." |
| 2 | scene_change |  |  |  | provider rate limit |
| 2 | two_views | 1406.1 |  | True | The shapes were red and blue. |
| 2 | memory_set | 962.3 |  | True | I remember the number 42. |
| 2 | memory_recall | 1189.0 |  | True | 42. |
