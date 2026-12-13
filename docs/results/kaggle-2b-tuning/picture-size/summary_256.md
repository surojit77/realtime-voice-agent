# Benchmark (256)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220, "vision_max_side": "256"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 750.1 | 764.2 | 851.1 | 925.5 | 537.2 | 1035.3 |
| ttfab_vad_ms | 14 | 745.3 | 764.2 | 845.1 | 925.5 | 537.2 | 1035.3 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 63.9 | 57.8 | 92.9 |
| eou_commit_ms | 220.4 | 220.7 | 221.2 |
| run_start_ms | 64.0 | 57.8 | 93.0 |
| vision_select_ms | 12.7 | 8.6 | 48.0 |
| llm_ttft_ms | 411.5 | 372.0 | 568.9 |
| first_phrase_ms | 695.5 | 714.3 | 864.8 |
| tts_ttfb_ms | 48.9 | 48.4 | 58.9 |
| ttfab_server_ms | 744.4 | 763.2 | 924.4 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 368, "keyframes": 36, "keyframe_ratio": 0.098, "compute_saving": 0.902, "retention": 0.902, "images_sent": 16, "naive_images": 200, "image_saving": 0.92, "image_kb_sent": 71.6, "avg_analyze_ms": 1.322, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 782.5 |  | True | The number written on the card is 7. |
| 1 | shape_color | 537.2 |  | True | The circle is red. |
| 1 | read_word | 815.3 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 693.4 |  | True | You are showing me a triangle. |
| 1 | two_views | 866.4 |  | True | The two colors of the shapes are red and blue. |
| 1 | memory_set | 750.6 |  | True | The number on the card is 42. |
| 1 | memory_recall | 678.6 |  | True | You showed me the number 42. |
| 2 | number_card | 690.2 |  | True | The number on the card is 7. |
| 2 | shape_color | 558.8 |  | True | The circle is red. |
| 2 | read_word | 815.1 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 704.6 |  | True | You are showing me a triangle. |
| 2 | two_views | 777.7 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 2 | memory_set | 795.3 |  | True | The number on the card is 42. |
| 2 | memory_recall | 1035.3 |  | True | You showed me the number 42. |
