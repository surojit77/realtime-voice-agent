# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 8 | 694.1 | 696.4 | 741.2 | 773.2 | 578.1 | 805.2 |
| ttfab_vad_ms | 8 | 698.2 | 696.4 | 760.2 | 782.7 | 578.1 | 805.2 |
| barge_pause_ms | 1 | 1.4 | 1.4 | 1.4 | 1.4 | 1.4 | 1.4 |
| barge_pause_vad_ms | 1 | 1.4 | 1.4 | 1.4 | 1.4 | 1.4 | 1.4 |
| barge_in_ms | 1 | 33.2 | 33.2 | 33.2 | 33.2 | 33.2 | 33.2 |
| barge_in_vad_ms | 1 | 33.2 | 33.2 | 33.2 | 33.2 | 33.2 | 33.2 |
| barge_in_server_cancel_ms | 1 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 59.2 | 53.8 | 81.7 |
| eou_commit_ms | 220.6 | 220.6 | 221.3 |
| run_start_ms | 59.3 | 53.8 | 81.8 |
| vision_select_ms | 7.2 | 8.0 | 10.2 |
| llm_ttft_ms | 403.3 | 392.2 | 450.2 |
| first_phrase_ms | 648.1 | 650.4 | 732.2 |
| tts_ttfb_ms | 49.2 | 49.0 | 52.8 |
| ttfab_server_ms | 697.3 | 695.2 | 782.0 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=7)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 272, "keyframes": 29, "keyframe_ratio": 0.107, "compute_saving": 0.893, "retention": 0.923, "images_sent": 13, "naive_images": 152, "image_saving": 0.914, "image_kb_sent": 69.0, "avg_analyze_ms": 1.13, "fps_target": 1.5}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 713.7 |  | True | The number written on the card is 7. |
| 1 | shape_color | 578.1 |  | True | The circle is red. |
| 1 | read_word | 704.4 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 694.1 |  | True | I am showing you a triangle. |
| 1 | two_views | 698.8 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 681.7 |  | True | The number on the card is 42. |
| 1 | memory_recall | 805.2 |  | True | You showed me the number 42 a moment ago. |
| 1 | barge_in | 676.8 | 33.2 |  | The image shows tw |
