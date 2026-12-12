"""Rendering side of the pipeline: a single writer task owns the client socket.

Everything the server sends (audio chunks, events, metrics) goes through this
queue so producers never block on the network. ``clear_audio()`` drops any audio
that hasn't been written yet, which is what lets an interrupt jump the queue.
"""
from __future__ import annotations

import asyncio
import json
import struct
from collections import deque
from typing import Awaitable, Callable

AUDIO_OUT = 0x10


class OutputChannel:
    def __init__(self, send_bytes: Callable[[bytes], Awaitable], send_text: Callable[[str], Awaitable]) -> None:
        self._send_bytes = send_bytes
        self._send_text = send_text
        self._q: deque = deque()
        self._wake = asyncio.Event()
        self._task: asyncio.Task | None = None
        self.closed = False

    def start(self) -> None:
        self._task = asyncio.create_task(self._writer())

    async def _writer(self) -> None:
        try:
            while True:
                while not self._q:
                    self._wake.clear()
                    await self._wake.wait()
                kind, payload = self._q.popleft()
                if kind == "a":
                    await self._send_bytes(payload)
                else:
                    await self._send_text(payload)
        except asyncio.CancelledError:
            raise
        except Exception:
            self.closed = True  # client went away

    def send_json(self, obj: dict) -> None:
        if not self.closed:
            self._q.append(("j", json.dumps(obj, separators=(",", ":"))))
            self._wake.set()

    def send_json_urgent(self, obj: dict) -> None:
        """Put a control message ahead of everything queued (pause, interrupt)."""
        if not self.closed:
            self._q.appendleft(("j", json.dumps(obj, separators=(",", ":"))))
            self._wake.set()

    def send_audio(self, turn_id: int, idx: int, pcm: bytes) -> None:
        if not self.closed:
            self._q.append(("a", struct.pack("<BII", AUDIO_OUT, turn_id, idx) + pcm))
            self._wake.set()

    def clear_audio(self) -> int:
        before = len(self._q)
        self._q = deque(item for item in self._q if item[0] != "a")
        return before - len(self._q)

    async def close(self) -> None:
        if self._task:
            self._task.cancel()
