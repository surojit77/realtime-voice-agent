# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": true, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 48 | 456.5 | 450.0 | 530.5 | 543.2 | 357.6 | 598.6 |
| ttfab_vad_ms | 48 | 456.5 | 447.9 | 517.7 | 533.4 | 390.8 | 551.8 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 68.8 | 65.2 | 96.1 |
| eou_commit_ms | 220.3 | 220.2 | 221.2 |
| run_start_ms | 64.4 | 64.6 | 95.6 |
| vision_select_ms | 10.2 | 5.0 | 32.4 |
| llm_ttft_ms | 166.3 | 165.5 | 198.2 |
| first_phrase_ms | 325.6 | 316.4 | 407.3 |
| tts_ttfb_ms | 130.1 | 129.6 | 138.5 |
| ttfab_server_ms | 455.7 | 445.8 | 532.1 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.75** of turns
- Visual-verbal accuracy: **1.0** (n=48)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 1181, "keyframes": 124, "keyframe_ratio": 0.105, "compute_saving": 0.895, "retention": 0.925, "images_sent": 91, "naive_images": 956, "image_saving": 0.905, "image_kb_sent": 350.8, "avg_analyze_ms": 1.138, "fps_target": 1.5}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | v_count_circles | 529.7 |  | True | I can see three circles. |
| 1 | v_count_squares | 462.0 |  | True | There are two squares. |
| 1 | v_count_mixed | 425.0 |  | True | I see one triangle. |
| 1 | v_left_color | 545.7 |  | True | The shape on the left is red. |
| 1 | v_which_side | 509.2 |  | True | The triangle is on the right side of the picture. |
| 1 | v_top_shape | 532.5 |  | True | The top shape is a square. |
| 1 | v_bigger | 453.3 |  | True | The blue circle is bigger. |
| 1 | v_yesno_no | 477.9 |  | True | No, there is no triangle in the picture. |
| 1 | v_yesno_yes | 430.4 |  | True | Yes, the square is blue. |
| 1 | v_read_sign | 488.0 |  | True | The sign says "OPEN 24 HOURS". |
| 1 | v_read_digits | 469.4 |  | True | The number on the card is 305. |
| 1 | v_read_small | 441.3 |  | True | Yes, the word on the sign is "EXIT". |
| 1 | v_read_long | 394.4 |  | True | The word written here is "WATERMELON". |
| 1 | v_text_color | 390.8 |  | True | The letters are green. |
| 1 | v_dim | 426.4 |  | True | You are holding up a triangle. |
| 1 | v_low_contrast | 436.6 |  | True | There is a circle in front of the camera. |
| 1 | v_noisy | 368.9 |  | True | The shape is purple. |
| 1 | v_dark_bg | 512.8 |  | True | The circle is yellow. |
| 1 | v_capital | 421.8 |  | True | The capital of France is Paris. |
| 1 | v_math | 488.3 |  | True | Seven plus five is twelve. |
| 1 | v_mem_color_set | 408.9 |  | True | The card is green. |
| 1 | v_mem_color_recall | 528.0 |  | True | The card was green. |
| 1 | v_color_change | 446.6 |  | True | The shape is blue. |
| 1 | v_order | 407.8 |  | True | You showed me a red circle first. After that, you showed me a blue square. |
| 2 | v_count_circles | 412.7 |  | True | I can see three circles. |
| 2 | v_count_squares | 465.2 |  | True | There are two squares. |
| 2 | v_count_mixed | 394.1 |  | True | I see one triangle. |
| 2 | v_left_color | 460.3 |  | True | The shape on the left is red. |
| 2 | v_which_side | 398.2 |  | True | The triangle is on the right side of the picture. |
| 2 | v_top_shape | 481.5 |  | True | The shape at the top is a square. |
| 2 | v_bigger | 551.8 |  | True | The blue circle is bigger. |
| 2 | v_yesno_no | 598.6 |  | True | No, there is no triangle in the picture. |
| 2 | v_yesno_yes | 410.3 |  | True | Yes, the square is blue. |
| 2 | v_read_sign | 396.8 |  | True | The sign says "OPEN 24 HOURS". |
| 2 | v_read_digits | 538.7 |  | True | The number on the card is 305. |
| 2 | v_read_small | 509.9 |  | True | Yes, the word on the sign is "EXIT". |
| 2 | v_read_long | 495.3 |  | True | The word written here is "WATERMELON". |
| 2 | v_text_color | 405.8 |  | True | The letters are green. |
| 2 | v_dim | 357.6 |  | True | You are holding up a triangle. |
| 2 | v_low_contrast | 417.6 |  | True | There is a circle in front of the camera. |
| 2 | v_noisy | 379.8 |  | True | The shape is purple. |
| 2 | v_dark_bg | 421.9 |  | True | The circle is yellow. |
| 2 | v_capital | 507.5 |  | True | The capital of France is Paris. |
| 2 | v_math | 495.4 |  | True | Seven plus five is twelve. |
| 2 | v_mem_color_set | 422.1 |  | True | The card is green. |
| 2 | v_mem_color_recall | 462.7 |  | True | The card was green. |
| 2 | v_color_change | 513.3 |  | True | The shape is blue. |
| 2 | v_order | 421.2 |  | True | You showed me a red circle first. After that, you showed me a blue square. |
