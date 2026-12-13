"""Streaming text-to-speech back-ends.

Interface: ``synth(turn_id, text_chunks)`` is an async generator that consumes an
async iterator of text chunks (phrases from the LLM, as they are produced) and
yields raw PCM16 mono audio at ``sample_rate`` as soon as the provider sends it.
Text sending and audio receiving run concurrently, so the first phrase is being
spoken while the LLM is still writing the rest. ``cancel()`` stops generation
immediately (barge-in).

Connections are opened once per session and re-used (and re-opened while the
user is still speaking if they dropped), so no TLS handshake sits on the
critical path.
"""
from __future__ import annotations

import asyncio
import base64
import json
import math
import uuid
from typing import AsyncIterator

import numpy as np


def _end_on_error(task: asyncio.Task, q: asyncio.Queue) -> None:
    """If sending text fails (e.g. the LLM errored), end the audio stream instead of hanging."""
    if not task.cancelled() and task.exception() is not None:
        q.put_nowait(None)


async def _drain(q: asyncio.Queue, send_task: asyncio.Task, idle_s: float = 4.0):
    """Yield audio until the end marker. Once all text has been sent, give up after
    ``idle_s`` without audio, so a provider that never says "done" can't stall a turn."""
    while True:
        try:
            item = await asyncio.wait_for(q.get(), idle_s if send_task.done() else 30.0)
        except asyncio.TimeoutError:
            print("[tts] no audio from provider; ending turn")
            return
        if item is None:
            return
        yield item


class TTSBase:
    name = "base"

    def __init__(self, sample_rate: int) -> None:
        self.sample_rate = sample_rate

    async def start(self) -> None: ...
    async def ensure_connected(self) -> None: ...
    async def close(self) -> None: ...
    async def cancel(self) -> None: ...

    def cancel_nowait(self) -> None:
        """Stop synthesis without waiting on the network: local state now, provider message in the background."""
        asyncio.get_running_loop().create_task(self.cancel())

    def synth(self, turn_id: int, chunks: AsyncIterator[str]) -> AsyncIterator[bytes]:  # pragma: no cover
        raise NotImplementedError


