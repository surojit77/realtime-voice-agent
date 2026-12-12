"""Voice activity detection accuracy (Phase 1): precision, recall, false triggers, onset delay.

Builds a labelled test signal from the benchmark's spoken questions and several kinds
of non-speech noise, runs it through the same VAD + segmenter the server uses, and
scores it against the known speech intervals:

* frame level  - precision / recall / F1 of "this 32 ms frame is speech"
* event level  - utterances detected, false speech-starts on noise, onset delay,
                 end-of-speech delay (what turn-taking and barge-in actually see)

Usage:
    python -m bench.vad_eval                       # Silero vs energy baseline
    python -m bench.vad_eval --out bench/results
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from app.audio.vad import FRAME_SAMPLES, SAMPLE_RATE, EnergyVAD, SileroVAD, SpeechSegmenter
from app.config import settings

from .prompts import prompt_pcm
from .scenarios import SCENARIOS

RNG = np.random.default_rng(7)
FRAME_S = FRAME_SAMPLES / SAMPLE_RATE


def _db(x: np.ndarray, dbfs: float) -> np.ndarray:
    rms = np.sqrt(np.mean(x**2)) + 1e-12
    return x * (10 ** (dbfs / 20) * 32768 / rms)


def noise_clips(seconds: float = 1.5) -> dict[str, np.ndarray]:
    n = int(SAMPLE_RATE * seconds)
    t = np.arange(n) / SAMPLE_RATE
    white = RNG.normal(0, 1, n)
    brown = np.cumsum(RNG.normal(0, 1, n))
    brown -= np.convolve(brown, np.ones(400) / 400, mode="same")  # remove drift
    hum = sum(np.sin(2 * np.pi * f * t) / k for k, f in enumerate((100, 200, 300), 1))
    clicks = np.zeros(n)
    for start in range(0, n - 160, int(0.15 * SAMPLE_RATE)):  # keyboard-like taps
        clicks[start : start + 160] = RNG.normal(0, 1, 160) * np.hanning(160)
    tones = np.concatenate([np.sin(2 * np.pi * f * t[: n // 4]) for f in (440, 554, 659, 880)])
    return {
        "white noise -35 dBFS": _db(white, -35),
        "rumble -30 dBFS": _db(brown, -30),
        "fan hum -30 dBFS": _db(hum, -30),
        "keyboard taps -30 dBFS": _db(clicks, -30),
        "music tones -30 dBFS": _db(tones[:n], -30),
    }


def build_signal() -> tuple[np.ndarray, list[tuple[float, float, str]]]:
    """Returns (int16-range float signal, [(start_s, end_s, kind)]) where kind is 'speech' or a noise name."""
    texts = [s.question for s in SCENARIOS] + [s.barge_in for s in SCENARIOS if s.barge_in]
    speech = [np.frombuffer(prompt_pcm(t), dtype="<i2").astype(np.float64) for t in texts]
    noises = noise_clips()
    parts, labels, pos = [], [], 0.0

    def add(x: np.ndarray, kind: str | None) -> None:
        nonlocal pos
        parts.append(x)
        dur = len(x) / SAMPLE_RATE
        if kind:
            labels.append((pos, pos + dur, kind))
        pos += dur

    silence = lambda s: RNG.normal(0, 8, int(SAMPLE_RATE * s))  # noqa: E731  quiet room tone
    add(silence(1.0), None)
    noise_items = list(noises.items())
    for i, sp in enumerate(speech):
        add(silence(0.8), None)
        if i % 2 == 1:  # every other utterance over background noise (about 10 dB SNR)
            bg = noise_items[i % len(noise_items)][1]
            bg = np.resize(bg, len(sp)) * (np.sqrt(np.mean(sp**2)) / (np.sqrt(np.mean(bg**2)) + 1e-9)) * 0.316
            add(sp + bg, "speech")
        else:
            add(sp, "speech")
        add(silence(0.8), None)
        if i < len(noise_items):
            name, clip = noise_items[i]
            add(clip, name)
    add(silence(1.0), None)
    return np.concatenate(parts), labels


def evaluate(vad, signal: np.ndarray, labels) -> dict:
    cfg = settings
    seg = SpeechSegmenter(cfg.vad_threshold, cfg.vad_neg_threshold, cfg.vad_start_frames)
    pcm = np.clip(signal, -32768, 32767).astype("<i2").tobytes()
    n_frames = len(signal) // FRAME_SAMPLES
    speech_iv = [(a, b) for a, b, k in labels if k == "speech"]
    noise_iv = [(a, b, k) for a, b, k in labels if k != "speech"]
    tp = fp = fn = tn = 0
    starts, pauses = [], []
    for i in range(n_frames):
        frame = pcm[i * FRAME_SAMPLES * 2 : (i + 1) * FRAME_SAMPLES * 2]
        prob = vad(frame)
        t_mid = (i + 0.5) * FRAME_S
        truth = any(a <= t_mid < b for a, b in speech_iv)
        pred = prob >= cfg.vad_threshold
        tp += truth and pred
        fp += (not truth) and pred
        fn += truth and not pred
        tn += (not truth) and not pred
        o = seg.update(prob, i, i * FRAME_S)
        t_end = (i + 1) * FRAME_S  # when the frame is complete = when the server could act
        if o.started:
            starts.append((o.onset_seq * FRAME_S, t_end))
        if o.paused:
            pauses.append(((o.last_voiced_seq + 1) * FRAME_S, t_end))
        # Treat a pause longer than the end-of-turn wait as the end of the utterance,
        # as the turn manager does, so the next speech counts as a new start.
        if seg.in_speech and pauses and not o.paused and seg.voiced_run == 0:
            if t_end - pauses[-1][1] >= cfg.eou_silence_ms / 1000:
                seg.end_utterance()

    detected, onset_delays, end_delays = 0, [], []
    for a, b in speech_iv:
        hits = [d for (_, d) in starts if a - 0.05 <= d <= b]
        if hits:
            detected += 1
            onset_delays.append((hits[0] - a) * 1000)
        ends = [d for (lv, d) in pauses if b - 0.3 <= lv <= b + 0.3]
        if ends:
            end_delays.append((ends[-1] - b) * 1000)
    false_starts = {}
    for a, b, kind in noise_iv:
        false_starts[kind] = sum(1 for (_, d) in starts if a <= d <= b + 0.1)
    in_silence = sum(1 for (_, d) in starts if not any(a - 0.05 <= d <= b + 0.1 for a, b, _ in labels))
    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    pct = lambda v, q: round(float(np.percentile(v, q)), 1) if v else None  # noqa: E731
    return {
        "frames": n_frames,
        "frame_precision": round(precision, 3),
        "frame_recall": round(recall, 3),
        "frame_f1": round(2 * precision * recall / max(1e-9, precision + recall), 3),
        "utterances": len(speech_iv),
        "utterances_detected": detected,
        "false_starts_on_noise": sum(false_starts.values()),
        "false_starts_by_noise": false_starts,
        "false_starts_in_silence": in_silence,
        "onset_delay_ms_p50": pct(onset_delays, 50),
        "onset_delay_ms_p95": pct(onset_delays, 95),
        "end_delay_ms_p50": pct(end_delays, 50),
        "end_delay_ms_p95": pct(end_delays, 95),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "results"))
    args = ap.parse_args()
    signal, labels = build_signal()
    results = {}
    for name, vad in (("silero", SileroVAD(settings.vad_model_path)), ("energy", EnergyVAD(settings.energy_vad_db))):
        results[name] = evaluate(vad, signal, labels)
    meta = {"signal_s": round(len(signal) / SAMPLE_RATE, 1), "speech_segments": sum(k == "speech" for *_, k in labels),
            "noise_segments": sum(k != "speech" for *_, k in labels), "threshold": settings.vad_threshold,
            "start_frames": settings.vad_start_frames, "eou_silence_ms": settings.eou_silence_ms}
    out = Path(args.out) / time.strftime("vad-%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    (out / "vad_results.json").write_text(json.dumps({"meta": meta, "results": results}, indent=2))
    rows = ["| Metric | Silero (used) | Energy baseline |", "|---|---|---|"]
    for k in ("frame_precision", "frame_recall", "frame_f1", "utterances_detected", "false_starts_on_noise",
              "false_starts_in_silence", "onset_delay_ms_p50", "onset_delay_ms_p95", "end_delay_ms_p50",
              "end_delay_ms_p95"):
        rows.append(f"| {k} | {results['silero'][k]} | {results['energy'][k]} |")
    md = (f"# VAD evaluation\n\nSignal: {meta['signal_s']} s, {meta['speech_segments']} spoken questions "
          f"(half over background noise at about 10 dB SNR) and {meta['noise_segments']} noise-only clips.\n\n"
          + "\n".join(rows) + f"\n\nUtterances in signal: {results['silero']['utterances']}. "
          f"False starts by noise type (Silero): `{json.dumps(results['silero']['false_starts_by_noise'])}`\n")
    (out / "vad_summary.md").write_text(md)
    print(md)
    print(f"Results written to {out}")


if __name__ == "__main__":
    main()
