# Benchmark (true)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220, "vision_views_by_question": "true"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 828.5 | 776.6 | 1073.9 | 1115.1 | 640.4 | 1116.7 |
| ttfab_vad_ms | 14 | 823.9 | 776.6 | 1073.9 | 1115.1 | 640.4 | 1116.7 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 75.3 | 69.8 | 106.8 |
| eou_commit_ms | 220.3 | 220.4 | 220.7 |
| run_start_ms | 75.3 | 70.0 | 106.9 |
| vision_select_ms | 1.4 | 0.2 | 8.4 |
| llm_ttft_ms | 417.8 | 356.6 | 700.3 |
| first_phrase_ms | 689.4 | 640.4 | 985.3 |
| tts_ttfb_ms | 133.8 | 134.8 | 139.5 |
| ttfab_server_ms | 823.2 | 775.8 | 1114.3 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.4 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 363, "keyframes": 36, "keyframe_ratio": 0.099, "compute_saving": 0.901, "retention": 0.89, "images_sent": 16, "naive_images": 204, "image_saving": 0.922, "image_kb_sent": 62.6, "avg_analyze_ms": 1.041, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 750.5 |  | True | The number written on the card is 7. |
| 1 | shape_color | 640.5 |  | True | The circle is red. |
| 1 | read_word | 905.1 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 683.9 |  | True | I'm showing you a triangle. |
| 1 | two_views | 980.0 |  | True | The two colors of the shapes are red and blue. |
| 1 | memory_set | 787.9 |  | True | The number on the card is 42. |
| 1 | memory_recall | 765.2 |  | True | The number you showed me a moment ago is 42. |
| 2 | number_card | 1116.7 |  | True | The number written on the card is 7. |
| 2 | shape_color | 640.4 |  | True | The circle is red. |
| 2 | read_word | 894.7 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 699.7 |  | True | I'm showing you a triangle. |
| 2 | two_views | 865.4 |  | True | The two colors of the shapes are red and blue. |
| 2 | memory_set | 755.2 |  | True | The number on the card is 42. |
| 2 | memory_recall | 1114.2 |  | True | The number you showed me a moment ago was 42. |