# ---------------------------------------------------------------------------
class DeepgramTTS(TTSBase):
    """Deepgram Aura over /v1/speak WebSocket: Speak + Flush per phrase, Clear to cancel."""

    name = "deepgram-aura"

    def __init__(self, api_key: str, model: str, sample_rate: int, probe: int = 0) -> None:
        super().__init__(sample_rate)
        self.probe = probe  # >1: at session start, open this many connections and keep the fastest
        self.probe_ms: list[int] = []
        self.url = (
            f"wss://api.deepgram.com/v1/speak?model={model}&encoding=linear16&sample_rate={sample_rate}"
        )
        self.headers = {"Authorization": f"Token {api_key}"}
        self.ws = None
        self._reader: asyncio.Task | None = None
        self._lock = asyncio.Lock()
        self._q: asyncio.Queue | None = None
        self._sent = 0
        self._flushed = 0
        self._done_sending = False
        self._dropping = False
        self._cleared = asyncio.Event()
        self._cleared.set()

    async def start(self) -> None:
        if self.probe > 1:
            try:
                await self._probe_connect(self.probe)
                return
            except Exception as exc:  # noqa: BLE001 - fall back to a plain connection
                print(f"[tts] deepgram probe failed ({exc!r}); using one connection")
        await self.ensure_connected()

    async def _probe_connect(self, n: int) -> None:
        """Open ``n`` connections at once, time a two-character test phrase on each and keep the
        one that answers first. Deepgram's first audio was either about 48 or about 130 ms in the
        13 December runs; this picks the fast one if the difference is per connection."""
        import time
        from websockets.asyncio.client import connect

        async def one():
            ws = await connect(self.url, additional_headers=self.headers, max_size=None)
            try:
                t0 = time.perf_counter()
                await ws.send(json.dumps({"type": "Speak", "text": "Hi."}))
                await ws.send(json.dumps({"type": "Flush"}))
                first = None
                async for msg in ws:  # read the test audio until Deepgram confirms the flush
                    if isinstance(msg, bytes):
                        if first is None:
                            first = time.perf_counter() - t0
                    elif json.loads(msg).get("type") == "Flushed":
                        break
                if first is None:
                    raise RuntimeError("no test audio")
                return first, ws
            except BaseException:
                await ws.close()
                raise

        results = await asyncio.gather(*(asyncio.wait_for(one(), 5.0) for _ in range(n)), return_exceptions=True)
        ok = sorted((r for r in results if not isinstance(r, BaseException)), key=lambda r: r[0])
        if not ok:
            raise RuntimeError(f"all {n} probe connections failed: {results[0]!r}")
        for _, extra in ok[1:]:
            asyncio.create_task(extra.close())
        self.probe_ms = [round(t * 1000) for t, _ in ok]
        print(f"[tts] deepgram probe: test phrase first audio {self.probe_ms} ms; keeping the fastest")
        async with self._lock:
            self.ws = ok[0][1]
            self._reader = asyncio.create_task(self._read(self.ws))

    async def ensure_connected(self) -> None:
        from websockets.asyncio.client import connect
        from websockets.protocol import State

        async with self._lock:
            if self.ws is not None and self.ws.state is State.OPEN:
                return
            self.ws = await connect(self.url, additional_headers=self.headers, max_size=None)
            self._reader = asyncio.create_task(self._read(self.ws))

    async def _read(self, ws) -> None:
        try:
            async for msg in ws:
                if isinstance(msg, bytes):
                    if not self._dropping and self._q is not None:
                        self._q.put_nowait(msg)
                    continue
                data = json.loads(msg)
                kind = data.get("type")
                if kind == "Flushed" and not self._dropping:
                    self._flushed += 1
                    self._maybe_end()
                elif kind == "Cleared":
                    self._dropping = False
                    self._cleared.set()
                elif kind in ("Error", "Warning"):
                    print(f"[tts] deepgram {kind}: {data}")
        except Exception as exc:
            print(f"[tts] deepgram connection closed: {exc!r}")
        finally:
            self._dropping = False
            self._cleared.set()
            if self._q is not None:
                self._q.put_nowait(None)

    def _maybe_end(self) -> None:
        if self._done_sending and self._flushed >= self._sent and self._q is not None:
            self._q.put_nowait(None)

    async def synth(self, turn_id: int, chunks: AsyncIterator[str]) -> AsyncIterator[bytes]:
        await self.ensure_connected()
        try:
            await asyncio.wait_for(self._cleared.wait(), 0.5)
        except asyncio.TimeoutError:
            self._dropping = False
        q: asyncio.Queue = asyncio.Queue()
        self._q, self._sent, self._flushed, self._done_sending = q, 0, 0, False
        ws = self.ws

        async def sender():
            async for text in chunks:
                await ws.send(json.dumps({"type": "Speak", "text": text}))
                await ws.send(json.dumps({"type": "Flush"}))
                self._sent += 1
            self._done_sending = True
            self._maybe_end()

        send_task = asyncio.create_task(sender())
        send_task.add_done_callback(lambda t: _end_on_error(t, q))
        try:
            async for item in _drain(q, send_task):
                yield item
            if self._q is q and send_task.done() and not send_task.cancelled() and send_task.exception():
                raise send_task.exception()
        finally:
            send_task.cancel()
            if self._q is q:
                self._q = None

    async def cancel(self) -> None:
        sent = self._cancel_local()
        if sent:
            await self._send_clear()

    def cancel_nowait(self) -> None:
        if self._cancel_local():
            asyncio.get_running_loop().create_task(self._send_clear())

    def _cancel_local(self) -> bool:
        if self._q is None:
            return False
        self._dropping = True
        self._cleared.clear()
        q, self._q = self._q, None
        q.put_nowait(None)
        return True

    async def _send_clear(self) -> None:
        try:
            await self.ws.send(json.dumps({"type": "Clear"}))
        except Exception:
            self._dropping = False
            self._cleared.set()

    async def close(self) -> None:
        if self.ws is not None:
            try:
                await self.ws.send(json.dumps({"type": "Close"}))
                await self.ws.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
