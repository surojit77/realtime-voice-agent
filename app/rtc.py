"""WebRTC transport (Phase 1 option), alongside the WebSocket one.

* Microphone: a real WebRTC audio track (Opus, jitter buffer, packet-loss concealment,
  and the browser's echo cancellation works best on WebRTC playback). The server
  resamples it to 16 kHz mono and feeds the same 32 ms frames to the Session.
* Agent voice: a server audio track fed from the TTS stream, paced in real time.
  An interrupt empties its buffer, so playback stops within one 20 ms packet plus the
  browser's jitter buffer.
* Camera JPEGs and all JSON control/metrics messages: one ordered data channel,
  using exactly the same message format as the WebSocket transport.

Signalling is a single HTTP POST (/rtc/offer) with non-trickle ICE, enough for
localhost and LAN use. Set RTC_ICE_SERVERS (comma-separated STUN/TURN URLs) for others.
"""
from __future__ import annotations

import asyncio
import fractions
import json
import struct
import time
import uuid
from collections import deque

import numpy as np

from .config import settings
from .output import OutputChannel
from .session import Session

OUT_RATE = 48000
PTIME = 0.02  # 20 ms packets
SAMPLES = int(OUT_RATE * PTIME)


def _resample_linear(x: np.ndarray, src: int, dst: int) -> np.ndarray:
    if src == dst or len(x) == 0:
        return x
    n = int(round(len(x) * dst / src))
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)


