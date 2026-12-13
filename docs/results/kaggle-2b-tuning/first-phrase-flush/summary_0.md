# Benchmark (0)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": true, "eou_silence_ms": 220, "chunk_first_flush_ms": "0"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 817.7 | 812.4 | 909.4 | 1037.0 | 619.1 | 1219.1 |
| ttfab_vad_ms | 14 | 813.1 | 812.4 | 909.4 | 1037.0 | 619.1 | 1219.1 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 66.9 | 61.6 | 94.9 |
| eou_commit_ms | 220.3 | 220.0 | 221.7 |
| run_start_ms | 64.5 | 57.8 | 95.1 |
| vision_select_ms | 8.1 | 4.2 | 21.9 |
| llm_ttft_ms | 405.9 | 377.8 | 550.7 |
| first_phrase_ms | 678.8 | 675.0 | 899.4 |
| tts_ttfb_ms | 133.4 | 132.0 | 145.0 |
| ttfab_server_ms | 812.2 | 810.8 | 1036.1 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 369, "keyframes": 37, "keyframe_ratio": 0.1, "compute_saving": 0.9, "retention": 0.9, "images_sent": 22, "naive_images": 273, "image_saving": 0.919, "image_kb_sent": 95.6, "avg_analyze_ms": 1.205, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 831.5 |  | True | The number written on the card is 7. |
| 1 | shape_color | 646.4 |  | True | The circle is red. |
| 1 | read_word | 748.7 |  | True | The word on the screen is BANANA. |
| 1 | scene_change | 744.3 |  | True | You are showing me a triangle. |
| 1 | two_views | 802.2 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 822.7 |  | True | The number on the card is 42. |
| 1 | memory_recall | 829.3 |  | True | You showed me the number 42. |
| 2 | number_card | 1219.1 |  | True | The number written on the card is 7. |
| 2 | shape_color | 619.1 |  | True | The circle is red. |
| 2 | read_word | 783.1 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 840.4 |  | True | You are showing me a triangle. |
| 2 | two_views | 789.8 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 2 | memory_set | 938.9 |  | True | The number on the card is 42. |
| 2 | memory_recall | 832.9 |  | True | You showed me the number 42. |
