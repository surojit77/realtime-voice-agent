# Benchmark (false)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": "false", "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 873.3 | 846.6 | 974.4 | 1065.1 | 676.7 | 1211.2 |
| ttfab_vad_ms | 14 | 868.8 | 846.6 | 965.3 | 1065.1 | 676.7 | 1211.2 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 125.6 | 117.3 | 156.5 |
| eou_commit_ms | 220.5 | 220.4 | 221.3 |
| run_start_ms | 125.6 | 117.4 | 156.5 |
| vision_select_ms | 3.4 | 0.3 | 10.1 |
| llm_ttft_ms | 420.2 | 411.0 | 567.0 |
| first_phrase_ms | 734.8 | 710.3 | 928.4 |
| tts_ttfb_ms | 133.1 | 132.8 | 140.8 |
| ttfab_server_ms | 868.0 | 845.6 | 1064.3 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 376, "keyframes": 36, "keyframe_ratio": 0.096, "compute_saving": 0.904, "retention": 0.891, "images_sent": 16, "naive_images": 194, "image_saving": 0.918, "image_kb_sent": 78.4, "avg_analyze_ms": 1.136, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 811.2 |  | True | The number on the card is 7. |
| 1 | shape_color | 731.9 |  | True | The circle is red. |
| 1 | read_word | 833.7 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 828.7 |  | True | I am showing you a triangle. |
| 1 | two_views | 859.6 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 875.1 |  | True | The number on the card is 42. |
| 1 | memory_recall | 986.5 |  | True | You showed me the number 42. |
| 2 | number_card | 912.6 |  | True | The number written on the card is 7. |
| 2 | shape_color | 676.7 |  | True | The circle is red. |
| 2 | read_word | 946.1 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 819.1 |  | True | You are showing me a triangle. |
| 2 | two_views | 899.8 |  | True | The two colors of the shapes are red and blue. |
| 2 | memory_set | 833.7 |  | True | The number on the card is 42. |
| 2 | memory_recall | 1211.2 |  | True | You showed me the number 42. |