class TTSTrack:
    """aiortc audio track that plays queued TTS audio and silence in between."""

    kind = "audio"

    def __init__(self, in_rate: int, on_drained) -> None:
        from aiortc.mediastreams import MediaStreamTrack

        class _Track(MediaStreamTrack):
            kind = "audio"

            def __init__(inner):
                super().__init__()

            async def recv(inner):
                return await self._next_frame()

        self.track = _Track()
        self.in_rate = in_rate
        self.buf: deque[np.ndarray] = deque()
        self.pending = np.zeros(0, dtype=np.int16)
        self.playing = False
        self.paused = False
        self.on_drained = on_drained
        self._start: float | None = None
        self._pts = 0

    def push(self, pcm16: bytes) -> None:
        x = np.frombuffer(pcm16, dtype="<i2").astype(np.float32)
        self.buf.append(np.clip(_resample_linear(x, self.in_rate, OUT_RATE), -32768, 32767).astype(np.int16))

    def flush(self) -> None:
        self.buf.clear()
        self.pending = np.zeros(0, dtype=np.int16)
        self.playing = False
        self.paused = False

    async def _next_frame(self):
        import av

        if self._start is None:
            self._start = time.time()
        else:  # pace in real time, as aiortc's own audio tracks do
            wait = self._start + self._pts / OUT_RATE - time.time()
            if wait > 0:
                await asyncio.sleep(wait)
        if self.paused:  # barge-in stage 1: hold the queued voice, send silence
            frame = av.AudioFrame.from_ndarray(np.zeros((1, SAMPLES), dtype=np.int16), format="s16", layout="mono")
            frame.sample_rate, frame.pts = OUT_RATE, self._pts
            frame.time_base = fractions.Fraction(1, OUT_RATE)
            self._pts += SAMPLES
            return frame
        while len(self.pending) < SAMPLES and self.buf:
            self.pending = np.concatenate([self.pending, self.buf.popleft()])
        if len(self.pending) >= SAMPLES:
            chunk, self.pending = self.pending[:SAMPLES], self.pending[SAMPLES:]
            self.playing = True
        else:
            chunk = np.concatenate([self.pending, np.zeros(SAMPLES - len(self.pending), dtype=np.int16)])
            self.pending = np.zeros(0, dtype=np.int16)
            if self.playing:
                self.playing = False
                self.on_drained()
        frame = av.AudioFrame.from_ndarray(chunk.reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate = OUT_RATE
        frame.pts = self._pts
        frame.time_base = fractions.Fraction(1, OUT_RATE)
        self._pts += SAMPLES
        return frame


class RtcPeer:
    """One browser connection: peer connection + Session."""

    def __init__(self) -> None:
        from aiortc import RTCConfiguration, RTCIceServer, RTCPeerConnection

        ice = [RTCIceServer(urls=u.strip()) for u in settings.rtc_ice_servers.split(",") if u.strip()]
        self.pc = RTCPeerConnection(RTCConfiguration(iceServers=ice))
        self.channel = None
        self.channel_open = asyncio.Event()
        self.session: Session | None = None
        self.tts_track = TTSTrack(settings.tts_sample_rate, self._drained)
        self._tasks: list[asyncio.Task] = []
        self._seq = 0
        self._current_turn = 0

        @self.pc.on("datachannel")
        def on_datachannel(ch):
            self.channel = ch

            @ch.on("message")
            def on_message(msg):
                if isinstance(msg, (bytes, bytearray)):
                    if len(msg) > 5 and msg[0] == 0x02 and self.session:
                        (seq,) = struct.unpack_from("<I", msg, 1)
                        self.session.on_video(seq, bytes(msg[5:]))
                elif self.session:
                    try:
                        self.session.on_control(json.loads(msg))
                    except json.JSONDecodeError:
                        pass

            if ch.readyState == "open":
                self.channel_open.set()
            ch.on("open", lambda: self.channel_open.set())

        @self.pc.on("track")
        def on_track(track):
            if track.kind == "audio":
                self._tasks.append(asyncio.create_task(self._pump_mic(track)))

        @self.pc.on("connectionstatechange")
        async def on_state():
            if self.pc.connectionState in ("failed", "closed"):
                await self.close()

    def _drained(self) -> None:
        if self.session:
            self.session.on_control({"type": "playback", "event": "drained", "turn": self._current_turn})

    async def _pump_mic(self, track) -> None:
        """WebRTC audio (48 kHz Opus) -> 16 kHz mono int16 -> 32 ms frames -> Session."""
        import av

        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        acc = np.zeros(0, dtype=np.int16)
        try:
            while True:
                frame = await track.recv()
                for out in resampler.resample(frame):
                    acc = np.concatenate([acc, out.to_ndarray().reshape(-1).astype(np.int16)])
                while len(acc) >= 512 and self.session:
                    self._seq += 1
                    self.session.on_audio(self._seq, acc[:512].astype("<i2").tobytes())
                    acc = acc[512:]
        except Exception:
            pass  # track ended

    async def _send_text(self, text: str) -> None:
        await self.channel_open.wait()
        if '"type":"interrupt"' in text:
            self.tts_track.flush()  # stop the agent's voice at the source
        elif '"type":"pause"' in text:
            self.tts_track.paused = True
        elif '"type":"resume"' in text:
            self.tts_track.paused = False
        self.channel.send(text)

    async def _send_bytes(self, data: bytes) -> None:
        if data and data[0] == 0x10:  # agent audio: goes out on the media track, not the data channel
            _, turn, _idx = struct.unpack_from("<BII", data)
            self._current_turn = turn
            self.tts_track.push(data[9:])

    async def answer(self, offer_sdp: str, offer_type: str, llm) -> dict:
        from aiortc import RTCSessionDescription

        out = OutputChannel(self._send_bytes, self._send_text)
        out.start()
        self.session = Session(settings, llm, out, uuid.uuid4().hex[:8])
        self.session.transport = "webrtc"
        await self.pc.setRemoteDescription(RTCSessionDescription(sdp=offer_sdp, type=offer_type))
        self.pc.addTrack(self.tts_track.track)  # after the offer, so it rides the browser's audio transceiver
        await self.pc.setLocalDescription(await self.pc.createAnswer())
        self._tasks.append(asyncio.create_task(self._start_session()))
        return {"sdp": self.pc.localDescription.sdp, "type": self.pc.localDescription.type}

    async def _start_session(self) -> None:
        await self.channel_open.wait()
        await self.session.start()

    async def close(self) -> None:
        for t in self._tasks:
            t.cancel()
        if self.session:
            await self.session.close()
            self.session = None
        await self.pc.close()
