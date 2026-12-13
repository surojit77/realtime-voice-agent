# Benchmark (3)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220, "chunk_first_max_words": "3"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 512.3 | 537.3 | 603.4 | 639.0 | 374.8 | 682.5 |
| ttfab_vad_ms | 14 | 507.8 | 522.0 | 601.6 | 639.0 | 374.8 | 682.5 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 67.9 | 60.6 | 95.8 |
| eou_commit_ms | 220.6 | 220.6 | 221.2 |
| run_start_ms | 68.0 | 60.6 | 95.9 |
| vision_select_ms | 6.5 | 3.8 | 22.8 |
| llm_ttft_ms | 239.5 | 215.8 | 341.2 |
| first_phrase_ms | 456.2 | 469.2 | 575.7 |
| tts_ttfb_ms | 50.7 | 50.6 | 58.8 |
| ttfab_server_ms | 506.9 | 521.2 | 637.9 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.357** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 376, "keyframes": 38, "keyframe_ratio": 0.101, "compute_saving": 0.899, "retention": 0.894, "images_sent": 16, "naive_images": 206, "image_saving": 0.922, "image_kb_sent": 71.3, "avg_analyze_ms": 1.103, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 682.5 |  | True | The number on the card is 7. |
| 1 | shape_color | 374.8 |  | True | The circle is red. |
| 1 | read_word | 574.9 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 539.4 |  | True | I am showing you a triangle. |
| 1 | two_views | 568.9 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 504.7 |  | True | The number on the card is 42. |
| 1 | memory_recall | 553.2 |  | True | The number you showed me a moment ago was 42. |
| 2 | number_card | 422.4 |  | True | The number on the card is 7. |
| 2 | shape_color | 383.2 |  | True | The circle is red. |
| 2 | read_word | 535.3 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 544.6 |  | True | I am showing you a triangle. |
| 2 | two_views | 615.6 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 2 | memory_set | 408.9 |  | True | The number on the card is 42. |
| 2 | memory_recall | 464.4 |  | True | The number you showed me a moment ago was 42. |
