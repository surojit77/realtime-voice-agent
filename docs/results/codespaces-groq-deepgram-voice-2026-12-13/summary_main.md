# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "groq:qwen/qwen3.8-27b", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 16 | 778.2 | 754.6 | 865.5 | 919.2 | 697.0 | 1027.9 |
| ttfab_vad_ms | 16 | 782.1 | 763.4 | 865.5 | 919.2 | 704.4 | 1027.9 |
| barge_pause_ms | 2 | 2.4 | 2.3 | 3.5 | 3.7 | 0.9 | 3.8 |
| barge_pause_vad_ms | 2 | 2.4 | 2.3 | 3.5 | 3.7 | 0.9 | 3.8 |
| barge_in_ms | 1 | 32.6 | 32.6 | 32.6 | 32.6 | 32.6 | 32.6 |
| barge_in_vad_ms | 2 | 18.3 | 18.3 | 29.7 | 31.2 | 4.0 | 32.6 |
| barge_in_server_cancel_ms | 2 | 0.5 | 0.5 | 0.7 | 0.8 | 0.2 | 0.8 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 127.6 | 113.9 | 164.6 |
| eou_commit_ms | 220.4 | 220.5 | 221.0 |
| run_start_ms | 127.6 | 114.0 | 164.6 |
| vision_select_ms | 3.4 | 0.3 | 9.2 |
| llm_ttft_ms | 473.8 | 448.6 | 602.6 |
| first_phrase_ms | 652.9 | 633.8 | 788.3 |
| tts_ttfb_ms | 128.3 | 128.1 | 134.6 |
| ttfab_server_ms | 781.2 | 762.6 | 918.5 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 1227, "keyframes": 158, "keyframe_ratio": 0.129, "compute_saving": 0.871, "retention": 0.966, "images_sent": 22, "naive_images": 263, "image_saving": 0.916, "image_kb_sent": 109.8, "avg_analyze_ms": 1.087, "fps_target": 1.5}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 783.5 |  | True | The number on the card is 7. |
| 1 | shape_color | 705.8 |  | True | The circle is red. |
| 1 | read_word | 808.6 |  | True | The word on the screen is BANANA. |
| 1 | scene_change | 843.2 |  | True | You're showing me a yellow triangle right now. |
| 1 | two_views | 722.1 |  | True | The shapes you showed were red and blue. |
| 1 | memory_set | 783.9 |  | True | I remember the number 42. |
| 1 | memory_recall | 704.4 |  | True | 42. |
| 1 | barge_in | 702.2 |  |  | I see a purple triangle with the word |
| 2 | number_card | 848.1 |  | True | The number on the card is 7. |
| 2 | shape_color | 1027.9 |  | True | The circle is red. |
| 2 | read_word | 786.9 |  | True | The word on the screen is BANANA. |
| 2 | scene_change | 882.9 |  | True | You're showing a yellow triangle right now. |
| 2 | two_views | 707.2 |  | True | The shapes were red and blue. |
| 2 | memory_set | 721.8 |  | True | I remember the number 42. |
| 2 | memory_recall | 725.8 |  | True | 42. |
| 2 | barge_in | 697.0 | 32.6 |  | I can see a purple |
