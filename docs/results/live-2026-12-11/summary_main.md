# Benchmark (main): live providers, 11 December 2026

Run from a MacBook Air in Kolkata, India; free-tier accounts; client and server on the same machine.
Command: `python -m bench.run_benchmark --runs 3 --gap 20`

Config: `{"asr": "deepgram", "llm": "openai:qwen/qwen3.8-27b", "tts": "cartesia", "vad": "silero", "vision_strategy": "adaptive", "speculative": true, "speculate_on_interim": false, "eou_silence_ms": 220}`

| Metric | n | mean | p50 | p90 | p95 | min | max |
|---|---|---|---|---|---|---|---|
| ttfab_ms | 14 | 987.9 | 990.8 | 1135.8 | 1190.3 | 809.2 | 1284.2 |
| ttfab_vad_ms | 14 | 987.9 | 990.8 | 1126.2 | 1179.0 | 786.6 | 1251.9 |
| barge_in_ms | 3 | 258.0 | 258.1 | 258.5 | 258.6 | 257.4 | 258.6 |
| barge_in_vad_ms | 3 | 66.1 | 66.1 | 66.7 | 66.7 | 65.3 | 66.8 |
| barge_in_server_cancel_ms | 1 | 0.3 | 0.3 | 0.3 | 0.3 | 0.3 | 0.3 |

**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, `tts_ttfb_ms` and `vision_select_ms`, which are stage durations):

| Stage | mean | p50 | p95 |
|---|---|---|---|
| asr_final_ms | 343.1 | 340.6 | 361.8 |
| eou_commit_ms | 221.7 | 221.8 | 222.3 |
| run_start_ms | 343.2 | 340.6 | 361.9 |
| vision_select_ms | 2.3 | 0.4 | 6.2 |
| llm_ttft_ms | 472.0 | 461.4 | 670.1 |
| first_phrase_ms | 861.4 | 868.2 | 1038.6 |
| tts_ttfb_ms | 125.1 | 127.4 | 143.5 |
| ttfab_server_ms | 986.5 | 989.7 | 1178.1 |
| images | 1.0 | 1.0 | 1.0 |

- TTFAB under 500 ms: **0.0** of turns
- Visual-verbal accuracy: **1.0** (n=13)
- Network RTT to server: p50 0.6 ms
- Vision stats: `{"frames_in": 1434, "keyframes": 224, "keyframe_ratio": 0.156, "compute_saving": 0.844, "retention": 0.992, "images_sent": 27, "naive_images": 270, "image_saving": 0.9, "image_kb_sent": 477.5, "avg_analyze_ms": 0.713, "fps_target": 1.5}`

10 of 24 turns were excluded because Groq's free tier (7,000 input tokens per minute) rate-limited them; they are listed below as "provider rate limit".

## Per-turn results

| run | scenario | TTFAB ms | barge-in ms | correct | reply |
|---|---|---|---|---|---|
| 1 | number_card | 1054.0 |  | True | The number on the card is 7. |
| 1 | shape_color | 902.9 |  | True | The circle is red. |
| 1 | read_word | 1284.2 |  | True | Yes, the word on the screen is BANANA. |
| 1 | scene_change | 819.0 |  | True | You're showing me a yellow triangle right now. |
| 1 | two_views | 809.2 |  | True | The shapes were red and blue. |
| 1 | memory_set | 1139.8 |  | True | I have memorized the number 42. |
| 1 | memory_recall | 1016.6 |  | True | The number you showed me a moment ago was 42. |
| 1 | barge_in | 893.1 | 258.6 |  | You are holding a purp |
| 2 | number_card | 1049.8 |  | True | The number on the card is 7. |
| 2 | shape_color | 965.1 |  | True | The circle is red. |
| 2 | read_word | 1126.6 |  | True | Yes, the word on the screen is "BANANA." |
| 2 | scene_change | 831.1 |  | True | You're showing me a yellow triangle right now. |
| 2 | two_views | 849.8 |  | True | The shapes were red and blue. |
| 2 | memory_set | 1089.9 |  | True | I can see the number 42 on the orange card. |
| 2 | memory_recall |  |  |  | provider rate limit |
| 2 | barge_in |  | 257.4 |  | provider rate limit |
| 3 | number_card |  |  |  | provider rate limit |
| 3 | shape_color |  |  |  | provider rate limit |
| 3 | read_word |  |  |  | provider rate limit |
| 3 | scene_change |  |  |  | provider rate limit |
| 3 | two_views |  |  |  | provider rate limit |
| 3 | memory_set |  |  |  | provider rate limit |
| 3 | memory_recall |  |  |  | provider rate limit |
| 3 | barge_in |  | 258.1 |  | provider rate limit |
