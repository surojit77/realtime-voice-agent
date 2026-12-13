# Benchmark (7)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220, "chunk_first_max_words": "7"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 511.1 | 532.3 | 559.8 | 562.2 | 380.6 | 562.8 |
| ttfab_vad_ms | 14 | 506.5 | 526.9 | 540.8 | 548.4 | 380.6 | 561.9 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 72.8 | 64.8 | 132.8 |
| eou_commit_ms | 220.7 | 220.4 | 222.2 |
| run_start_ms | 72.9 | 64.8 | 133.0 |
| vision_select_ms | 4.6 | 3.0 | 12.3 |
| llm_ttft_ms | 207.3 | 199.4 | 260.9 |
| first_phrase_ms | 456.4 | 478.8 | 497.0 |
| tts_ttfb_ms | 49.2 | 49.5 | 54.7 |
| ttfab_server_ms | 505.7 | 526.1 | 547.0 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.286** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 362, "keyframes": 35, "keyframe_ratio": 0.097, "compute_saving": 0.903, "retention": 0.884, "images_sent": 16, "naive_images": 199, "image_saving": 0.92, "image_kb_sent": 71.9, "avg_analyze_ms": 1.144, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 532.9 |  | True | The number written on the card is 7. |
| 1 | shape_color | 381.3 |  | True | The circle is red. |
| 1 | read_word | 562.8 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 531.7 |  | True | I am showing you a triangle. |
| 1 | two_views | 561.9 |  | True | The two colors of the shapes are red and blue. |
| 1 | memory_set | 523.4 |  | True | The number on the card is 42. |
| 1 | memory_recall | 540.0 |  | True | You showed me the number 42. |
| 2 | number_card | 541.1 |  | True | The number written on the card is 7. |
| 2 | shape_color | 380.6 |  | True | The circle is red. |
| 2 | read_word | 554.9 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 515.5 |  | True | You are showing me a triangle. |
| 2 | two_views | 536.9 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 2 | memory_set | 496.9 |  | True | The number on the card is 42. |
| 2 | memory_recall | 495.2 |  | True | You showed me the number 42. |
