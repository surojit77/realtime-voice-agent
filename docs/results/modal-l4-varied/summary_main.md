# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": true, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 40 | 308.3 | 300.0 | 350.0 | 378.9 | 159.1 | 444.5 |
| ttfab_vad_ms | 40 | 309.1 | 301.9 | 347.3 | 355.5 | 272.2 | 380.8 |
| barge_in_server_cancel_ms | 8 | 0.2 | 0.2 | 0.2 | 0.3 | 0.1 | 0.3 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 66.1 | 61.6 | 96.1 |
| eou_commit_ms | 220.4 | 220.4 | 221.4 |
| run_start_ms | 57.6 | 56.2 | 89.0 |
| vision_select_ms | 9.5 | 4.1 | 29.7 |
| llm_ttft_ms | 129.6 | 125.1 | 170.4 |
| first_phrase_ms | 257.9 | 251.3 | 302.0 |
| tts_ttfb_ms | 49.2 | 48.4 | 57.7 |
| ttfab_server_ms | 307.1 | 301.3 | 352.9 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **1.0** of turns
- Visual-verbal accuracy: **0.792** (n=48)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 10
- Vision stats: `{"type": "vision_stats", "frames_in": 1058, "keyframes": 112, "keyframe_ratio": 0.106, "compute_saving": 0.894, "retention": 0.916, "images_sent": 84, "naive_images": 708, "image_saving": 0.881, "image_kb_sent": 341.0, "avg_analyze_ms": 1.148, "fps_target": 1.5}`

Errors:
- v_top_shape: agent answered before the question ended (mid-utterance pause > EOU)
- v_bigger: agent answered before the question ended (mid-utterance pause > EOU)
- v_read_small: agent answered before the question ended (mid-utterance pause > EOU)
- v_top_shape: agent answered before the question ended (mid-utterance pause > EOU)
- v_bigger: agent answered before the question ended (mid-utterance pause > EOU)
- v_read_small: agent answered before the question ended (mid-utterance pause > EOU)
- v_mem_color_recall: agent answered before the question ended (mid-utterance pause > EOU)
- v_order: agent answered before the question ended (mid-utterance pause > EOU)

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | v_count_circles | 356.2 |  | True | I can see three circles. |
| 1 | v_count_squares | 335.4 |  | True | There are two squares. |
| 1 | v_count_mixed | 288.9 |  | True | I see one triangle. |
| 1 | v_left_color | 280.7 |  | True | The shape on the left is red. |
| 1 | v_which_side | 286.6 |  | True | The triangle is on the right side of the picture. |
| 1 | v_top_shape |  |  | False | I |
| 1 | v_bigger |  |  | False | T |
| 1 | v_yesno_no | 444.5 |  | True | No, there is no triangle in the picture. |
| 1 | v_yesno_yes | 286.3 |  | True | Yes, the square is blue. |
| 1 | v_read_sign | 272.3 |  | True | The sign says "OPEN 24 HOURS". |
| 1 | v_read_digits | 319.9 |  | True | The number on the card is 305. |
| 1 | v_read_small |  |  | False | agent answered before the question ended (mid-utterance pause > EOU) |
| 1 | v_read_long | 276.5 |  | True | The word written is "WATERMELON". |
| 1 | v_text_color | 304.3 |  | True | The letters are green. |
| 1 | v_dim | 159.1 |  | True | You are holding up a triangle. |
| 1 | v_low_contrast | 332.0 |  | True | A circle is in front of the camera. |
| 1 | v_noisy | 248.2 |  | True | The shape is purple. |
| 1 | v_dark_bg | 285.9 |  | True | The circle is yellow. |
| 1 | v_capital | 292.7 |  | True | The capital of France is Paris. |
| 1 | v_math | 289.8 |  | True | Seven plus five is twelve. |
| 1 | v_mem_color_set | 337.7 |  | True | The card is green. |
| 1 | v_mem_color_recall | 349.3 |  | True | The card was green. |
| 1 | v_color_change | 311.5 |  | False | The shape is red. |
| 1 | v_order | 302.0 |  | False | You showed me a red circle first. After that, you showed me the same red circle again. |
| 2 | v_count_circles | 272.7 |  | True | I can see three circles. |
| 2 | v_count_squares | 347.1 |  | True | There are two squares. |
| 2 | v_count_mixed | 296.8 |  | True | I see one triangle. |
| 2 | v_left_color | 329.1 |  | True | The shape on the left is red. |
| 2 | v_which_side | 301.8 |  | True | The triangle is on the right side of the picture. |
| 2 | v_top_shape |  |  | False | I |
| 2 | v_bigger |  |  | False | T |
| 2 | v_yesno_no | 378.5 |  | True | No, there is no triangle in the picture. |
| 2 | v_yesno_yes | 291.5 |  | True | Yes, the square is blue. |
| 2 | v_read_sign | 272.2 |  | True | Yes, the sign says "OPEN 24 HOURS". |
| 2 | v_read_digits | 386.9 |  | True | The number on the card is 305. |
| 2 | v_read_small |  |  | False | Y |
| 2 | v_read_long | 280.0 |  | True | The word written is "WATERMELON". |
| 2 | v_text_color | 292.3 |  | True | The letters are green. |
| 2 | v_dim | 285.6 |  | True | You are holding up a triangle. |
| 2 | v_low_contrast | 288.3 |  | True | A circle is in front of the camera. |
| 2 | v_noisy | 298.1 |  | True | The shape is purple. |
| 2 | v_dark_bg | 322.3 |  | True | The circle is yellow. |
| 2 | v_capital | 319.7 |  | True | The capital of France is Paris. |
| 2 | v_math | 344.0 |  | True | Seven plus five is twelve. |
| 2 | v_mem_color_set | 340.1 |  | True | The card is green. |
| 2 | v_mem_color_recall |  |  | False | T |
| 2 | v_color_change | 326.2 |  | True | The shape is blue. |
| 2 | v_order |  |  | False | agent answered before the question ended (mid-utterance pause > EOU) |
