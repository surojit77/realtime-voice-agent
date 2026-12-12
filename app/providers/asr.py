"""Speech recognition back-ends.

All back-ends share one small interface used by the session:

* ``push_audio(pcm)``   - every 32 ms mic frame (non-blocking)
* ``mark_utterance_start()`` - VAD saw speech start (used for pre-roll by batch ASR)
* ``finalize()``         - VAD saw a pause: flush and emit a final transcript ASAP
* ``reset_utterance()``  - the turn was committed; start a fresh transcript
* ``on_transcript(text, is_final)`` callback, set by the session

The Deepgram back-end streams continuously, so by the time the user stops
talking almost everything is already transcribed; ``Finalize`` only has to flush
the last ~100-200 ms. That is what keeps ASR off the critical path.
"""
from __future__ import annotations

import asyncio
import io
import json
import wave
from collections import deque
from typing import Callable

TranscriptCb = Callable[[str, bool], None]
TurnCb = Callable[[str, str], None]  # (event, transcript): EagerEndOfTurn | TurnResumed | EndOfTurn


class ASRBase:
    name = "base"
    turn_based = False  # True: the ASR itself decides when the user's turn ends (Flux)

    def __init__(self) -> None:
        self.on_transcript: TranscriptCb = lambda text, final: None
        self.on_turn: TurnCb = lambda event, text: None
        self.hint: str = ""  # mock / benchmark only

    async def start(self) -> None: ...
    async def close(self) -> None: ...
    def push_audio(self, pcm: bytes) -> None: ...
    def mark_utterance_start(self) -> None: ...
    async def finalize(self) -> None: ...
    def reset_utterance(self) -> None: ...


# ---------------------------------------------------------------------------
class DeepgramASR(ASRBase):
    name = "deepgram"

    def __init__(self, api_key: str, model: str, language: str) -> None:
        super().__init__()
        self.url = (
            "wss://api.deepgram.com/v1/listen"
            f"?model={model}&language={language}&encoding=linear16&sample_rate=16000&channels=1"
            "&interim_results=true&punctuate=true&endpointing=false&vad_events=false"
        )
        self.headers = {"Authorization": f"Token {api_key}"}
        self.ws = None
        self._out: asyncio.Queue = asyncio.Queue()
        self._tasks: list[asyncio.Task] = []
        self._finals: list[str] = []
        self._interim = ""
        self._closed = False
        self._pending_finalize = 0

    async def start(self) -> None:
        self._tasks = [asyncio.create_task(self._run())]

    async def _run(self) -> None:
        from websockets.asyncio.client import connect

        backoff = 0.5
        while not self._closed:
            try:
                async with connect(self.url, additional_headers=self.headers, max_size=None) as ws:
                    self.ws = ws
                    backoff = 0.5
                    sender = asyncio.create_task(self._sender(ws))
                    try:
                        async for msg in ws:
                            if isinstance(msg, str):
                                self._handle(json.loads(msg))
                    finally:
                        sender.cancel()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                print(f"[asr] deepgram connection error: {exc!r}; reconnecting")
            self.ws = None
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 5)

    async def _sender(self, ws) -> None:
        while True:
            item = await self._out.get()
            await ws.send(item)

    def _handle(self, msg: dict) -> None:
        if msg.get("type") != "Results":
            return
        alt = (msg.get("channel", {}).get("alternatives") or [{}])[0]
        text = alt.get("transcript", "") or ""
        if msg.get("is_final"):
            if text:
                self._finals.append(text)
            self._interim = ""
        else:
            self._interim = text
        if msg.get("from_finalize"):
            self._pending_finalize = max(0, self._pending_finalize - 1)
        full = " ".join(self._finals + ([self._interim] if self._interim else [])).strip()
        # Only the response to the *latest* Finalize counts as the final transcript.
        self.on_transcript(full, bool(msg.get("from_finalize")) and self._pending_finalize == 0)

    def push_audio(self, pcm: bytes) -> None:
        if self.ws is not None:
            self._out.put_nowait(pcm)

    async def finalize(self) -> None:
        if self.ws is None:  # not connected: report what we have so the turn isn't stuck
            self.on_transcript(" ".join(self._finals + [self._interim]).strip(), True)
            return
        self._pending_finalize += 1
        self._out.put_nowait(json.dumps({"type": "Finalize"}))

    def reset_utterance(self) -> None:
        self._finals.clear()
        self._interim = ""

    async def close(self) -> None:
        self._closed = True
        try:
            if self.ws is not None:
                await self.ws.send(json.dumps({"type": "CloseStream"}))
        except Exception:
            pass
        for t in self._tasks:
            t.cancel()


