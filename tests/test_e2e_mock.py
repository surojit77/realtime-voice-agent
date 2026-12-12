"""Spins up the server with mock providers and drives it with the benchmark client."""
import asyncio
import os
import shutil
import socket
import subprocess
import sys
import time

import pytest

from app.config import ROOT

pytestmark = pytest.mark.skipif(not shutil.which("espeak-ng") and not os.environ.get("DEEPGRAM_API_KEY"),
                                reason="needs espeak-ng (or a Deepgram key) to synthesise test speech")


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
    yield f"ws://127.0.0.1:{port}/ws"
    p.terminate()


def test_turn_and_barge_in(server):
    from bench.run_benchmark import BenchClient
    from bench.scenarios import BY_ID

    async def run():
        c = BenchClient(server)
        await c.start()
        r1 = await c.run(BY_ID["shape_color"])
        r2 = await c.run(BY_ID["barge_in"])
        await c.stop()
        return r1, r2

    r1, r2 = asyncio.run(run())
    assert "error" not in r1, r1
    assert 0 < r1["ttfab_ms"] < 1000
    assert r1["server"]["images"] >= 1
    assert "error" not in r2, r2
    assert r2["barge_in_ms"] < 150
    assert r2.get("barge_pause_ms", 999) < 150, "stage 1 should pause the voice almost at once"
    assert r2["server"]["barge_in"]["detect_to_cancel_ms"] < 50