class CartesiaTTS(TTSBase):
    """Cartesia Sonic over WebSocket using contexts + continuations (lowest TTFB)."""

    name = "cartesia"

    def __init__(self, api_key: str, model: str, voice_id: str, version: str, sample_rate: int) -> None:
        super().__init__(sample_rate)
        self.url = f"wss://api.cartesia.ai/tts/websocket?cartesia_version={version}"
        self.headers = {"X-API-Key": api_key, "Cartesia-Version": version}
        self.model, self.voice_id = model, voice_id
        self.ws = None
        self._lock = asyncio.Lock()
        self._queues: dict[str, asyncio.Queue] = {}
        self._ctx: str | None = None

    async def start(self) -> None:
        await self.ensure_connected()

    async def ensure_connected(self) -> None:
        from websockets.asyncio.client import connect
        from websockets.protocol import State

        async with self._lock:
            if self.ws is not None and self.ws.state is State.OPEN:
                return
            self.ws = await connect(self.url, additional_headers=self.headers, max_size=None)
            asyncio.create_task(self._read(self.ws))

    async def _read(self, ws) -> None:
        try:
            async for msg in ws:
                data = json.loads(msg)
                q = self._queues.get(data.get("context_id", ""))
                if q is None:
                    continue  # cancelled or stale context
                kind = data.get("type")
                if kind == "chunk" and data.get("data"):
                    q.put_nowait(base64.b64decode(data["data"]))
                if kind == "error":
                    print(f"[tts] cartesia error: {data}")
                if kind in ("done", "error") or data.get("done"):
                    q.put_nowait(None)
        except Exception as exc:
            print(f"[tts] cartesia connection closed: {exc!r}")
        finally:
            for q in self._queues.values():
                q.put_nowait(None)

    def _msg(self, ctx: str, text: str, cont: bool) -> str:
        return json.dumps({
            "model_id": self.model,
            "transcript": text,
            "voice": {"mode": "id", "id": self.voice_id},
            "language": "en",
            "context_id": ctx,
            "output_format": {"container": "raw", "encoding": "pcm_s16le", "sample_rate": self.sample_rate},
            "continue": cont,
        })

    async def synth(self, turn_id: int, chunks: AsyncIterator[str]) -> AsyncIterator[bytes]:
        await self.ensure_connected()
        ctx = f"turn{turn_id}-{uuid.uuid4().hex[:8]}"
        q: asyncio.Queue = asyncio.Queue()
        self._queues[ctx], self._ctx = q, ctx
        ws = self.ws

        async def sender():
            sent = False
            async for text in chunks:
                await ws.send(self._msg(ctx, text, True))
                sent = True
            if sent:
                await ws.send(self._msg(ctx, "", False))
            else:
                q.put_nowait(None)  # the model produced no text

        send_task = asyncio.create_task(sender())
        send_task.add_done_callback(lambda t: _end_on_error(t, q))
        try:
            async for item in _drain(q, send_task):
                yield item
            if send_task.done() and not send_task.cancelled() and send_task.exception():
                raise send_task.exception()
        finally:
            send_task.cancel()
            self._queues.pop(ctx, None)

    async def cancel(self) -> None:
        ctx = self._cancel_local()
        if ctx:
            await self._send_cancel(ctx)

    def cancel_nowait(self) -> None:
        ctx = self._cancel_local()
        if ctx:
            asyncio.get_running_loop().create_task(self._send_cancel(ctx))

    def _cancel_local(self) -> str | None:
        ctx, self._ctx = self._ctx, None
        if ctx and ctx in self._queues:
            self._queues.pop(ctx).put_nowait(None)  # later audio for this context is dropped
            return ctx
        return None

    async def _send_cancel(self, ctx: str) -> None:
        try:
            await self.ws.send(json.dumps({"context_id": ctx, "cancel": True}))
        except Exception:
            pass

    async def close(self) -> None:
        if self.ws is not None:
            await self.ws.close()


# ---------------------------------------------------------------------------
class MockTTS(TTSBase):
    """Synthesises a vowel-like tone, ~70 ms per character, faster than real time."""

    name = "mock"

    def __init__(self, sample_rate: int, ttfb_ms: float = 80.0) -> None:
        super().__init__(sample_rate)
        self.ttfb = ttfb_ms / 1000
        self._cancelled = False

    async def synth(self, turn_id: int, chunks: AsyncIterator[str]) -> AsyncIterator[bytes]:
        self._cancelled = False
        first = True
        async for text in chunks:
            if first:
                await asyncio.sleep(self.ttfb)
                first = False
            n = int(self.sample_rate * 0.065 * max(1, len(text)))
            t = np.arange(n) / self.sample_rate
            env = 0.5 + 0.5 * np.sin(2 * math.pi * 4 * t)
            wave = (0.18 * env * (np.sin(2 * math.pi * 180 * t) + 0.5 * np.sin(2 * math.pi * 360 * t)))
            pcm = (wave * 32767).astype("<i2").tobytes()
            step = int(self.sample_rate * 0.04) * 2  # 40 ms chunks
            for i in range(0, len(pcm), step):
                if self._cancelled:
                    return
                yield pcm[i : i + step]
                await asyncio.sleep(0.01)  # 4x real time

    async def cancel(self) -> None:
        self._cancelled = True

    def cancel_nowait(self) -> None:
        self._cancelled = True


def make_tts(cfg) -> TTSBase:
    kind = cfg.resolved_tts()
    if kind == "cartesia":
        return CartesiaTTS(cfg.cartesia_api_key, cfg.cartesia_model, cfg.cartesia_voice_id,
                           cfg.cartesia_version, cfg.tts_sample_rate)
    if kind == "deepgram":
        return DeepgramTTS(cfg.deepgram_api_key, cfg.deepgram_tts_model, cfg.tts_sample_rate,
                           probe=cfg.tts_probe_connections)
    return MockTTS(cfg.tts_sample_rate)