# ---------------------------------------------------------------------------
class _UtteranceBuffer:
    def __init__(self, preroll_frames: int) -> None:
        self.preroll: deque[bytes] = deque(maxlen=max(1, preroll_frames))
        self.active = False
        self.frames: list[bytes] = []

    def push(self, pcm: bytes) -> None:
        if self.active:
            self.frames.append(pcm)
        else:
            self.preroll.append(pcm)

    def start(self) -> None:
        if not self.active:
            self.active = True
            self.frames = list(self.preroll)

    def reset(self) -> None:
        self.active = False
        self.frames = []

    def wav(self) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"".join(self.frames))
        return buf.getvalue()


class GroqWhisperASR(ASRBase):
    """Batch Whisper on Groq: transcribes the buffered utterance at each pause."""

    name = "groq-whisper"

    def __init__(self, api_key: str, model: str, language: str, preroll_frames: int) -> None:
        super().__init__()
        from openai import AsyncOpenAI

        self.client = AsyncOpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")
        self.model = model
        self.language = language
        self.buf = _UtteranceBuffer(preroll_frames)
        self._job: asyncio.Task | None = None

    def push_audio(self, pcm: bytes) -> None:
        self.buf.push(pcm)

    def mark_utterance_start(self) -> None:
        self.buf.start()

    async def finalize(self) -> None:
        if self._job and not self._job.done():
            self._job.cancel()
        self._job = asyncio.create_task(self._transcribe(self.buf.wav()))

    async def _transcribe(self, wav: bytes) -> None:
        try:
            r = await self.client.audio.transcriptions.create(
                model=self.model, file=("utt.wav", wav, "audio/wav"), language=self.language,
                response_format="json", temperature=0.0,
            )
            self.on_transcript((r.text or "").strip(), True)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[asr] groq whisper error: {exc!r}")
            self.on_transcript("", True)

    def reset_utterance(self) -> None:
        self.buf.reset()


# ---------------------------------------------------------------------------
class MockASR(ASRBase):
    """Returns the benchmark hint (or a fixed phrase) shortly after finalize()."""

    name = "mock"

    def __init__(self, delay_ms: float = 60.0) -> None:
        super().__init__()
        self.delay = delay_ms / 1000
        self._spoke = False
        self._job: asyncio.Task | None = None

    def mark_utterance_start(self) -> None:
        self._spoke = True

    async def finalize(self) -> None:
        async def emit():
            await asyncio.sleep(self.delay)
            self.on_transcript(self.hint or "What can you see right now?", True)

        if self._job and not self._job.done():
            self._job.cancel()
        self._job = asyncio.create_task(emit())

    def reset_utterance(self) -> None:
        self._spoke = False


