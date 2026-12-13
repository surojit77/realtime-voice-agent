# Benchmark (160)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": "160"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 802.4 | 799.6 | 888.0 | 974.3 | 623.1 | 1120.4 |
| ttfab_vad_ms | 14 | 797.8 | 799.6 | 868.2 | 957.6 | 623.1 | 1120.4 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 118.3 | 113.0 | 142.1 |
| eou_commit_ms | 160.5 | 160.6 | 161.2 |
| run_start_ms | 118.3 | 113.0 | 142.2 |
| vision_select_ms | 2.7 | 0.2 | 9.4 |
| llm_ttft_ms | 398.2 | 363.2 | 531.6 |
| first_phrase_ms | 696.6 | 689.4 | 855.7 |
| tts_ttfb_ms | 100.3 | 99.7 | 122.8 |
| ttfab_server_ms | 796.9 | 798.8 | 956.6 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 375, "keyframes": 37, "keyframe_ratio": 0.099, "compute_saving": 0.901, "retention": 0.896, "images_sent": 16, "naive_images": 190, "image_saving": 0.916, "image_kb_sent": 71.5, "avg_analyze_ms": 1.187, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 796.2 |  | True | The number written on the card is 7. |
| 1 | shape_color | 623.1 |  | True | The circle is red. |
| 1 | read_word | 852.1 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 803.1 |  | True | You are showing me a triangle. |
| 1 | two_views | 801.5 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 1120.4 |  | True | The number on the card is 42. |
| 1 | memory_recall | 869.9 |  | True | You showed me the number 42. |
| 2 | number_card | 738.5 |  | True | The number written on the card is 7. |
| 2 | shape_color | 652.5 |  | True | The circle is red. |
| 2 | read_word | 895.7 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 806.2 |  | True | You are showing me a triangle. |
| 2 | two_views | 797.8 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 2 | memory_set | 731.4 |  | True | The number on the card is 42. |
| 2 | memory_recall | 744.6 |  | True | You showed me the number 42. |
