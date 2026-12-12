# VAD evaluation

Signal: 45.0 s, 9 spoken questions (half over background noise at about 10 dB SNR) and 5 noise-only clips.

| Metric | Silero (used) | Energy baseline |
|---|---|---|
| frame_precision | 0.975 | 0.752 |
| frame_recall | 0.903 | 0.927 |
| frame_f1 | 0.938 | 0.83 |
| utterances_detected | 9 | 9 |
| false_starts_on_noise | 1 | 4 |
| false_starts_in_silence | 0 | 0 |
| onset_delay_ms_p50 | 92.0 | 88.0 |
| onset_delay_ms_p95 | 176.4 | 97.2 |
| end_delay_ms_p50 | 58.0 | 42.0 |
| end_delay_ms_p95 | 84.0 | 57.2 |

Utterances in signal: 9. False starts by noise type (Silero): `{"white noise -35 dBFS": 0, "rumble -30 dBFS": 0, "fan hum -30 dBFS": 1, "keyboard taps -30 dBFS": 0, "music tones -30 dBFS": 0}`
