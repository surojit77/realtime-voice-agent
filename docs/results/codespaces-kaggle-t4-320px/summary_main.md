# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-4B-Instruct", "tts": "cartesia", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 8 | 913.9 | 867.2 | 1132.5 | 1158.8 | 586.1 | 1185.1 |
| ttfab_vad_ms | 8 | 905.8 | 867.2 | 1122.7 | 1137.6 | 586.1 | 1152.4 |
| barge_pause_ms | 1 | 0.9 | 0.9 | 0.9 | 0.9 | 0.9 | 0.9 |
| barge_pause_vad_ms | 1 | 0.9 | 0.9 | 0.9 | 0.9 | 0.9 | 0.9 |
| barge_in_ms | 1 | 33.6 | 33.6 | 33.6 | 33.6 | 33.6 | 33.6 |
| barge_in_vad_ms | 1 | 33.6 | 33.6 | 33.6 | 33.6 | 33.6 | 33.6 |
| barge_in_server_cancel_ms | 1 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 48.3 | 47.2 | 54.6 |
| eou_commit_ms | 220.2 | 220.3 | 220.4 |
| run_start_ms | 48.4 | 47.2 | 54.8 |
| vision_select_ms | 21.0 | 23.7 | 30.6 |
| llm_ttft_ms | 368.4 | 350.8 | 548.4 |
| first_phrase_ms | 762.8 | 732.8 | 989.1 |
| tts_ttfb_ms | 141.6 | 136.8 | 160.4 |
| ttfab_server_ms | 904.5 | 866.2 | 1135.6 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=7)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 304, "keyframes": 30, "keyframe_ratio": 0.099, "compute_saving": 0.901, "retention": 0.934, "images_sent": 16, "naive_images": 193, "image_saving": 0.917, "image_kb_sent": 92.7, "avg_analyze_ms": 1.408, "fps_target": 2.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 833.1 |  | True | The number written on the card is seven. |
| 1 | shape_color | 586.1 |  | True | The circle is red. |
| 1 | read_word | 1026.1 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 836.7 |  | True | You are showing a triangle. |
| 1 | two_views | 1185.1 |  | True | The shapes you showed had red and blue. |
| 1 | memory_set | 884.2 |  | True | The number on the card is forty-two. |
| 1 | memory_recall | 850.2 |  | True | You showed me the number forty-two. |
| 1 | barge_in | 1110.0 | 33.6 |  | I see a purple tri |