class FluxASR(ASRBase):
    """Deepgram Flux (/v2/listen): speech recognition with model-based turn detection.

    Flux reports EagerEndOfTurn (medium confidence: start drafting the reply), TurnResumed
    (the user kept talking: drop the draft) and EndOfTurn (high confidence). The EndOfTurn
    transcript always equals the preceding EagerEndOfTurn transcript unless TurnResumed came
    in between, so a draft started on the eager event can be spoken as soon as EndOfTurn lands.
    """

    name = "deepgram-flux"
    turn_based = True

    def __init__(self, api_key: str, eager: float, eot: float, timeout_ms: int) -> None:
        super().__init__()
        self.url = (
            "wss://api.deepgram.com/v2/listen?model=flux-general-en&encoding=linear16&sample_rate=16000"
            f"&eager_eot_threshold={eager}&eot_threshold={eot}&eot_timeout_ms={timeout_ms}"
        )
        self.headers = {"Authorization": f"Token {api_key}"}
        self.ws = None
        self._out: asyncio.Queue = asyncio.Queue()
        self._tasks: list[asyncio.Task] = []
        self._closed = False

    async def start(self) -> None:
        self._tasks = [asyncio.create_task(self._run())]

    async def _run(self) -> None:
        from websockets.asyncio.client import connect

        backoff = 0.5
        while not self._closed:
            try:
                async with connect(self.url, additional_headers=self.headers, max_size=None) as ws:
                    self.ws, backoff = ws, 0.5
                    sender = asyncio.create_task(self._sender(ws))
                    try:
                        async for msg in ws:
                            if isinstance(msg, str):
                                self._handle(json.loads(msg))
                    finally:
                        sender.cancel()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                print(f"[asr] flux connection error: {exc!r}; reconnecting")
            self.ws = None
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 5)

    async def _sender(self, ws) -> None:
        while True:
            await ws.send(await self._out.get())

    def _handle(self, msg: dict) -> None:
        if msg.get("type") == "Error" or msg.get("type") == "FatalError":
            print(f"[asr] flux error: {msg}")
            return
        if msg.get("type") != "TurnInfo":
            return
        event, text = msg.get("event", ""), (msg.get("transcript") or "").strip()
        self.on_transcript(text, event == "EndOfTurn")
        if event in ("EagerEndOfTurn", "TurnResumed", "EndOfTurn"):
            self.on_turn(event, text)

    def push_audio(self, pcm: bytes) -> None:
        if self.ws is not None:
            self._out.put_nowait(pcm)

    async def close(self) -> None:
        self._closed = True
        try:
            if self.ws is not None:
                await self.ws.send(json.dumps({"type": "CloseStream"}))
        except Exception:
            pass
        for t in self._tasks:
            t.cancel()


class MockTurnASR(ASRBase):
    """Offline stand-in for Flux: energy-based speech/silence with eager and final turn events."""

    name = "mock-turns"
    turn_based = True

    def __init__(self, eager_ms: int = 96, final_ms: int = 288, threshold: float = 600.0) -> None:
        super().__init__()
        self.eager_frames, self.final_frames = eager_ms // 32, final_ms // 32
        self.threshold = threshold
        self._speech = False
        self._silent = 0
        self._eager_sent = False

    def push_audio(self, pcm: bytes) -> None:
        import numpy as np

        loud = float(np.sqrt(np.mean(np.frombuffer(pcm, dtype="<i2").astype(np.float32) ** 2))) > self.threshold
        text = self.hint or "What can you see right now?"
        if loud:
            if self._eager_sent:
                self.on_turn("TurnResumed", text)
            self._speech, self._silent, self._eager_sent = True, 0, False
            return
        if not self._speech:
            return
        self._silent += 1
        if self._silent == self.eager_frames:
            self._eager_sent = True
            self.on_turn("EagerEndOfTurn", text)
        elif self._silent == self.final_frames:
            self.on_transcript(text, True)
            self.on_turn("EndOfTurn", text)
            self._speech, self._eager_sent = False, False


def make_asr(cfg) -> ASRBase:
    if cfg.resolved_turn_detection() == "flux":
        if cfg.resolved_asr() == "mock":
            return MockTurnASR()
        return FluxASR(cfg.deepgram_api_key, cfg.flux_eager_threshold, cfg.flux_eot_threshold, cfg.flux_eot_timeout_ms)
    kind = cfg.resolved_asr()
    preroll = max(1, cfg.preroll_ms // 32)
    if kind == "deepgram":
        return DeepgramASR(cfg.deepgram_api_key, cfg.deepgram_stt_model, cfg.asr_language)
    if kind == "groq":
        return GroqWhisperASR(cfg.groq_api_key, cfg.groq_whisper_model, cfg.asr_language, preroll)
    return MockASR()
