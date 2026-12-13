# Benchmark (8)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220, "llm_history_turns": "8"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 847.6 | 837.0 | 950.7 | 1045.3 | 673.6 | 1200.8 |
| ttfab_vad_ms | 14 | 843.1 | 832.2 | 928.7 | 1024.8 | 673.6 | 1200.8 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 124.5 | 113.2 | 163.9 |
| eou_commit_ms | 220.3 | 220.3 | 220.9 |
| run_start_ms | 124.5 | 113.4 | 164.0 |
| vision_select_ms | 3.1 | 0.3 | 8.7 |
| llm_ttft_ms | 412.5 | 403.7 | 530.7 |
| first_phrase_ms | 709.1 | 699.8 | 890.3 |
| tts_ttfb_ms | 133.1 | 133.8 | 141.1 |
| ttfab_server_ms | 842.2 | 831.4 | 1024.0 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 374, "keyframes": 38, "keyframe_ratio": 0.102, "compute_saving": 0.898, "retention": 0.893, "images_sent": 16, "naive_images": 210, "image_saving": 0.924, "image_kb_sent": 78.0, "avg_analyze_ms": 1.179, "fps_target": 1.0}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 1200.8 |  | True | The number written on the card is 7. |
| 1 | shape_color | 673.6 |  | True | The circle is red. |
| 1 | read_word | 861.1 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 834.5 |  | True | I am showing you a triangle. |
| 1 | two_views | 830.0 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 925.5 |  | True | The number on the card is 42. |
| 1 | memory_recall | 769.5 |  | True | The number you showed me a moment ago was 42. |
| 2 | number_card | 779.7 |  | True | The number on the card is 7. |
| 2 | shape_color | 697.1 |  | True | The circle is red. |
| 2 | read_word | 961.5 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 843.6 |  | True | You are showing me a triangle. |
| 2 | two_views | 839.6 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 2 | memory_set | 839.7 |  | True | The number on the card is 42. |
| 2 | memory_recall | 810.7 |  | True | You showed me the number 42. |
