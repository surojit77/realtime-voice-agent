"""Event types and a tiny asyncio pub/sub bus.

Audio and control events use unbounded queues: every audio frame must reach the VAD and
ASR in order, and the audio loop warns if it falls more than 320 ms behind. Camera frames
use a small bounded queue that drops the oldest frame when full.

Ingestion (transport), perception (VAD, ASR, vision), the turn manager and the
response pipeline never call each other directly for streaming data: they publish
events on the session's bus and consume the ones they care about from their own
queue. That keeps the stages decoupled and lets each run at its own pace.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any


def now() -> float:
    """Monotonic clock in seconds. All server-side latency maths uses this."""
    return time.perf_counter()


# ---------------------------------------------------------------------------
# Ingestion events
@dataclass(slots=True)
class AudioFrame:
    seq: int  # client-side sequence number (lets the client compute exact latencies)
    pcm: bytes  # 16 kHz mono int16, 512 samples (32 ms)
    t: float = field(default_factory=now)


@dataclass(slots=True)
class VideoFrame:
    seq: int
    jpeg: bytes
    t: float = field(default_factory=now)


# ---------------------------------------------------------------------------
# Perception events
@dataclass(slots=True)
class SpeechStarted:
    onset_seq: int  # first voiced frame of the run that triggered detection
    onset_t: float  # arrival time of that frame
    resumed: bool = False  # speech came back during a pause (same utterance)
    t: float = field(default_factory=now)  # detection time


@dataclass(slots=True)
class SpeechPaused:
    """First non-speech frame after speech: the user *may* have finished."""

    last_voiced_seq: int
    last_voiced_t: float  # arrival time of the last voiced frame = "user finished" timestamp
    t: float = field(default_factory=now)


@dataclass(slots=True)
class Transcript:
    text: str
    is_final: bool  # True once the ASR has flushed everything up to the latest pause
    t: float = field(default_factory=now)


@dataclass(slots=True)
class Event:
    """Generic event, used for low-volume control signals."""

    name: str
    data: dict[str, Any] = field(default_factory=dict)
    t: float = field(default_factory=now)


class EventBus:
    """Fan-out bus: every subscriber gets its own unbounded queue."""

    def __init__(self) -> None:
        self._subs: list[tuple[tuple[type, ...], asyncio.Queue]] = []
        self.dropped = 0

    def subscribe(self, *types: type, maxsize: int = 0) -> asyncio.Queue:
        """maxsize > 0 bounds the queue; when it is full the OLDEST item is dropped
        (right for camera frames: a stale frame is worth less than a new one)."""
        q: asyncio.Queue = asyncio.Queue(maxsize=maxsize)
        self._subs.append((types, q))
        return q

    def publish(self, evt: Any) -> None:
        for types, q in self._subs:
            if not types or isinstance(evt, types):
                if q.full():
                    q.get_nowait()
                    self.dropped += 1
                q.put_nowait(evt)
