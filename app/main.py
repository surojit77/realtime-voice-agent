"""HTTP + WebSocket transport (Phase 1).

Wire protocol on ``/ws`` (little-endian):

client -> server
  binary  0x01 | u32 seq | 512 x int16 PCM @ 16 kHz mono      (one 32 ms mic frame)
  binary  0x02 | u32 seq | JPEG bytes                          (one camera frame)
  text    {"type": "ping" | "hint" | "reset" | "playback", ...}

server -> client
  binary  0x10 | u32 turn | u32 chunk | int16 PCM @ TTS_SAMPLE_RATE mono
  text    ready, state, transcript, turn_start, agent_text, turn_end, interrupt,
          metrics, video_config, vision_stats, pong, error
"""
from __future__ import annotations

import asyncio
import json
import os
import struct
import uuid
from urllib.parse import urlparse
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .config import ROOT, settings
from .output import OutputChannel
from .providers.llm import make_llm
from .session import Session

AUDIO_IN, VIDEO_IN = 0x01, 0x02
WEB = Path(ROOT) / "web"

state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    llm = make_llm(settings)
    state["llm"] = llm
    print(f"[server] providers: {settings.summary()}")
    asyncio.create_task(llm.warmup())
    yield
    for peer in list(peers):
        await peer.close()


app = FastAPI(title="Real-time multimodal voice agent", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/")
async def index():
    return FileResponse(WEB / "index.html")


peers: set = set()


@app.post("/rtc/offer")
async def rtc_offer(request: Request):
    """WebRTC signalling: browser offer in, server answer out (non-trickle ICE)."""
    if not origin_allowed(request.headers.get("origin"), request.headers):
        return JSONResponse({"error": "origin not allowed"}, status_code=403)
    try:
        from .rtc import RtcPeer
    except ImportError:
        return JSONResponse({"error": "WebRTC needs aiortc: pip install aiortc"}, status_code=501)
    body = await request.json()
    peer = RtcPeer()
    peers.add(peer)
    peer.pc.on("connectionstatechange", lambda: peers.discard(peer)
               if peer.pc.connectionState in ("failed", "closed") else None)
    return JSONResponse(await peer.answer(body["sdp"], body["type"], state["llm"]))


@app.get("/favicon.ico")
async def favicon():
    return Response(status_code=204)


@app.get("/health")
async def health():
    return JSONResponse({"ok": True, "config": settings.summary()})


def origin_allowed(origin: str | None, headers=None) -> bool:
    """Browsers send an Origin header: only pages served by this server itself, from this machine,
    or listed in ALLOWED_ORIGINS may open a session. Non-browser clients (the benchmark) send none.
    Same-origin covers proxies such as GitHub Codespaces port forwarding (Host / X-Forwarded-Host)."""
    if not origin:
        return True
    host = (urlparse(origin).hostname or "").lower()
    if host in ("localhost", "127.0.0.1", "::1"):
        return True
    extra = [o.strip() for o in settings.allowed_origins.split(",") if o.strip()]
    cs, dom = os.environ.get("CODESPACE_NAME"), os.environ.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN")
    if cs and dom:  # GitHub Codespaces: the forwarded address of this server's port
        extra.append(f"https://{cs}-{os.environ.get('PORT', '8000')}.{dom}")
    if origin in extra:
        return True
    if headers is not None:
        served_as = {(urlparse("//" + h.strip()).hostname or "").lower()
                     for name in ("host", "x-forwarded-host")
                     for h in (headers.get(name) or "").split(",") if h.strip()}
        if host in served_as:
            return True
    return False


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    if not origin_allowed(ws.headers.get("origin"), ws.headers):
        await ws.close(code=1008)
        return
    await ws.accept()
    out = OutputChannel(ws.send_bytes, ws.send_text)
    out.start()
    session = Session(settings, state["llm"], out, uuid.uuid4().hex[:8])
    await session.start()
    try:
        while True:
            msg = await ws.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            data = msg.get("bytes")
            if data:
                if len(data) < 5:
                    continue
                kind = data[0]
                (seq,) = struct.unpack_from("<I", data, 1)
                if kind == AUDIO_IN:
                    session.on_audio(seq, data[5:])
                elif kind == VIDEO_IN:
                    session.on_video(seq, data[5:])
            elif msg.get("text"):
                try:
                    session.on_control(json.loads(msg["text"]))
                except json.JSONDecodeError:
                    pass
    except WebSocketDisconnect:
        pass
    finally:
        await session.close()
        await out.close()
