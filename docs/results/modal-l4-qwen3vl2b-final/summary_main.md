# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": true, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 24 | 452.1 | 472.2 | 525.6 | 534.6 | 284.8 | 573.0 |
| ttfab_vad_ms | 24 | 464.1 | 476.8 | 501.4 | 535.9 | 368.3 | 577.6 |
| barge_pause_ms | 3 | 1.0 | 0.9 | 1.1 | 1.2 | 0.9 | 1.2 |
| barge_pause_vad_ms | 3 | 1.0 | 0.9 | 1.1 | 1.2 | 0.9 | 1.2 |
| barge_in_ms | 3 | 32.8 | 32.8 | 33.3 | 33.3 | 32.2 | 33.4 |
| barge_in_vad_ms | 3 | 32.8 | 32.8 | 33.3 | 33.3 | 32.2 | 33.4 |
| barge_in_server_cancel_ms | 3 | 0.2 | 0.2 | 0.2 | 0.2 | 0.1 | 0.2 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 113.0 | 112.6 | 117.4 |
| eou_commit_ms | 220.4 | 220.3 | 221.9 |
| run_start_ms | 96.3 | 111.2 | 117.6 |
| vision_select_ms | 10.0 | 8.6 | 32.2 |
| llm_ttft_ms | 113.6 | 111.3 | 136.6 |
| first_phrase_ms | 329.4 | 344.6 | 378.0 |
| tts_ttfb_ms | 133.8 | 129.7 | 138.9 |
| ttfab_server_ms | 463.2 | 476.0 | 535.0 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.667** of turns
- Visual-verbal accuracy: **1.0** (n=21)
- Network RTT to server: p50 0.4 ms
- Barge-in pauses during normal (uninterrupted) replies: 1
- Vision stats: `{"type": "vision_stats", "frames_in": 818, "keyframes": 83, "keyframe_ratio": 0.101, "compute_saving": 0.899, "retention": 0.927, "images_sent": 68, "naive_images": 759, "image_saving": 0.91, "image_kb_sent": 386.7, "avg_analyze_ms": 1.18, "fps_target": 1.5}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 284.8 |  | True | The number written on the card is 7. |
| 1 | shape_color | 484.1 |  | True | The circle is red. |
| 1 | read_word | 526.1 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 379.4 |  | True | You are showing me a triangle. |
| 1 | two_views | 515.9 |  | True | The two colors of the shapes are red and blue. |
| 1 | memory_set | 368.3 |  | True | The number on the card is 42. |
| 1 | memory_recall | 477.3 |  | True | The number you showed me a moment ago was 42. |
| 1 | barge_in | 501.6 | 33.4 |  | The image shows tw |
| 2 | number_card | 285.1 |  | True | The number written on the card is 7. |
| 2 | shape_color | 462.3 |  | True | The circle is red. |
| 2 | read_word | 505.8 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 385.8 |  | True | You are showing me a triangle. |
| 2 | two_views | 573.0 |  | True | The two colors of the shapes are red and blue. |
| 2 | memory_set | 466.0 |  | True | The number on the card is 42. |
| 2 | memory_recall | 462.8 |  | True | The number you showed me a moment ago was 42. |
| 2 | barge_in | 524.3 | 32.8 |  | The image shows tw |
| 3 | number_card | 385.1 |  | True | The number written on the card is 7. |
| 3 | shape_color | 467.9 |  | True | The circle is red. |
| 3 | read_word | 403.4 |  | True | The word on the screen is "BANANA". |
| 3 | scene_change | 381.4 |  | True | You are showing me a triangle. |
| 3 | two_views | 518.2 |  | True | The two colors of the shapes are red and blue. |
| 3 | memory_set | 476.5 |  | True | The number on the card is 42. |
| 3 | memory_recall | 479.7 |  | True | You showed me the number 42. |
| 3 | barge_in | 536.1 | 32.2 |  | The image shows tw |
