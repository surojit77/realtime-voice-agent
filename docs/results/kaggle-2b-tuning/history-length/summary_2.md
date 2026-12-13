# Benchmark (2)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220, "llm_history_turns": "2"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 858.6 | 822.4 | 971.1 | 1069.8 | 667.9 | 1239.1 |
| ttfab_vad_ms | 14 | 854.0 | 822.4 | 939.0 | 1048.8 | 667.9 | 1239.1 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 124.5 | 112.2 | 171.1 |
| eou_commit_ms | 220.5 | 220.4 | 221.3 |
| run_start_ms | 124.6 | 112.2 | 171.1 |
| vision_select_ms | 3.2 | 0.3 | 12.6 |
| llm_ttft_ms | 404.5 | 368.8 | 582.6 |
| first_phrase_ms | 721.9 | 693.2 | 919.0 |
| tts_ttfb_ms | 131.2 | 131.0 | 140.1 |
| ttfab_server_ms | 853.2 | 821.6 | 1047.9 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 384, "keyframes": 41, "keyframe_ratio": 0.107, "compute_saving": 0.893, "retention": 0.898, "images_sent": 16, "naive_images": 203, "image_saving": 0.921, "image_kb_sent": 71.3, "avg_analyze_ms": 1.188, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 908.6 |  | True | The number written on the card is 7. |
| 1 | shape_color | 667.9 |  | True | The circle is red. |
| 1 | read_word | 978.7 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 837.5 |  | True | You are showing me a yellow triangle. |
| 1 | two_views | 1239.1 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 827.1 |  | True | The number on the card is 42. |
| 1 | memory_recall | 791.6 |  | True | The number you showed me a moment ago was 42. |
| 2 | number_card | 815.3 |  | True | The number on the card is 7. |
| 2 | shape_color | 683.7 |  | True | The circle is red. |
| 2 | read_word | 953.3 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 787.5 |  | True | You are showing me a yellow triangle. |
| 2 | two_views | 817.8 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 2 | memory_set | 807.9 |  | True | The number on the card is 42. |
| 2 | memory_recall | 904.3 |  | True | The number you showed me a moment ago was 42. |
