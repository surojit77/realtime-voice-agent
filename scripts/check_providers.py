"""Self-test of every configured provider, with first-token timing (run from the project folder).

    python scripts/check_providers.py
    python scripts/check_providers.py --ping-only       # network distance to each service
    python scripts/check_providers.py --gemini-models gemini-3.8-flash,gemini-3.1-flash-lite --rounds 3

Each vision model gets the same small test image and question; the median time to first
token over --rounds tries is printed, so you can pick the fastest model for your network.
"""
import argparse
import asyncio
import statistics
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings  # noqa: E402
from app.providers.llm import Endpoint, OpenAICompatLLM, describe_error, endpoints, gemini_reasoning  # noqa: E402
from app.providers.tts import make_tts  # noqa: E402
from app.vision.frame_buffer import encode_for_llm  # noqa: E402


async def aiter(items):
    for x in items:
        yield x


async def time_llm(ep: Endpoint, img: str, rounds: int) -> None:
    llm = OpenAICompatLLM(settings, ep)
    msgs = [{"role": "system", "content": "Answer in one short sentence."},
            {"role": "user", "content": [{"type": "text", "text": "What color is the circle?"},
                                         {"type": "image_url", "image_url": {"url": img}}]}]
    ttfts, text = [], ""
    for i in range(rounds):
        t0 = time.perf_counter()
        first, text = None, ""
        try:
            async for tok in llm.stream(msgs):
                first = first or time.perf_counter()
                text += tok
        except Exception as exc:
            print(f"[LLM FAILED] {ep.name}:{ep.model}: {describe_error(exc)}")
            return
        if first:
            ttfts.append(1000 * (first - t0))
        if i < rounds - 1:
            await asyncio.sleep(2)  # stay inside free-tier limits
    if ttfts:
        print(f"[LLM OK] {ep.name}:{ep.model} (reasoning {llm._reasoning or 'default'})  first token median {statistics.median(ttfts):.0f} ms "
              f"(n={len(ttfts)}, includes connection setup on try 1) -> {text.strip()!r}")
    else:
        print(f"[LLM FAILED] {ep.name}:{ep.model}: empty reply")


PING_HOSTS = {"groq": "api.groq.com", "gemini": "generativelanguage.googleapis.com",
              "deepgram": "api.deepgram.com", "cartesia": "api.cartesia.ai"}


async def ping(rounds: int = 5) -> None:
    """Network distance to each service: median TCP connect and TLS handshake times.
    Run it on your laptop and on the cloud server to see how much of the latency is distance."""
    import ssl
    ctx = ssl.create_default_context()
    for name, host in PING_HOSTS.items():
        tcp, tls = [], []
        for _ in range(rounds):
            try:
                t0 = time.perf_counter()
                r, w = await asyncio.wait_for(asyncio.open_connection(host, 443), 5)
                t1 = time.perf_counter()
                w.close()
                r, w = await asyncio.wait_for(asyncio.open_connection(host, 443, ssl=ctx, server_hostname=host), 5)
                t2 = time.perf_counter()
                w.close()
                tcp.append(1000 * (t1 - t0))
                tls.append(1000 * (t2 - t1))
            except Exception as exc:  # noqa: BLE001
                print(f"[PING] {name:9s} {host}: failed ({exc!r})")
                break
        if tcp:
            print(f"[PING] {name:9s} round trip ~{statistics.median(tcp):6.1f} ms   "
                  f"new TLS connection ~{statistics.median(tls):6.1f} ms   ({host})")


async def main(args):
    if args.ping or args.ping_only:
        await ping()
        if args.ping_only:
            return
    print("Providers:", settings.summary())
    print("Keys set: GROQ", bool(settings.llm_api_key), "| GEMINI", bool(settings.gemini_api_key),
          "| LOCAL", settings.local_llm_url or False,
          "| DEEPGRAM", bool(settings.deepgram_api_key), "| CARTESIA", bool(settings.cartesia_api_key))
    from bench.scenes import Scene

    img = encode_for_llm(Scene(shape="circle", color="red").jpeg(), 512, 70)
    if args.list_gemini and settings.gemini_api_key:
        llm = OpenAICompatLLM(settings, endpoints(settings)["gemini"])
        try:
            models = await llm.client.models.list()
            ids = sorted(m.id.removeprefix("models/") for m in models.data if "gemini" in m.id)
            print("Gemini models your key can use:", ", ".join(ids))
        except Exception as exc:
            print(f"[GEMINI] could not list models: {describe_error(exc)}")
    eps = list(endpoints(settings).values())
    if args.gemini_models and settings.gemini_api_key:
        base = endpoints(settings)["gemini"]
        eps = [e for e in eps if e.name != "gemini"] + [
            replace(base, model=m.strip(), reasoning_effort=gemini_reasoning(m.strip(), settings.gemini_reasoning_effort))
            for m in args.gemini_models.split(",")]
    if not eps:
        print("[LLM] no GROQ_API_KEY, GEMINI_API_KEY or LOCAL_LLM_URL set: the mock model will be used")
    for ep in eps:
        await time_llm(ep, img, args.rounds)

    try:
        tts = make_tts(settings)
        t0 = time.perf_counter()
        await asyncio.wait_for(tts.start(), 10)
        t1 = time.perf_counter()
        first, nbytes = None, 0

        async def run():
            nonlocal first, nbytes
            async for pcm in tts.synth(1, aiter(["Hello, this is a test. "])):
                first = first or time.perf_counter()
                nbytes += len(pcm)

        await asyncio.wait_for(run(), 15)
        if nbytes:
            print(f"[TTS OK] {tts.name}: connect {1000 * (t1 - t0):.0f} ms, first audio "
                  f"{1000 * (first - t1):.0f} ms after text, {nbytes} bytes")
        else:
            print(f"[TTS FAILED] {tts.name}: connected but returned no audio (check voice/model/key)")
        await tts.close()
    except Exception as exc:
        print(f"[TTS FAILED] {exc!r}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--gemini-models", default="", help="comma-separated Gemini model IDs to compare")
    ap.add_argument("--ping", action="store_true", help="also measure network round trips to each service")
    ap.add_argument("--ping-only", action="store_true", help="only measure network round trips")
    ap.add_argument("--list-gemini", action="store_true", help="print the Gemini model IDs available to your key")
    asyncio.run(main(ap.parse_args()))
