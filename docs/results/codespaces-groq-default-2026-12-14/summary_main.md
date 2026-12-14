# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "groq:qwen/qwen3.8-27b", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 16 | 900.1 | 818.2 | 1295.4 | 1334.2 | 446.3 | 1387.8 |
| ttfab_vad_ms | 16 | 912.1 | 809.0 | 1279.2 | 1301.8 | 592.4 | 1355.4 |
| barge_pause_ms | 2 | 3.4 | 3.4 | 5.5 | 5.7 | 0.9 | 6.0 |
| barge_pause_vad_ms | 2 | 3.4 | 3.4 | 5.5 | 5.7 | 0.9 | 6.0 |
| barge_in_ms | 1 | 33.5 | 33.5 | 33.5 | 33.5 | 33.5 | 33.5 |
| barge_in_vad_ms | 2 | 19.8 | 19.8 | 30.8 | 32.1 | 6.1 | 33.5 |
| barge_in_server_cancel_ms | 2 | 0.9 | 0.9 | 1.5 | 1.5 | 0.2 | 1.6 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 113.0 | 110.9 | 124.1 |
| eou_commit_ms | 220.1 | 220.0 | 221.0 |
| run_start_ms | 113.0 | 111.0 | 124.2 |
| vision_select_ms | 3.4 | 0.2 | 9.5 |
| llm_ttft_ms | 610.6 | 535.0 | 966.0 |
| first_phrase_ms | 778.0 | 675.3 | 1173.7 |
| tts_ttfb_ms | 133.4 | 135.1 | 146.0 |
| ttfab_server_ms | 911.4 | 808.4 | 1301.1 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.062** of turns
- Visual-verbal accuracy: **0.929** (n=14)
- Network RTT to server: p50 0.4 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 1210, "keyframes": 156, "keyframe_ratio": 0.129, "compute_saving": 0.871, "retention": 0.97, "images_sent": 22, "naive_images": 198, "image_saving": 0.889, "image_kb_sent": 116.2, "avg_analyze_ms": 1.069, "fps_target": 2.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 446.3 |  | True | The number on the card is 7. |
| 1 | shape_color | 716.1 |  | True | The circle is red. |
| 1 | read_word | 1148.0 |  | True | Yes, the word on the screen is "BANANA." |
| 1 | scene_change | 867.3 |  | True | You are showing me a yellow triangle right now. |
| 1 | two_views | 769.1 |  | False | The shapes you just showed me were red and yellow. |
| 1 | memory_set | 1274.4 |  | True | I remember the number 42. |
| 1 | memory_recall | 750.7 |  | True | 42. |
| 1 | barge_in | 1387.8 |  |  | I can see a purple triangle with th |
| 2 | number_card | 550.6 |  | True | The number on the card is 7. |
| 2 | shape_color | 727.1 |  | True | The circle is red. |
| 2 | read_word | 1098.3 |  | True | Yes, the word on the screen is "BANANA." |
| 2 | scene_change | 592.4 |  | True | You're showing me a yellow triangle. |
| 2 | two_views | 1316.4 |  | True | The shapes were red and blue. |
| 2 | memory_set | 1031.8 |  | True | The number on the card is 42. |
| 2 | memory_recall | 957.8 |  | True | 42. |
| 2 | barge_in | 768.1 | 33.5 |  | I see a purple tri |
