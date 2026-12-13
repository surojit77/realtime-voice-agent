# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "groq:qwen/qwen3.8-27b", "tts": "cartesia", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 12 | 773.8 | 749.0 | 915.0 | 990.9 | 601.5 | 1078.2 |
| ttfab_vad_ms | 12 | 768.5 | 732.9 | 915.0 | 976.5 | 601.5 | 1046.3 |
| barge_pause_ms | 2 | 0.9 | 0.9 | 0.9 | 0.9 | 0.9 | 0.9 |
| barge_pause_vad_ms | 2 | 0.9 | 0.9 | 0.9 | 0.9 | 0.9 | 0.9 |
| barge_in_ms | 2 | 33.2 | 33.2 | 33.4 | 33.4 | 33.1 | 33.4 |
| barge_in_vad_ms | 2 | 33.2 | 33.2 | 33.4 | 33.4 | 33.1 | 33.4 |
| barge_in_server_cancel_ms | 1 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 119.0 | 112.4 | 144.4 |
| eou_commit_ms | 220.6 | 220.4 | 222.1 |
| run_start_ms | 119.0 | 112.4 | 144.5 |
| vision_select_ms | 6.8 | 0.3 | 22.1 |
| llm_ttft_ms | 467.3 | 446.9 | 661.4 |
| first_phrase_ms | 624.6 | 583.9 | 832.7 |
| tts_ttfb_ms | 142.6 | 145.4 | 151.8 |
| ttfab_server_ms | 767.2 | 732.0 | 975.1 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=11)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 4083, "keyframes": 586, "keyframe_ratio": 0.144, "compute_saving": 0.856, "retention": 0.991, "images_sent": 28, "naive_images": 328, "image_saving": 0.915, "image_kb_sent": 149.7, "avg_analyze_ms": 1.113, "fps_target": 1.5}`

Errors:
- scene_change: provider rate limit
- scene_change: provider rate limit
- memory_recall: provider rate limit
- barge_in: provider rate limit

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 695.2 |  | True | The number written on the card is 7. |
| 1 | shape_color | 657.7 |  | True | The circle is red. |
| 1 | read_word | 760.4 |  | True | The word on the screen is "BANANA." |
| 1 | scene_change |  |  |  | provider rate limit |
| 1 | two_views | 875.8 |  | True | The shapes were red and blue. |
| 1 | memory_set | 784.3 |  | True | I remember the number 42. |
| 1 | memory_recall | 737.5 |  | True | 42. |
| 1 | barge_in | 694.4 | 33.1 |  | I see a purple tri |
| 2 | number_card | 601.5 |  | True | The number on the card is 7. |
| 2 | shape_color | 867.2 |  | True | The circle is red. |
| 2 | read_word | 1078.2 |  | True | The word on the screen is BANANA. |
| 2 | scene_change |  |  |  | provider rate limit |
| 2 | two_views | 614.3 |  | True | The shapes were red and blue. |
| 2 | memory_set | 919.4 |  | True | I remember the number 42. |
| 2 | memory_recall |  |  |  | provider rate limit |
| 2 | barge_in |  | 33.4 |  | provider rate limit |
