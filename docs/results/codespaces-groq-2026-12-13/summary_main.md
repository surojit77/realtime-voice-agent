# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "groq:qwen/qwen3.8-27b", "tts": "cartesia", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 15 | 862.8 | 871.5 | 1004.2 | 1058.5 | 696.6 | 1150.4 |
| ttfab_vad_ms | 15 | 858.6 | 871.5 | 1004.2 | 1049.0 | 696.6 | 1118.9 |
| barge_pause_ms | 2 | 0.8 | 0.8 | 1.0 | 1.0 | 0.7 | 1.0 |
| barge_pause_vad_ms | 2 | 0.8 | 0.8 | 1.0 | 1.0 | 0.7 | 1.0 |
| barge_in_ms | 2 | 33.4 | 33.4 | 34.1 | 34.2 | 32.6 | 34.3 |
| barge_in_vad_ms | 2 | 33.4 | 33.4 | 34.1 | 34.2 | 32.6 | 34.3 |
| barge_in_server_cancel_ms | 2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 117.8 | 112.2 | 144.9 |
| eou_commit_ms | 220.1 | 220.1 | 220.8 |
| run_start_ms | 117.9 | 112.3 | 145.0 |
| vision_select_ms | 3.8 | 0.3 | 9.1 |
| llm_ttft_ms | 550.7 | 533.5 | 776.2 |
| first_phrase_ms | 712.5 | 721.5 | 911.6 |
| tts_ttfb_ms | 145.0 | 145.5 | 158.0 |
| ttfab_server_ms | 857.5 | 870.3 | 1048.0 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=13)
- Network RTT to server: p50 0.4 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 1230, "keyframes": 155, "keyframe_ratio": 0.126, "compute_saving": 0.874, "retention": 0.966, "images_sent": 29, "naive_images": 320, "image_saving": 0.909, "image_kb_sent": 505.6, "avg_analyze_ms": 1.157, "fps_target": 1.5}`

Errors:
- number_card: provider rate limit

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 871.5 |  | True | The number written is 7. |
| 1 | shape_color | 733.9 |  | True | The circle is red. |
| 1 | read_word | 910.2 |  | True | Yes, the word on the screen is "BANANA." |
| 1 | scene_change | 761.8 |  | True | You are showing me a yellow triangle. |
| 1 | two_views | 761.7 |  | True | The shapes were red and blue. |
| 1 | memory_set | 915.1 |  | True | I see the number 42. |
| 1 | memory_recall | 981.9 |  | True | 42. |
| 1 | barge_in | 920.6 | 34.3 |  | I see a purple tri |
| 2 | number_card |  |  |  | provider rate limit |
| 2 | shape_color | 696.6 |  | True | The circle is red. |
| 2 | read_word | 1150.4 |  | True | Yes, the word on the screen is BANANA. |
| 2 | scene_change | 1019.1 |  | True | You are showing me a yellow triangle. |
| 2 | two_views | 709.2 |  | True | The shapes were red and blue. |
| 2 | memory_set | 863.9 |  | True | I see the number 42. |
| 2 | memory_recall | 757.7 |  | True | 42. |
| 2 | barge_in | 888.3 | 32.6 |  | I see a purple tri |
