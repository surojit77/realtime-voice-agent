"""WebRTC transport: a Python aiortc peer connects like the browser and gets the session's ready message."""
import asyncio
import json
import os
import socket
import subprocess
import sys
import time

import pytest

from app.config import ROOT

aiortc = pytest.importorskip("aiortc")


@pytest.fixture(scope="module")
def server():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "ASR_PROVIDER": "mock", "LLM_PROVIDER": "mock", "TTS_PROVIDER": "mock",
           "METRICS_DIR": "/tmp/rtva-test-logs"}
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
                         cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2.5)
    yield f"http://127.0.0.1:{port}"
    p.terminate()


def test_webrtc_session_ready(server):
    import httpx
    from aiortc import RTCPeerConnection, RTCSessionDescription
    from aiortc.mediastreams import AudioStreamTrack

    async def run():
        pc = RTCPeerConnection()
        pc.addTrack(AudioStreamTrack())  # silence, like a muted mic
        ch = pc.createDataChannel("ctl")
        got: asyncio.Future = asyncio.get_running_loop().create_future()
        remote_audio = asyncio.Event()

        @ch.on("message")
        def on_message(msg):
            if isinstance(msg, str) and not got.done() and json.loads(msg).get("type") == "ready":
                got.set_result(json.loads(msg))

        pc.on("track", lambda track: remote_audio.set() if track.kind == "audio" else None)
        await pc.setLocalDescription(await pc.createOffer())
        async with httpx.AsyncClient() as c:
            r = await c.post(server + "/rtc/offer", json={"sdp": pc.localDescription.sdp,
                                                          "type": pc.localDescription.type})
        r.raise_for_status()
        await pc.setRemoteDescription(RTCSessionDescription(**r.json()))
        ready = await asyncio.wait_for(got, 10)
        await asyncio.wait_for(remote_audio.wait(), 5)
        await pc.close()
        return ready

    ready = asyncio.run(run())
    assert ready["transport"] == "webrtc"


def test_webrtc_rejects_foreign_origin(server):
    import httpx

    r = httpx.post(server + "/rtc/offer", json={"sdp": "", "type": "offer"},
                   headers={"Origin": "https://evil.example.com"})
    assert r.status_code == 403
