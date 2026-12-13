# Benchmark (false)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220, "vision_views_by_question": "false"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 731.6 | 708.3 | 852.2 | 899.6 | 568.8 | 938.5 |
| ttfab_vad_ms | 14 | 727.1 | 694.8 | 852.2 | 899.6 | 568.8 | 938.5 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 64.1 | 55.6 | 95.6 |
| eou_commit_ms | 220.5 | 220.4 | 220.9 |
| run_start_ms | 64.1 | 55.6 | 95.7 |
| vision_select_ms | 5.8 | 4.6 | 13.2 |
| llm_ttft_ms | 421.3 | 390.5 | 596.5 |
| first_phrase_ms | 677.8 | 649.0 | 845.8 |
| tts_ttfb_ms | 48.4 | 48.4 | 53.6 |
| ttfab_server_ms | 726.2 | 693.8 | 898.5 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 368, "keyframes": 37, "keyframe_ratio": 0.101, "compute_saving": 0.899, "retention": 0.889, "images_sent": 16, "naive_images": 204, "image_saving": 0.922, "image_kb_sent": 71.3, "avg_analyze_ms": 1.121, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 878.6 |  | True | The number written on the card is 7. |
| 1 | shape_color | 938.5 |  | True | The circle is red. |
| 1 | read_word | 783.3 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 651.8 |  | True | I am showing you a triangle. |
| 1 | two_views | 693.2 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 660.6 |  | True | The number on the card is 42. |
| 1 | memory_recall | 665.5 |  | True | You showed me the number 42. |
| 2 | number_card | 788.7 |  | True | The number written on the card is 7. |
| 2 | shape_color | 568.8 |  | True | The circle is red. |
| 2 | read_word | 720.3 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 675.5 |  | True | You are showing me a triangle. |
| 2 | two_views | 730.2 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 2 | memory_set | 790.6 |  | True | The number on the card is 42. |
| 2 | memory_recall | 696.4 |  | True | You showed me the number 42. |
