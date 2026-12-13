# Benchmark (true)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": "true", "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 710.7 | 704.8 | 773.8 | 880.2 | 563.3 | 1050.2 |
| ttfab_vad_ms | 14 | 706.1 | 695.0 | 773.8 | 880.2 | 563.3 | 1050.2 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 68.7 | 68.2 | 103.5 |
| eou_commit_ms | 220.6 | 220.5 | 221.8 |
| run_start_ms | 64.3 | 65.6 | 103.6 |
| vision_select_ms | 6.7 | 0.4 | 19.3 |
| llm_ttft_ms | 414.9 | 377.0 | 585.7 |
| first_phrase_ms | 657.0 | 639.3 | 829.5 |
| tts_ttfb_ms | 48.2 | 47.6 | 56.9 |
| ttfab_server_ms | 705.3 | 693.4 | 879.4 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 379, "keyframes": 36, "keyframe_ratio": 0.095, "compute_saving": 0.905, "retention": 0.894, "images_sent": 24, "naive_images": 288, "image_saving": 0.917, "image_kb_sent": 101.3, "avg_analyze_ms": 1.138, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 788.6 |  | True | The number written on the card is 7. |
| 1 | shape_color | 563.3 |  | True | The circle is red. |
| 1 | read_word | 736.0 |  | True | The word on the screen is BANANA. |
| 1 | scene_change | 731.8 |  | True | You are showing me a triangle. |
| 1 | two_views | 653.2 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 739.1 |  | True | The number on the card is 42. |
| 1 | memory_recall | 693.1 |  | True | You showed me the number 42. |
| 2 | number_card | 716.5 |  | True | The number written on the card is 7. |
| 2 | shape_color | 565.8 |  | True | The circle is red. |
| 2 | read_word | 728.3 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 1050.2 |  | True | You are showing me a triangle. |
| 2 | two_views | 684.6 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 2 | memory_set | 663.2 |  | True | The number on the card is 42. |
| 2 | memory_recall | 636.5 |  | True | You showed me the number 42. |
