# Turn detection comparison: live providers, 12 December 2026

Run from a MacBook Air in Kolkata, India; free-tier accounts; Groq only (`LLM_PROVIDER=groq`), Cartesia voice.
Command: `python -m bench.run_benchmark --runs 1 --gap 20 --compare-turn vad,flux`

| Turn detection | n | mean | p50 | p90 | p95 | min | max | accuracy |
|---|---|---|---|---|---|---|---|---|
| vad (Silero pause + streaming transcript) | 7 | 1085.6 | 969.8 | 1311.5 | 1420.4 | 903.4 | 1529.2 | 7/7 |
| flux (Deepgram Flux eager + final end of turn) | 6 | 1123.3 | 1090.8 | 1330.8 | 1331.0 | 886.4 | 1331.2 | 6/6 |

One flux turn (`read_word`) was skipped: Groq's per-minute limit.

## Per-turn TTFAB (ms)

| scenario | vad | flux |
|---|---|---|
| number_card | 1166.4 | 1330.3 |
| shape_color | 903.4 | 886.4 |
| read_word | 969.8 | rate-limited |
| scene_change | 1529.2 | 1010.2 |
| two_views | 946.8 | 1143.1 |
| memory_set | 934.6 | 1331.2 |
| memory_recall | 1149.3 | 1038.5 |

## Provider check, 11 December 2026 (`scripts/check_providers.py`, first-token median, one test image)

| Model | First token | Note |
|---|---|---|
| groq `qwen/qwen3.8-27b` (reasoning none) | 728 ms (n=2) | |
| gemini `gemini-flash-lite-latest` (reasoning minimal) | 1,132 ms (n=3) | |
| gemini `gemini-3.5-flash-lite` (reasoning minimal) | 1,629 ms (n=3) | |
| gemini `gemini-3.8-flash` | 11,348 ms (n=2) | refused "minimal"; ran at default thinking before the fix |

In a later benchmark where Groq's daily quota had run out, Gemini answered 25 turns with first-token times of 1.2 to 13.7 s; Flux confirmed end of turn 370 to 950 ms after speech ended, against 220 ms for the VAD path.
