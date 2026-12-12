"""Voice activity detection (Phase 1).

* ``SileroVAD`` runs the Silero v5/v6 ONNX model directly with onnxruntime (no
  PyTorch), one 512-sample (32 ms @ 16 kHz) window at a time; ~0.1-0.3 ms per call
  on a laptop CPU, so it runs inline on the event loop.
* ``EnergyVAD`` is a dependency-free fallback (RMS in dBFS) used by tests and mocks.
* ``SpeechSegmenter`` turns per-frame probabilities into SpeechStarted /
  SpeechPaused events with hysteresis and a minimum-run length, which is what
  makes barge-in robust against clicks and short noises.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

FRAME_SAMPLES = 512
SAMPLE_RATE = 16000
FRAME_MS = FRAME_SAMPLES * 1000 / SAMPLE_RATE  # 32 ms


def pcm16_to_float(pcm: bytes) -> np.ndarray:
    return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0


class SileroVAD:
    CONTEXT = 64  # samples of left context the v5+ model expects at 16 kHz

    def __init__(self, model_path: str) -> None:
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.inter_op_num_threads = 1
        opts.intra_op_num_threads = 1
        self.session = ort.InferenceSession(model_path, sess_options=opts, providers=["CPUExecutionProvider"])
        self.reset()

    def reset(self) -> None:
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, self.CONTEXT), dtype=np.float32)
        self._sr = np.array(SAMPLE_RATE, dtype=np.int64)

    def __call__(self, pcm: bytes) -> float:
        x = pcm16_to_float(pcm)
        if x.shape[0] != FRAME_SAMPLES:
            x = np.pad(x[:FRAME_SAMPLES], (0, max(0, FRAME_SAMPLES - x.shape[0])))
        x = np.concatenate([self._context, x[None, :]], axis=1)
        out, self._state = self.session.run(None, {"input": x, "state": self._state, "sr": self._sr})
        self._context = x[:, -self.CONTEXT :]
        return float(out[0][0])


class EnergyVAD:
    """Maps frame RMS (dBFS) to a pseudo-probability around a threshold."""

    def __init__(self, threshold_db: float = -38.0) -> None:
        self.threshold_db = threshold_db

    def reset(self) -> None:  # stateless
        pass

    def __call__(self, pcm: bytes) -> float:
        x = pcm16_to_float(pcm)
        rms = float(np.sqrt(np.mean(x * x)) + 1e-9)
        db = 20 * math.log10(rms)
        return 1.0 / (1.0 + math.exp(-(db - self.threshold_db) / 2.0))


def make_vad(provider: str, model_path: str, energy_db: float):
    if provider == "silero":
        try:
            return SileroVAD(model_path)
        except Exception as exc:  # model missing or onnxruntime unavailable
            print(f"[vad] Silero unavailable ({exc}); falling back to energy VAD")
    return EnergyVAD(energy_db)


@dataclass
class SegmenterOutput:
    started: bool = False
    paused: bool = False
    resumed: bool = False  # speech came back during a pause (same utterance)
    onset_seq: int = -1
    onset_t: float = 0.0
    last_voiced_seq: int = -1
    last_voiced_t: float = 0.0


class SpeechSegmenter:
    """Hysteresis state machine over VAD probabilities.

    * Speech "starts" after ``start_frames`` consecutive frames >= threshold.
    * Speech "pauses" on the first frame below ``neg_threshold`` (the turn manager
      decides later, after ``EOU_SILENCE_MS``, whether the pause ends the turn).
    """

    def __init__(self, threshold: float, neg_threshold: float, start_frames: int) -> None:
        self.threshold = threshold
        self.neg_threshold = neg_threshold
        self.start_frames = max(1, start_frames)
        self.in_speech = False
        self._run = 0
        self._run_start_seq = -1
        self._run_start_t = 0.0
        self.last_voiced_seq = -1
        self.last_voiced_t = 0.0
        self._paused = False

    def update(self, prob: float, seq: int, t: float) -> SegmenterOutput:
        out = SegmenterOutput()
        voiced = prob >= self.threshold
        if voiced:
            if self._run == 0:
                self._run_start_seq, self._run_start_t = seq, t
            self._run += 1
            self.last_voiced_seq, self.last_voiced_t = seq, t
        elif prob < self.neg_threshold:
            self._run = 0

        if not self.in_speech:
            if self._run >= self.start_frames:
                self.in_speech = True
                self._paused = False
                out.started = True
                out.onset_seq, out.onset_t = self._run_start_seq, self._run_start_t
        else:
            if not self._paused and prob < self.neg_threshold:
                self._paused = True
                out.paused = True
                out.last_voiced_seq, out.last_voiced_t = self.last_voiced_seq, self.last_voiced_t
            elif self._paused and self._run >= self.start_frames:
                self._paused = False
                out.resumed = True
                out.onset_seq, out.onset_t = self._run_start_seq, self._run_start_t
        return out

    @property
    def voiced_run(self) -> int:
        """Consecutive voiced frames right now (speech may be resuming but not confirmed yet)."""
        return self._run

    def force_start(self) -> None:
        """Barge-in confirmed speech earlier than the normal start rule: enter speech now."""
        self.in_speech = True
        self._paused = False
        self._run = max(self._run, self.start_frames)

    def end_utterance(self) -> None:
        """Called by the turn manager once a pause has been accepted as end-of-turn."""
        self.in_speech = False
        self._paused = False
        self._run = 0
