# Benchmark (false)

Config: `{"asr": "deepgram", "llm": "groq:qwen/qwen3.8-27b", "tts": "cartesia", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220, "vision_views_by_question": "false"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 12 | 938.9 | 800.7 | 1484.6 | 1573.3 | 634.1 | 1633.4 |
| ttfab_vad_ms | 12 | 933.6 | 794.0 | 1456.4 | 1556.1 | 601.8 | 1633.4 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 58.8 | 54.9 | 85.6 |
| eou_commit_ms | 220.2 | 220.2 | 220.7 |
| run_start_ms | 58.8 | 55.0 | 85.6 |
| vision_select_ms | 7.9 | 7.6 | 20.2 |
| llm_ttft_ms | 688.4 | 552.0 | 1287.8 |
| first_phrase_ms | 787.2 | 654.2 | 1403.6 |
| tts_ttfb_ms | 145.4 | 146.4 | 158.2 |
| ttfab_server_ms | 932.7 | 793.0 | 1555.1 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=12)
- Network RTT to server: p50 0.4 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 1017, "keyframes": 134, "keyframe_ratio": 0.132, "compute_saving": 0.868, "retention": 0.959, "images_sent": 20, "naive_images": 256, "image_saving": 0.922, "image_kb_sent": 84.4, "avg_analyze_ms": 1.049, "fps_target": 1.0}`

Errors:
- scene_change: provider rate limit
- scene_change: provider rate limit

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 688.1 |  | True | The number on the card is 7. |
| 1 | shape_color | 1092.1 |  | True | The circle is red. |
| 1 | read_word | 1524.1 |  | True | Yes, the word on the screen is BANANA. |
| 1 | scene_change |  |  |  | provider rate limit |
| 1 | two_views | 634.1 |  | True | The shapes were red and blue. |
| 1 | memory_set | 1129.1 |  | True | I remember the number 42. |
| 1 | memory_recall | 819.1 |  | True | 42. |
| 2 | number_card | 713.1 |  | True | The number on the card is 7. |
| 2 | shape_color | 782.2 |  | True | The circle is red. |
| 2 | read_word | 838.0 |  | True | The word on the screen is BANANA. |
| 2 | scene_change |  |  |  | provider rate limit |
| 2 | two_views | 692.7 |  | True | The shapes were red and blue. |
| 2 | memory_set | 1633.4 |  | True | I have remembered the number 42. |
| 2 | memory_recall | 721.1 |  | True | You showed me the number 42. |
