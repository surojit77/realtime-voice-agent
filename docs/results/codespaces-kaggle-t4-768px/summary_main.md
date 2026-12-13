# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-4B-Instruct", "tts": "cartesia", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 16 | 1320.8 | 1377.5 | 1632.6 | 1747.2 | 730.4 | 1757.3 |
| ttfab_vad_ms | 16 | 1312.7 | 1377.5 | 1616.4 | 1747.2 | 730.4 | 1757.3 |
| barge_pause_ms | 2 | 1.0 | 1.0 | 1.2 | 1.3 | 0.8 | 1.3 |
| barge_pause_vad_ms | 2 | 1.0 | 1.0 | 1.2 | 1.3 | 0.8 | 1.3 |
| barge_in_ms | 2 | 33.0 | 33.0 | 34.1 | 34.3 | 31.5 | 34.4 |
| barge_in_vad_ms | 2 | 33.0 | 33.0 | 34.1 | 34.3 | 31.5 | 34.4 |
| barge_in_server_cancel_ms | 2 | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 114.5 | 110.9 | 136.0 |
| eou_commit_ms | 220.3 | 220.2 | 221.2 |
| run_start_ms | 114.6 | 111.0 | 136.1 |
| vision_select_ms | 4.0 | 3.4 | 10.3 |
| llm_ttft_ms | 682.4 | 713.2 | 980.4 |
| first_phrase_ms | 1177.1 | 1240.4 | 1617.9 |
| tts_ttfb_ms | 134.6 | 128.4 | 152.7 |
| ttfab_server_ms | 1311.6 | 1376.5 | 1746.1 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 613, "keyframes": 61, "keyframe_ratio": 0.1, "compute_saving": 0.9, "retention": 0.938, "images_sent": 32, "naive_images": 378, "image_saving": 0.915, "image_kb_sent": 514.2, "avg_analyze_ms": 1.267, "fps_target": 1.5}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 1397.9 |  | True | The number written on the card is seven. |
| 1 | shape_color | 730.4 |  | True | The circle is red. |
| 1 | read_word | 1163.3 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 1427.2 |  | True | You are showing a yellow triangle right now. |
| 1 | two_views | 1506.1 |  | True | The two colors were red and blue. |
| 1 | memory_set | 1205.0 |  | True | The number on the card is 42. |
| 1 | memory_recall | 1288.2 |  | True | You showed me the number 42 a moment ago. |
| 1 | barge_in | 1743.8 | 31.5 |  | I see a split scre |
| 2 | number_card | 1357.1 |  | True | The number written on the card is seven. |
| 2 | shape_color | 740.9 |  | True | The circle is red. |
| 2 | read_word | 1242.7 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 1412.5 |  | True | You are showing a yellow triangle right now. |
| 2 | two_views | 1521.4 |  | True | The two colors were red and blue. |
| 2 | memory_set | 1232.2 |  | True | The number on the card is 42. |
| 2 | memory_recall | 1406.2 |  | True | You showed me the number 42 a moment ago. |
| 2 | barge_in | 1757.3 | 34.4 |  | I see a purple tri |
