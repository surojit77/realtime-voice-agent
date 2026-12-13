# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-4B-Instruct", "tts": "cartesia", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 8 | 1029.9 | 1049.2 | 1184.2 | 1244.0 | 652.6 | 1303.9 |
| ttfab_vad_ms | 8 | 1021.9 | 1033.1 | 1162.0 | 1233.0 | 652.6 | 1303.9 |
| barge_pause_ms | 1 | 2.5 | 2.5 | 2.5 | 2.5 | 2.5 | 2.5 |
| barge_pause_vad_ms | 1 | 2.5 | 2.5 | 2.5 | 2.5 | 2.5 | 2.5 |
| barge_in_ms | 1 | 33.1 | 33.1 | 33.1 | 33.1 | 33.1 | 33.1 |
| barge_in_vad_ms | 1 | 33.1 | 33.1 | 33.1 | 33.1 | 33.1 | 33.1 |
| barge_in_server_cancel_ms | 1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 112.8 | 112.2 | 118.9 |
| eou_commit_ms | 220.6 | 220.3 | 221.3 |
| run_start_ms | 112.8 | 112.4 | 119.0 |
| vision_select_ms | 5.3 | 4.5 | 12.2 |
| llm_ttft_ms | 414.9 | 401.8 | 552.0 |
| first_phrase_ms | 880.5 | 887.0 | 1087.2 |
| tts_ttfb_ms | 140.3 | 138.9 | 150.0 |
| ttfab_server_ms | 1020.8 | 1031.9 | 1231.9 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=7)
- Network RTT to server: p50 0.4 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 302, "keyframes": 30, "keyframe_ratio": 0.099, "compute_saving": 0.901, "retention": 0.934, "images_sent": 16, "naive_images": 194, "image_saving": 0.918, "image_kb_sent": 149.1, "avg_analyze_ms": 1.242, "fps_target": 1.5}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 990.6 |  | True | The number written on the card is seven. |
| 1 | shape_color | 652.6 |  | True | The circle is red. |
| 1 | read_word | 1041.8 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 1056.7 |  | True | You are showing a triangle right now. |
| 1 | two_views | 1132.9 |  | True | The two colors were red and blue. |
| 1 | memory_set | 986.7 |  | True | The number on the card is forty-two. |
| 1 | memory_recall | 1074.3 |  | True | You showed me the number forty-two a moment ago. |
| 1 | barge_in | 1303.9 | 33.1 |  | I see a purple tri |
