# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 8 | 504.8 | 517.1 | 564.0 | 585.5 | 381.8 | 607.0 |
| ttfab_vad_ms | 8 | 508.8 | 513.4 | 550.0 | 578.5 | 381.8 | 607.0 |
| barge_pause_ms | 1 | 1.2 | 1.2 | 1.2 | 1.2 | 1.2 | 1.2 |
| barge_pause_vad_ms | 1 | 1.2 | 1.2 | 1.2 | 1.2 | 1.2 | 1.2 |
| barge_in_ms | 1 | 34.2 | 34.2 | 34.2 | 34.2 | 34.2 | 34.2 |
| barge_in_vad_ms | 1 | 34.2 | 34.2 | 34.2 | 34.2 | 34.2 | 34.2 |
| barge_in_server_cancel_ms | 1 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 68.4 | 62.6 | 93.1 |
| eou_commit_ms | 220.6 | 220.8 | 221.3 |
| run_start_ms | 68.5 | 62.6 | 93.2 |
| vision_select_ms | 9.0 | 8.4 | 17.0 |
| llm_ttft_ms | 224.6 | 220.0 | 285.7 |
| first_phrase_ms | 461.3 | 463.8 | 529.6 |
| tts_ttfb_ms | 46.4 | 47.0 | 50.5 |
| ttfab_server_ms | 507.8 | 512.7 | 577.7 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.375** of turns
- Visual-verbal accuracy: **1.0** (n=7)
- Network RTT to server: p50 0.6 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 274, "keyframes": 29, "keyframe_ratio": 0.106, "compute_saving": 0.894, "retention": 0.927, "images_sent": 13, "naive_images": 143, "image_saving": 0.909, "image_kb_sent": 69.5, "avg_analyze_ms": 1.176, "fps_target": 1.5}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 499.3 |  | True | The number on the card is 7. |
| 1 | shape_color | 381.8 |  | True | The circle is red. |
| 1 | read_word | 545.5 |  | True | The word on the screen is BANANA. |
| 1 | scene_change | 525.6 |  | True | I'm showing you a triangle. |
| 1 | two_views | 607.0 |  | True | The two colors of the shapes are red and blue. |
| 1 | memory_set | 520.5 |  | True | The number on the card is 42. |
| 1 | memory_recall | 513.7 |  | True | The number you showed me a moment ago was 42. |
| 1 | barge_in | 445.4 | 34.2 |  | The image shows tw |
