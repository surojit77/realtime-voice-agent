# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": true, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 16 | 871.7 | 860.4 | 1003.7 | 1101.0 | 665.2 | 1159.9 |
| ttfab_vad_ms | 16 | 875.7 | 851.4 | 1009.3 | 1117.2 | 665.2 | 1224.9 |
| barge_pause_ms | 2 | 1.2 | 1.2 | 1.3 | 1.4 | 0.9 | 1.4 |
| barge_pause_vad_ms | 2 | 1.2 | 1.2 | 1.3 | 1.4 | 0.9 | 1.4 |
| barge_in_ms | 2 | 32.4 | 32.4 | 32.7 | 32.7 | 32.2 | 32.7 |
| barge_in_vad_ms | 2 | 32.4 | 32.4 | 32.7 | 32.7 | 32.2 | 32.7 |
| barge_in_server_cancel_ms | 2 | 0.2 | 0.2 | 0.3 | 0.3 | 0.1 | 0.3 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 80.4 | 71.8 | 112.9 |
| eou_commit_ms | 220.8 | 220.6 | 222.7 |
| run_start_ms | 71.1 | 69.9 | 113.1 |
| vision_select_ms | 10.3 | 8.6 | 33.8 |
| llm_ttft_ms | 429.7 | 399.0 | 566.8 |
| first_phrase_ms | 739.3 | 715.8 | 979.6 |
| tts_ttfb_ms | 135.6 | 136.8 | 143.7 |
| ttfab_server_ms | 874.9 | 850.6 | 1116.3 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 574, "keyframes": 58, "keyframe_ratio": 0.101, "compute_saving": 0.899, "retention": 0.939, "images_sent": 41, "naive_images": 497, "image_saving": 0.918, "image_kb_sent": 234.1, "avg_analyze_ms": 1.207, "fps_target": 2.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 833.8 |  | True | The number on the card is 7. |
| 1 | shape_color | 1081.3 |  | True | The circle is red. |
| 1 | read_word | 879.8 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 753.9 |  | True | You are showing me a triangle. |
| 1 | two_views | 926.1 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 777.4 |  | True | The number on the card is 42. |
| 1 | memory_recall | 847.7 |  | True | You showed me the number 42. |
| 1 | barge_in | 874.4 | 32.2 |  | The image shows tw |
| 2 | number_card | 880.5 |  | True | The number written on the card is 7. |
| 2 | shape_color | 665.2 |  | True | The circle is red. |
| 2 | read_word | 814.3 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 887.6 |  | True | You are showing me a triangle. |
| 2 | two_views | 866.1 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 2 | memory_set | 854.7 |  | True | The number on the card is 42. |
| 2 | memory_recall | 844.2 |  | True | You showed me the number 42. |
| 2 | barge_in | 1159.9 | 32.7 |  | The image shows tw |
