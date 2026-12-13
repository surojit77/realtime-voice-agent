# Benchmark (320)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220, "vision_max_side": "320"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 814.4 | 798.0 | 945.8 | 956.6 | 625.9 | 973.6 |
| ttfab_vad_ms | 14 | 809.7 | 798.0 | 933.8 | 953.1 | 625.9 | 973.6 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 122.4 | 115.8 | 153.0 |
| eou_commit_ms | 220.5 | 220.4 | 221.3 |
| run_start_ms | 122.5 | 115.8 | 153.1 |
| vision_select_ms | 3.6 | 0.3 | 11.5 |
| llm_ttft_ms | 394.4 | 382.4 | 487.5 |
| first_phrase_ms | 708.0 | 697.9 | 864.1 |
| tts_ttfb_ms | 100.7 | 98.1 | 122.2 |
| ttfab_server_ms | 808.7 | 797.2 | 952.1 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.6 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 378, "keyframes": 39, "keyframe_ratio": 0.103, "compute_saving": 0.897, "retention": 0.902, "images_sent": 16, "naive_images": 194, "image_saving": 0.918, "image_kb_sent": 78.5, "avg_analyze_ms": 1.173, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 771.1 |  | True | The number written on the card is 7. |
| 1 | shape_color | 625.9 |  | True | The circle is red. |
| 1 | read_word | 947.4 |  | True | The word on the screen is BANANA. |
| 1 | scene_change | 788.8 |  | True | I am showing you a triangle. |
| 1 | two_views | 973.6 |  | True | The two colors of the shapes are red and blue. |
| 1 | memory_set | 894.4 |  | True | The number on the card is 42. |
| 1 | memory_recall | 802.6 |  | True | The number you showed me a moment ago was 42. |
| 2 | number_card | 793.4 |  | True | The number written on the card is 7. |
| 2 | shape_color | 692.2 |  | True | The circle is red. |
| 2 | read_word | 859.5 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 804.6 |  | True | You are showing me a triangle. |
| 2 | two_views | 942.0 |  | True | The two colors of the shapes are red and blue. |
| 2 | memory_set | 780.5 |  | True | The number on the card is 42. |
| 2 | memory_recall | 725.4 |  | True | The number you showed me a moment ago was 42. |
