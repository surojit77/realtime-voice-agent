# Benchmark (60)

Config: `{"asr": "deepgram", "llm": "local:Qwen/Qwen3-VL-2B-Instruct", "tts": "deepgram", "vad": "silero", "turn_detection": "vad", "vision_strategy": "adaptive", "pipeline": "stream", "speculative": true, "speculate_on_interim": true, "eou_silence_ms": 220, "chunk_first_flush_ms": "60"}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 13 | 790.5 | 767.5 | 879.5 | 975.6 | 678.5 | 1100.2 |
| ttfab_vad_ms | 13 | 785.6 | 767.5 | 879.5 | 962.5 | 678.5 | 1067.5 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 124.4 | 112.3 | 171.6 |
| eou_commit_ms | 220.6 | 220.5 | 221.2 |
| run_start_ms | 124.5 | 112.4 | 171.7 |
| vision_select_ms | 3.1 | 0.4 | 9.7 |
| llm_ttft_ms | 402.9 | 369.7 | 568.1 |
| first_phrase_ms | 654.1 | 644.7 | 833.2 |
| tts_ttfb_ms | 130.7 | 129.9 | 139.7 |
| ttfab_server_ms | 784.8 | 766.7 | 961.7 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **0.923** (n=13)
- Network RTT to server: p50 0.5 ms
- Barge-in pauses during normal (uninterrupted) replies: 0
- Vision stats: `{"type": "vision_stats", "frames_in": 447, "keyframes": 46, "keyframe_ratio": 0.103, "compute_saving": 0.897, "retention": 0.913, "images_sent": 30, "naive_images": 373, "image_saving": 0.92, "image_kb_sent": 136.9, "avg_analyze_ms": 1.194, "fps_target": 1.0}`

Errors:
- memory_set: no reply audio

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 717.5 |  | True | The number written on the card is 7. |
| 1 | shape_color | 678.5 |  | True | The circle is red. |
| 1 | read_word | 1100.2 |  | True | The word on the screen is "BANANA". |
| 1 | scene_change | 799.7 |  | True | You are showing me a triangle. |
| 1 | two_views | 799.4 |  | True | The two colors are red and blue. Yes, the shapes I showed you have a red circle and a blue |
| 1 | memory_set | 717.6 |  | True | The number on the card is 42. |
| 1 | memory_recall | 730.4 |  | True | You showed me the number 42. |
| 2 | number_card | 767.5 |  | True | The number written on the card is 7. |
| 2 | shape_color | 684.5 |  | True | The circle is red. |
| 2 | read_word | 748.2 |  | True | The word on the screen is "BANANA". |
| 2 | scene_change | 812.9 |  | True | You are showing me a triangle. |
| 2 | two_views | 827.4 |  | True | The two colors of the shapes are red and blue. |
| 2 | memory_set |  |  |  | no reply audio |
| 2 | memory_recall | 892.5 |  | False | You showed me the number 7. |
