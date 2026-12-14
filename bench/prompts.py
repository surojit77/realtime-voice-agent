"""Generates (and caches) the spoken user prompts as 16 kHz mono PCM.

Uses Deepgram Aura (a different voice from the agent) when DEEPGRAM_API_KEY is
set, otherwise espeak-ng, so the benchmark also runs fully offline.
"""
from __future__ import annotations

import hashlib
import io
import os
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

try:  # read keys from the project's .env, like the server does
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except Exception:
    pass

CACHE = Path(__file__).resolve().parent / "audio"
SR = 16000


def _resample(x: np.ndarray, src: int, dst: int) -> np.ndarray:
    if src == dst:
        return x
    n = int(len(x) * dst / src)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def _read_wav(data: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(data)) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32)
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return _resample(x, sr, SR)


def _trim(x: np.ndarray, below_peak_db: float = 30.0, floor_db: float = -40.0, run: int = 3) -> np.ndarray:
    """Cut the clip to where the voice really starts and ends.

    A window counts as voice when it is within ``below_peak_db`` of the clip's loudest
    10 ms window (and above ``floor_db``) for at least ``run`` consecutive windows. This
    ignores a click at the very start of a TTS file followed by near-silence, which a
    fixed -45 dBFS threshold kept, and which then counted as part of the "speech" in
    latency measurements. A 10 ms margin is kept on each side.
    """
    frame = 160
    n = len(x) // frame
    if n == 0:
        return x
    db = 20 * np.log10(np.sqrt(np.mean((x[: n * frame].reshape(n, frame) / 32768.0) ** 2, axis=1)) + 1e-9)
    thresh = max(floor_db, float(db.max()) - below_peak_db)
    loud = db > thresh
    starts = [i for i in range(n - run + 1) if loud[i : i + run].all()]
    if not starts:
        return x
    first = starts[0]
    last = max(i + run - 1 for i in starts)
    return x[max(0, first - 1) * frame : min(n, last + 2) * frame]


DEFAULT_VOICE = "aura-2-orion-en"


def _deepgram(text: str, key: str, voice: str = DEFAULT_VOICE) -> np.ndarray:
    import httpx

    r = httpx.post(
        f"https://api.deepgram.com/v1/speak?model={voice}&encoding=linear16&sample_rate=16000",
        headers={"Authorization": f"Token {key}", "Content-Type": "application/json"},
        json={"text": text}, timeout=30,
    )
    r.raise_for_status()
    data = r.content
    if data[:4] == b"RIFF":
        return _read_wav(data)
    return np.frombuffer(data, dtype="<i2").astype(np.float32)


def _espeak(text: str) -> np.ndarray:
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe:
        raise RuntimeError("No DEEPGRAM_API_KEY and espeak-ng is not installed: cannot synthesise prompts")
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        subprocess.run([exe, "-v", "en-us", "-s", "165", "-w", tmp.name, text], check=True)
        return _read_wav(Path(tmp.name).read_bytes())


def prompt_pcm(text: str, voice: str | None = None) -> bytes:
    key = os.environ.get("DEEPGRAM_API_KEY", "").strip()
    engine = "dg2" if key else "espeak2"  # "2": clips trimmed to the real voice onset
    voice = voice or DEFAULT_VOICE
    CACHE.mkdir(exist_ok=True)
    tag = "" if voice == DEFAULT_VOICE else f"-{voice}"  # keeps the original clips' cache names
    path = CACHE / f"{engine}{tag}-{hashlib.sha1(text.encode()).hexdigest()[:12]}.wav"
    if path.exists():
        x = _read_wav(path.read_bytes())
    else:
        if key:
            try:
                x = _deepgram(text, key, voice)
            except Exception as exc:  # unknown voice name etc.: fall back to the default speaker
                print(f"   voice {voice} failed ({exc}); using {DEFAULT_VOICE}")
                x = _deepgram(text, key)
        else:
            x = _espeak(text)
        x = _trim(x)
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(np.clip(x, -32768, 32767).astype("<i2").tobytes())
    return np.clip(x, -32768, 32767).astype("<i2").tobytes()
