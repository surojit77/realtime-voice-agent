# Benchmark (220)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": "220"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 862.7 | 828.7 | 1009.8 | 1076.2 | 687.5 | 1148.9 |
| ttfab_vad_ms | 14 | 858.0 | 828.7 | 1005.1 | 1076.2 | 687.5 | 1148.9 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 117.8 | 112.0 | 149.4 |
| eou_commit_ms | 249.0 | 220.4 | 361.0 |
| run_start_ms | 117.9 | 112.0 | 149.5 |
| vision_select_ms | 2.8 | 0.3 | 9.4 |
| llm_ttft_ms | 413.0 | 379.7 | 556.7 |
| first_phrase_ms | 722.2 | 692.0 | 939.5 |
| tts_ttfb_ms | 135.0 | 136.0 | 141.8 |
| ttfab_server_ms | 857.1 | 827.8 | 1075.3 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.6 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 379, "keyframes": 37, "keyframe_ratio": 0.098, "compute_saving": 0.902, "retention": 0.894, "images_sent": 16, "naive_images": 210, "image_saving": 0.924, "image_kb_sent": 71.6, "avg_analyze_ms": 1.251, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 930.3 |  | True | The number written on the card is 7. |
| 1 | shape_color | 698.0 |  | True | The circle is red. |
| 1 | read_word | 872.0 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 822.2 |  | True | I am showing you a triangle. |
| 1 | two_views | 867.2 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 792.0 |  | True | The number on the card is 42. |
| 1 | memory_recall | 1148.9 |  | True | You showed me the number 42. |
| 2 | number_card | 807.2 |  | True | The number on the card is 7. |
| 2 | shape_color | 687.5 |  | True | The circle is red. |
| 2 | read_word | 946.1 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 825.0 |  | True | You are showing me a triangle. |
| 2 | two_views | 1037.1 |  | True | The two colors of the shapes are red and blue. |
| 2 | memory_set | 811.5 |  | True | The number on the card is 42. |
| 2 | memory_recall | 832.4 |  | True | The number you showed me a moment ago was 42. |
