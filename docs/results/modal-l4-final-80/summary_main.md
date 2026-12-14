# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": true, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 80 | 413.4 | 418.2 | 477.9 | 491.0 | 213.2 | 556.3 |
| ttfab_vad_ms | 80 | 425.5 | 424.2 | 468.5 | 486.1 | 354.0 | 554.5 |
| barge_pause_ms | 10 | 1.3 | 1.0 | 1.8 | 2.4 | 0.7 | 2.9 |
| barge_pause_vad_ms | 10 | 1.3 | 1.0 | 1.8 | 2.4 | 0.7 | 2.9 |
| barge_in_ms | 10 | 33.4 | 33.6 | 34.0 | 34.2 | 31.5 | 34.4 |
| barge_in_vad_ms | 10 | 33.4 | 33.6 | 34.0 | 34.2 | 31.5 | 34.4 |
| barge_in_server_cancel_ms | 10 | 0.2 | 0.2 | 0.2 | 0.2 | 0.1 | 0.2 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 70.3 | 69.4 | 75.5 |
| eou_commit_ms | 220.4 | 220.4 | 221.2 |
| run_start_ms | 63.1 | 69.4 | 74.7 |
| vision_select_ms | 11.7 | 8.6 | 37.0 |
| llm_ttft_ms | 178.7 | 172.2 | 222.3 |
| first_phrase_ms | 324.5 | 321.5 | 370.4 |
| tts_ttfb_ms | 100.0 | 98.7 | 120.2 |
| ttfab_server_ms | 424.5 | 423.2 | 485.2 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.975** of turns
- Visual-verbal accuracy: **1.0** (n=70)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 2814, "keyframes": 275, "keyframe_ratio": 0.098, "compute_saving": 0.902, "retention": 0.931, "images_sent": 206, "naive_images": 2446, "image_saving": 0.916, "image_kb_sent": 1114.5, "avg_analyze_ms": 1.196, "fps_target": 2.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 283.4 |  | True | The number written on the card is 7. |
| 1 | shape_color | 412.0 |  | True | The circle is red. |
| 1 | read_word | 477.4 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 411.4 |  | True | I am showing you a triangle. |
| 1 | two_views | 489.9 |  | True | The two colors of the shapes are red and blue. |
| 1 | memory_set | 426.7 |  | True | The number on the card is 42. |
| 1 | memory_recall | 422.9 |  | True | The number you showed me a moment ago was 42. |
| 1 | barge_in | 521.0 | 33.1 |  | The image shows tw |
| 2 | number_card | 294.1 |  | True | The number written on the card is 7. |
| 2 | shape_color | 367.7 |  | True | The circle is red. |
| 2 | read_word | 494.3 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 361.1 |  | True | You are showing me a triangle. |
| 2 | two_views | 397.2 |  | True | The two colors of the shapes are red and blue. |
| 2 | memory_set | 453.6 |  | True | The number on the card is 42. |
| 2 | memory_recall | 434.5 |  | True | You showed me the number 42. |
| 2 | barge_in | 471.0 | 33.9 |  | The image shows tw |
| 3 | number_card | 361.9 |  | True | The number on the card is 7. |
| 3 | shape_color | 412.7 |  | True | The circle is red. |
| 3 | read_word | 438.7 |  | True | The word on the screen is "BANANA". |
| 3 | scene_change | 395.5 |  | True | You are showing me a triangle. |
| 3 | two_views | 556.3 |  | True | The two colors of the shapes are red and blue. |
| 3 | memory_set | 461.4 |  | True | The number on the card is 42. |
| 3 | memory_recall | 464.8 |  | True | You showed me the number 42. |
| 3 | barge_in | 490.8 | 33.2 |  | The image shows tw |
| 4 | number_card | 289.4 |  | True | The number on the card is 7. |
| 4 | shape_color | 389.2 |  | True | The circle is red. |
| 4 | read_word | 405.3 |  | True | The word on the screen is "BANANA". |
| 4 | scene_change | 396.9 |  | True | You are showing me a triangle. |
| 4 | two_views | 489.4 |  | True | The two colors of the shapes are red and blue. |
| 4 | memory_set | 390.8 |  | True | The number on the card is 42. |
| 4 | memory_recall | 424.3 |  | True | You showed me the number 42. |
| 4 | barge_in | 470.4 | 31.5 |  | The image shows tw |
| 5 | number_card | 232.4 |  | True | The number written on the card is 7. |
| 5 | shape_color | 400.3 |  | True | The circle is red. |
| 5 | read_word | 415.0 |  | True | The word on the screen is "BANANA". |
| 5 | scene_change | 384.6 |  | True | You are showing me a triangle. |
| 5 | two_views | 482.3 |  | True | The two colors of the shapes are red and blue. |
| 5 | memory_set | 402.0 |  | True | The number on the card is 42. |
| 5 | memory_recall | 471.8 |  | True | The number you showed me a moment ago was 42. |
| 5 | barge_in | 450.8 | 34.4 |  | The image shows tw |
| 6 | number_card | 244.0 |  | True | The number written on the card is 7. |
| 6 | shape_color | 401.0 |  | True | The circle is red. |
| 6 | read_word | 458.6 |  | True | The word on the screen is "BANANA". |
| 6 | scene_change | 366.3 |  | True | You are showing me a triangle. |
| 6 | two_views | 465.8 |  | True | The two colors of the shapes are red and blue. |
| 6 | memory_set | 459.9 |  | True | The number on the card is 42. |
| 6 | memory_recall | 379.2 |  | True | You showed me the number 42. |
| 6 | barge_in | 467.3 | 33.4 |  | The image shows tw |
| 7 | number_card | 298.6 |  | True | The number written on the card is 7. |
| 7 | shape_color | 414.1 |  | True | The circle is red. |
| 7 | read_word | 435.4 |  | True | The word on the screen is "BANANA". |
| 7 | scene_change | 400.9 |  | True | I am showing you a triangle. |
| 7 | two_views | 458.8 |  | True | The two colors of the shapes are red and blue. |
| 7 | memory_set | 354.0 |  | True | The number on the card is 42. |
| 7 | memory_recall | 419.1 |  | True | The number you showed me a moment ago was 42. |
| 7 | barge_in | 456.4 | 34.0 |  | The image shows tw |
| 8 | number_card | 213.2 |  | True | The number written on the card is 7. |
| 8 | shape_color | 414.1 |  | True | The circle is red. |
| 8 | read_word | 459.0 |  | True | The word on the screen is "BANANA". |
| 8 | scene_change | 391.6 |  | True | I am showing you a triangle. |
| 8 | two_views | 465.0 |  | True | The two colors of the shapes are red and blue. |
| 8 | memory_set | 421.2 |  | True | The number on the card is 42. |
| 8 | memory_recall | 410.2 |  | True | The number you showed me a moment ago was 42. |
| 8 | barge_in | 445.2 | 33.0 |  | The image shows tw |
| 9 | number_card | 252.1 |  | True | The number written on the card is 7. |
| 9 | shape_color | 391.2 |  | True | The circle is red. |
| 9 | read_word | 466.1 |  | True | The word on the screen is "BANANA". |
| 9 | scene_change | 395.7 |  | True | You are showing me a triangle. |
| 9 | two_views | 456.4 |  | True | The two colors of the shapes are red and blue. |
| 9 | memory_set | 407.4 |  | True | The number on the card is 42. |
| 9 | memory_recall | 397.4 |  | True | The number you showed me a moment ago is 42. |
| 9 | barge_in | 498.5 | 34.0 |  | The image shows tw |
| 10 | number_card | 253.6 |  | True | The number written on the card is 7. |
| 10 | shape_color | 417.2 |  | True | The circle is red. |
| 10 | read_word | 397.2 |  | True | The word on the screen is "BANANA". |
| 10 | scene_change | 425.9 |  | True | You are showing me a triangle. |
| 10 | two_views | 455.2 |  | True | The two colors of the shapes are red and blue. |
| 10 | memory_set | 468.1 |  | True | The number on the card is 42. |
| 10 | memory_recall | 437.7 |  | True | The number you showed me a moment ago was 42. |
| 10 | barge_in | 460.7 | 33.8 |  | The image shows tw |
