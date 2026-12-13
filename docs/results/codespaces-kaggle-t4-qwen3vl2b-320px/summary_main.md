# Benchmark (main)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 16 | 660.7 | 664.9 | 710.6 | 746.4 | 513.7 | 802.1 |
| ttfab_vad_ms | 16 | 664.8 | 665.8 | 722.6 | 746.4 | 513.7 | 802.1 |
| barge_pause_ms | 2 | 1.2 | 1.2 | 1.2 | 1.2 | 1.1 | 1.2 |
| barge_pause_vad_ms | 2 | 1.2 | 1.2 | 1.2 | 1.2 | 1.1 | 1.2 |
| barge_in_ms | 2 | 33.8 | 33.8 | 33.8 | 33.8 | 33.7 | 33.8 |
| barge_in_vad_ms | 2 | 33.8 | 33.8 | 33.8 | 33.8 | 33.7 | 33.8 |
| barge_in_server_cancel_ms | 2 | 0.2 | 0.2 | 0.3 | 0.3 | 0.2 | 0.3 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 116.9 | 113.0 | 144.7 |
| eou_commit_ms | 220.3 | 220.4 | 220.9 |
| run_start_ms | 117.0 | 113.0 | 144.8 |
| vision_select_ms | 3.6 | 0.3 | 9.9 |
| llm_ttft_ms | 244.9 | 235.7 | 333.9 |
| first_phrase_ms | 530.9 | 531.2 | 616.8 |
| tts_ttfb_ms | 132.9 | 132.2 | 140.6 |
| ttfab_server_ms | 663.9 | 665.0 | 745.6 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=14)
- Network RTT to server: p50 0.6 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 578, "keyframes": 58, "keyframe_ratio": 0.1, "compute_saving": 0.9, "retention": 0.933, "images_sent": 26, "naive_images": 296, "image_saving": 0.912, "image_kb_sent": 139.4, "avg_analyze_ms": 1.328, "fps_target": 1.5}`

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 687.8 |  | True | The number written on the card is 7. |
| 1 | shape_color | 539.8 |  | True | The circle is red. |
| 1 | read_word | 693.2 |  | True | The word on the screen is BANANA. |
| 1 | scene_change | 659.6 |  | True | You are showing me a triangle. |
| 1 | two_views | 802.1 |  | True | The two colors of the shapes are red and blue. |
| 1 | memory_set | 648.0 |  | True | The number on the card is 42. |
| 1 | memory_recall | 670.2 |  | True | The number you showed me a moment ago was 42. |
| 1 | barge_in | 625.0 | 33.8 |  | The image shows tw |
| 2 | number_card | 655.8 |  | True | The number written on the card is 7. |
| 2 | shape_color | 513.7 |  | True | The circle is red. |
| 2 | read_word | 691.0 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 682.3 |  | True | You are showing me a triangle. |
| 2 | two_views | 727.9 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 2 | memory_set | 670.9 |  | True | The number on the card is 42. |
| 2 | memory_recall | 651.1 |  | True | You showed me the number 42. |
| 2 | barge_in | 653.1 | 33.7 |  | The image shows tw |
