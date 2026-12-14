# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": true, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 21 | 464.0 | 479.6 | 534.4 | 536.5 | 279.6 | 550.3 |
| ttfab_vad_ms | 21 | 477.6 | 477.7 | 503.0 | 504.2 | 367.5 | 517.9 |
| barge_pause_ms | 3 | 0.9 | 0.9 | 1.0 | 1.0 | 0.8 | 1.0 |
| barge_pause_vad_ms | 3 | 0.9 | 0.9 | 1.0 | 1.0 | 0.8 | 1.0 |
| barge_in_ms | 3 | 32.9 | 32.9 | 33.0 | 33.0 | 32.8 | 33.0 |
| barge_in_vad_ms | 3 | 32.9 | 32.9 | 33.0 | 33.0 | 32.8 | 33.0 |
| barge_in_server_cancel_ms | 6 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 113.8 | 113.8 | 119.8 |
| eou_commit_ms | 220.3 | 220.3 | 221.1 |
| run_start_ms | 107.3 | 113.7 | 120.0 |
| vision_select_ms | 4.8 | 0.5 | 14.9 |
| llm_ttft_ms | 112.2 | 112.4 | 132.4 |
| first_phrase_ms | 336.9 | 345.4 | 369.5 |
| tts_ttfb_ms | 131.5 | 132.1 | 137.1 |
| ttfab_server_ms | 468.4 | 476.6 | 503.2 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.619** of turns
- Visual-verbal accuracy: **0.857** (n=21)
- Network RTT to server: p50 0.4 ms
- Barge-in pauses during normal (uninterrupted) replies: 4
- Vision stats: `{"type": "vision_stats", "frames_in": 824, "keyframes": 87, "keyframe_ratio": 0.106, "compute_saving": 0.894, "retention": 0.933, "images_sent": 69, "naive_images": 801, "image_saving": 0.914, "image_kb_sent": 376.3, "avg_analyze_ms": 1.162, "fps_target": 2.0}`

Errors:
- scene_change: agent answered before the question ended (mid-utterance pause > EOU)
- scene_change: agent answered before the question ended (mid-utterance pause > EOU)
- scene_change: agent answered before the question ended (mid-utterance pause > EOU)

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 279.6 |  | True | The number on the card is 7. |
| 1 | shape_color | 477.1 |  | True | The circle is red. |
| 1 | read_word | 550.3 |  | True | The word on the screen is BANANA. |
| 1 | scene_change |  |  | False | agent answered before the question ended (mid-utterance pause > EOU) |
| 1 | two_views | 534.4 |  | True | The two colors of the shapes are red and blue. |
| 1 | memory_set | 481.9 |  | True | The number on the card is 42. |
| 1 | memory_recall | 477.3 |  | True | The number you showed me a moment ago is 42. |
| 1 | barge_in | 518.0 | 32.8 |  | The image shows tw |
| 2 | number_card | 279.6 |  | True | The number written on the card is 7. |
| 2 | shape_color | 479.6 |  | True | The circle is red. |
| 2 | read_word | 528.0 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change |  |  | False | T |
| 2 | two_views | 516.2 |  | True | The two colors of the shapes are red and blue. |
| 2 | memory_set | 367.5 |  | True | The number on the card is 42. |
| 2 | memory_recall | 477.7 |  | True | The number you showed me a moment ago is 42. |
| 2 | barge_in | 507.8 | 32.9 |  | The image shows tw |
| 3 | number_card | 304.4 |  | True | The number written on the card is 7. |
| 3 | shape_color | 467.2 |  | True | The circle is red. |
| 3 | read_word | 499.7 |  | True | The word on the screen is "BANANA". |
| 3 | scene_change |  |  | False | agent answered before the question ended (mid-utterance pause > EOU) |
| 3 | two_views | 522.8 |  | True | The two colors of the shapes are red and blue. |
| 3 | memory_set | 464.6 |  | True | The number on the card is 42. |
| 3 | memory_recall | 474.0 |  | True | The number you showed me a moment ago is 42. |
| 3 | barge_in | 536.5 | 33.0 |  | The image shows tw |
