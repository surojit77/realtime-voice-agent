import asyncio
import io

import numpy as np
import pytest
from PIL import Image

from app.audio.vad import EnergyVAD, SileroVAD, SpeechSegmenter
from app.chunker import phrase_chunks
from app.config import ROOT, Settings
from app.output import OutputChannel
from app.session import looks_incomplete
from app.vision.frame_buffer import FrameBuffer
from bench.scenes import Scene


async def _aiter(items):
    for x in items:
        yield x


def collect(tokens):
    async def run():
        return [p async for p in phrase_chunks(_aiter(tokens))]
    return asyncio.run(run())


def test_chunker_cuts_first_clause_early_then_sentences():
    toks = "Sure, the card shows the number seven. It is blue with white text. Anything else?".split(" ")
    phrases = collect([t + " " for t in toks])
    assert phrases[0].strip() == "Sure, the card shows the number seven." or len(phrases[0].split()) <= 7
    assert "".join(phrases).split() == " ".join(toks).split()


def test_chunker_strips_markdown():
    assert "*" not in "".join(collect(["**Red** ", "circle."]))


def test_segmenter_start_pause_resume():
    seg = SpeechSegmenter(0.5, 0.35, 3)
    probs = [0.1, 0.9, 0.9, 0.9, 0.9, 0.1, 0.1, 0.9, 0.9, 0.9]
    outs = [seg.update(p, i, i * 0.032) for i, p in enumerate(probs)]
    assert outs[3].started and outs[3].onset_seq == 1
    assert outs[5].paused and outs[5].last_voiced_seq == 4
    assert outs[9].resumed


def test_segmenter_ignores_short_click():
    seg = SpeechSegmenter(0.5, 0.35, 3)
    outs = [seg.update(p, i, 0) for i, p in enumerate([0.9, 0.9, 0.1, 0.1])]
    assert not any(o.started for o in outs)


def test_energy_vad_levels():
    v = EnergyVAD(-38)
    quiet = (np.random.normal(0, 30, 512)).astype("<i2").tobytes()
    loud = (np.sin(np.arange(512) / 5) * 8000).astype("<i2").tobytes()
    assert v(quiet) < 0.2 < 0.8 < v(loud)


@pytest.mark.skipif(not (ROOT / "models" / "silero_vad.onnx").exists(), reason="model not downloaded")
def test_silero_runs_on_silence():
    v = SileroVAD(str(ROOT / "models" / "silero_vad.onnx"))
    assert v(b"\0" * 1024) < 0.2


def test_incomplete_heuristic():
    assert looks_incomplete("I want to show you the")
    assert not looks_incomplete("What color is the circle?")


def _jpeg(scene):
    return scene.jpeg()


def test_frame_buffer_filters_static_and_keeps_changes():
    async def run():
        cfg = Settings()
        fb = FrameBuffer(cfg)
        red = Scene(shape="circle", color="red")
        blue = Scene(shape="square", color="blue")
        t = 0.0
        for _ in range(10):
            await fb.ingest(0, t, red.jpeg()); t += 0.25
        k_static = fb.stats.keyframes
        for _ in range(4):
            await fb.ingest(0, t, blue.jpeg()); t += 0.25
        await asyncio.sleep(0.2)
        fb.cfg.vision_tile = False
        imgs = await fb.select(window_start=0.5)
        fb.cfg.vision_tile = True
        tiled = await fb.select(window_start=0.5)
        assert len(tiled) == 1, "tiling must merge the views into one image"
        return k_static, fb.stats.keyframes, imgs, fb.stats.as_dict()

    k_static, k_total, imgs, stats = asyncio.run(run())
    assert k_static == 1, "noisy but static frames must not create keyframes"
    assert k_total == 2, "a real scene change must create exactly one more keyframe"
    assert len(imgs) == 2 and all(i.startswith("data:image/jpeg;base64,") for i in imgs)
    assert stats["compute_saving"] > 0.8


def test_output_clear_audio_keeps_events():
    sent = []
    async def run():
        async def sb(b): sent.append(("b", b))
        async def st(t): sent.append(("t", t))
        out = OutputChannel(sb, st)
        out.send_audio(1, 0, b"x" * 10)
        out.send_json({"type": "a"})
        out.send_audio(1, 1, b"x" * 10)
        dropped = out.clear_audio()
        out.start()
        await asyncio.sleep(0.05)
        await out.close()
        return dropped
    assert asyncio.run(run()) == 2
    assert [k for k, _ in sent] == ["t"]


def test_rate_limit_parsing():
    from app.session import rate_limit_wait
    assert abs(rate_limit_wait(Exception("Error code: 429 - ... Please try again in 9.5s. Need")) - 9.5) < 1e-6
    assert rate_limit_wait(Exception("Error code: 400 - bad request")) is None


def test_origin_check():
    from app.main import origin_allowed
    assert origin_allowed(None)
    assert origin_allowed("http://localhost:8000")
    assert origin_allowed("http://127.0.0.1:8000")
    assert not origin_allowed("https://evil.example.com")


def test_vad_eval_signal_is_labelled():
    from bench.vad_eval import noise_clips
    clips = noise_clips(0.5)
    assert len(clips) == 5 and all(len(c) == 8000 for c in clips.values())


class _FakeLLM:
    def __init__(self, name, delay, tokens=("hi ", "there"), fail=None):
        self.name, self.delay, self.tokens, self.fail = name, delay, tokens, fail
        self.last_usage = None
        self.closed = False

    async def warmup(self):
        pass

    async def stream(self, messages):
        try:
            await asyncio.sleep(self.delay)
            if self.fail:
                raise RuntimeError(self.fail)
            for t in self.tokens:
                yield t
        finally:
            self.closed = True


def _race(llms):
    from app.providers.llm import RaceLLM

    async def run():
        r = RaceLLM(llms)
        out = "".join([t async for t in r.stream([{"role": "user", "content": "x"}])])
        return r, out
    return asyncio.run(run())


def test_race_fastest_wins_and_loser_is_closed():
    fast, slow = _FakeLLM("fast", 0.01, ("a ", "b")), _FakeLLM("slow", 0.2, ("c ", "d"))
    r, out = _race([slow, fast])
    assert out == "a b" and r.last_winner == "fast" and slow.closed


def test_race_survives_one_failure():
    r, out = _race([_FakeLLM("groq", 0.001, fail="429 rate limit"), _FakeLLM("gemini", 0.05)])
    assert out == "hi there" and r.last_winner == "gemini"


def test_race_raises_when_all_fail():
    with pytest.raises(RuntimeError, match="429"):
        _race([_FakeLLM("a", 0.001, fail="429 rate limit"), _FakeLLM("b", 0.002, fail="500")])


def test_rate_limit_hint_parsing():
    from app.providers.llm import rate_limit_wait

    def e(msg):
        return Exception("Error code: 429 - " + msg)
    assert abs(rate_limit_wait(e("Please try again in 9.5s. Need")) - 9.5) < 1e-6
    assert abs(rate_limit_wait(e("Please try again in 450ms.")) - 0.45) < 1e-6
    assert abs(rate_limit_wait(e("on tokens per day (TPD). Please try again in 7m12.5s.")) - 432.5) < 1e-6
    assert abs(rate_limit_wait(e("Please try again in 1h2m3s.")) - 3723) < 1e-6


def test_race_skips_rate_limited_provider():
    from app.providers.llm import RaceLLM

    groq = _FakeLLM("groq", 0.001, fail="429 Rate limit ... Please try again in 7m12s.")
    gem = _FakeLLM("gemini", 0.02)

    async def run():
        r = RaceLLM([groq, gem])
        calls = []
        for _ in range(2):
            calls.append("".join([t async for t in r.stream([{"role": "user", "content": "x"}])]))
        return r, calls
    r, calls = asyncio.run(run())
    assert calls == ["hi there", "hi there"] and r._blocked_until["groq"] > 0


def test_config_coercion():
    from app.session import _coerce
    assert _coerce(True, "false") is False and _coerce(False, "true") is True
    assert _coerce(220, "300") == 300 and _coerce(0.5, "0.25") == 0.25


def test_bounded_queue_drops_oldest():
    from app.events import EventBus, VideoFrame

    async def run():
        bus = EventBus()
        q = bus.subscribe(VideoFrame, maxsize=2)
        for i in range(5):
            bus.publish(VideoFrame(i, b""))
        return [q.get_nowait().seq for _ in range(q.qsize())], bus.dropped
    seqs, dropped = asyncio.run(run())
    assert seqs == [3, 4] and dropped == 3


def test_local_model_endpoint_is_chosen_automatically():
    from app.providers.llm import OpenAICompatLLM, make_llm
    cfg = Settings(local_llm_url="http://127.0.0.1:8001/v1", llm_api_key="", gemini_api_key="")
    assert cfg.resolved_llm() == "local"
    assert cfg.llm_label() == f"local:{cfg.local_llm_model}"
    llm = make_llm(cfg)
    assert isinstance(llm, OpenAICompatLLM) and llm.ep.name == "local" and not llm._reasoning


def test_refers_to_past():
    from app.session import refers_to_past
    assert refers_to_past("What number did I show you a moment ago?")
    assert refers_to_past("What colour was the first thing I held up earlier?")
    assert not refers_to_past("What colour is the shape I'm holding?")
    assert not refers_to_past("Now what shape am I showing you right now?")
    assert not refers_to_past("Please remember the number on this card.")


def test_origin_check_allows_same_origin_behind_proxy(monkeypatch):
    from app.main import origin_allowed
    assert origin_allowed(None)
    assert origin_allowed("http://localhost:8000")
    assert not origin_allowed("https://evil.example")
    fwd = {"host": "localhost:8000", "x-forwarded-host": "abc-8000.app.github.dev"}
    assert origin_allowed("https://abc-8000.app.github.dev", fwd)
    assert not origin_allowed("https://evil.example", fwd)
    monkeypatch.setenv("CODESPACE_NAME", "xyz")
    monkeypatch.setenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
    assert origin_allowed("https://xyz-8000.app.github.dev")


def test_race_does_not_wait_for_slow_loser_cleanup():
    import asyncio, time
    from app.providers.llm import LLMBase, RaceLLM

    closed = []

    class Fast(LLMBase):
        name = "fast"
        async def stream(self, messages):
            await asyncio.sleep(0.01)
            yield "hello"
            yield " world"

    class SlowLoser(LLMBase):
        name = "slow"
        async def stream(self, messages):
            try:
                await asyncio.sleep(10)
                yield "late"
            finally:
                await asyncio.sleep(0.5)  # slow connection teardown
                closed.append(True)

    async def run():
        race = RaceLLM([Fast(), SlowLoser()])
        t0 = time.perf_counter()
        gen = race.stream([{"role": "user", "content": "hi"}])
        first = await gen.__anext__()
        first_ms = (time.perf_counter() - t0) * 1000
        rest = [tok async for tok in gen]
        await asyncio.sleep(0.7)  # background cleanup still finishes
        return first, first_ms, rest

    first, first_ms, rest = asyncio.run(run())
    assert first == "hello" and rest == [" world"]
    assert first_ms < 200, first_ms   # was ~510 ms when cleanup blocked the first token
    assert closed == [True]


def test_needs_several_views():
    from app.session import needs_several_views
    # benchmark questions: only two_views needs more than the current view
    assert needs_several_views("Which two colors did the shapes I just showed you have?")
    assert needs_several_views("What changed just now?")
    assert not needs_several_views("Now what shape am I showing you right now?")
    assert not needs_several_views("What number is written on the card I'm holding?")
    assert not needs_several_views("What color is the circle?")
    assert not needs_several_views("Can you read the word on the screen?")


def test_race_closes_every_loser_even_on_a_tie_and_winner_on_cancel():
    import asyncio
    from app.providers.llm import LLMBase, RaceLLM

    closed = []

    async def run():
        go = asyncio.Event()

        def make(name):
            class P(LLMBase):
                async def stream(self, messages):
                    try:
                        await go.wait()  # both answer in exactly the same instant
                        for tok in ("a ", "b ", "c "):
                            yield tok
                            await asyncio.sleep(0.05)
                    finally:
                        closed.append(name)
            p = P()
            p.name = name
            return p

        race = RaceLLM([make("one"), make("two")])
        gen = race.stream([{"role": "user", "content": "hi"}])
        first = asyncio.ensure_future(gen.__anext__())
        await asyncio.sleep(0.01)
        go.set()
        assert await first == "a "
        await asyncio.sleep(0.02)
        during = list(closed)  # the tied loser must already be closed while the winner streams
        await gen.aclose()  # the reply is cancelled (barge-in)
        await asyncio.sleep(0.05)
        return during, sorted(closed)

    during, after = asyncio.run(run())
    assert len(during) == 1
    assert after == ["one", "two"]


def test_local_model_warms_up_with_real_shaped_images():
    import asyncio, base64, io
    from PIL import Image
    from app.providers.llm import OpenAICompatLLM, endpoints
    from app.vision.frame_buffer import warmup_images

    cfg = Settings(local_llm_url="http://127.0.0.1:9/v1", llm_api_key="", gemini_api_key="",
                   vision_max_side=320, vision_max_images=2, llm_warmup_questions=2)
    urls = warmup_images(cfg)
    sizes = [Image.open(io.BytesIO(base64.b64decode(u.split(",", 1)[1]))).size for u in urls]
    assert sizes[0] == (320, 240) and sizes[1][0] > 600  # one view, then a 2-view tile
    assert warmup_images(cfg, 0) != warmup_images(cfg, 1)  # fresh pixels each round

    llm = OpenAICompatLLM(cfg, endpoints(cfg)["local"])
    calls = []

    class Stub:
        class models:
            @staticmethod
            async def list():
                return []

        class chat:
            class completions:
                @staticmethod
                async def create(**kw):
                    calls.append(kw)

    llm.client = Stub()
    asyncio.run(llm.warmup())
    assert len(calls) == 4 and all(c["max_tokens"] == 2 for c in calls)  # 2 rounds x 2 shapes


def test_interim_speculation_auto_follows_provider():
    assert Settings(local_llm_url="http://127.0.0.1:8001/v1", llm_api_key="", gemini_api_key="").speculate_on_interim
    assert not Settings(local_llm_url="", llm_api_key="gsk_x", gemini_api_key="", llm_provider="groq").speculate_on_interim
    assert Settings(local_llm_url="", llm_api_key="gsk_x", llm_provider="groq", speculate_on_interim_mode="true").speculate_on_interim


def test_benchmark_grading_rejects_negated_answers():
    from bench.run_benchmark import grade
    assert grade("The circle is red.", ["red"], [])
    assert not grade("The circle is not red.", ["red"], [])
    assert not grade("I don't see a red circle.", ["red"], [])
    assert grade("It isn't blue, it's red.", ["red"], [])
    assert grade("The two colors were red and blue.", [], ["red", "blue"])
    assert not grade("Red, but no blue.", [], ["red", "blue"])
    assert grade("You showed me the number 42.", ["42", "forty-two"], [])
    assert not grade("I see 420 there.", ["42"], [])   # whole numbers only
    assert not grade("That is not a triangle.", ["triangle"], [])


def test_first_phrase_time_flush_for_slow_models():
    import asyncio
    from app.chunker import phrase_chunks

    async def slow(tokens, gap):
        for t in tokens:
            yield t
            await asyncio.sleep(gap)

    toks = ["The ", "number ", "on ", "the ", "card ", "is ", "forty", "-two."]

    async def run(flush):
        loop = asyncio.get_running_loop()
        t0, out, first_at = loop.time(), [], None
        async for p in phrase_chunks(slow(toks, 0.03), first_flush_ms=flush):
            if first_at is None:
                first_at = loop.time() - t0
            out.append(p)
        return out, first_at

    plain, t_plain = asyncio.run(run(0))
    fast, t_fast = asyncio.run(run(60))
    assert "".join(plain).split() == "".join(fast).split()  # same words, nothing lost or split
    assert fast[0].strip() == "The number"                   # two whole words after 60 ms
    assert t_fast < 0.1 < t_plain                             # first phrase much sooner
    assert all(not p.strip().endswith("forty") for p in fast)  # never cuts inside a word


def test_deepgram_probe_keeps_the_fastest_connection():
    import asyncio, itertools, json
    from websockets.asyncio.server import serve
    from app.providers.tts import DeepgramTTS

    delays = itertools.cycle([0.12, 0.01, 0.08])  # the second connection answers fastest

    async def handler(ws):
        delay, me = next(delays), id(ws)
        async for msg in ws:
            kind = json.loads(msg).get("type")
            if kind == "Flush":
                await asyncio.sleep(delay)
                await ws.send(b"\x00\x00" * 160)
                await ws.send(json.dumps({"type": "Flushed"}))
            elif kind == "Speak" and "probe" in msg:
                pass

    async def run():
        async with serve(handler, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            tts = DeepgramTTS("key", "aura-2-thalia-en", 24000, probe=3)
            tts.url = f"ws://127.0.0.1:{port}/v1/speak"
            await tts.start()
            assert len(tts.probe_ms) == 3 and tts.probe_ms == sorted(tts.probe_ms)
            assert tts.probe_ms[0] < 60 and tts.probe_ms[-1] >= 100
            # the kept connection still works for a normal reply
            async def phrases():
                yield "Hello there. "
            audio = [b async for b in tts.synth(1, phrases())]
            assert audio and tts.probe_ms[0] < 60
            await tts.close()

    asyncio.run(run())


def test_model_server_error_before_first_token_is_retried_once():
    import asyncio
    from app.providers.llm import OpenAICompatLLM, endpoints

    class APIError(Exception):  # same name as the OpenAI client's error, no status code
        pass

    cfg = Settings(local_llm_url="http://127.0.0.1:9/v1", llm_api_key="", gemini_api_key="")
    llm = OpenAICompatLLM(cfg, endpoints(cfg)["local"])
    calls = {"n": 0}

    async def flaky(messages):
        calls["n"] += 1
        if calls["n"] == 1:
            raise APIError("Internal server error")
        for t in ("The ", "card ", "says 42."):
            yield t

    llm._stream_once = flaky
    out = asyncio.run(_collect(llm.stream([])))
    assert out == ["The ", "card ", "says 42."] and calls["n"] == 2

    class RateLimit(Exception):
        status_code = 429

    async def limited(messages):
        raise RateLimit("429 rate limit reached")
        yield ""

    llm._stream_once = limited
    try:
        asyncio.run(_collect(llm.stream([])))
        raise AssertionError("rate limits must not be retried")
    except RateLimit:
        pass


async def _collect(agen):
    return [t async for t in agen]


def test_first_phrase_flush_auto_follows_provider():
    assert Settings(local_llm_url="http://127.0.0.1:8001/v1", llm_api_key="", gemini_api_key="").chunk_first_flush_ms == 60
    assert Settings(local_llm_url="", llm_api_key="gsk_x", llm_provider="groq").chunk_first_flush_ms == 0
    assert Settings(local_llm_url="", llm_api_key="gsk_x", llm_provider="groq", chunk_first_flush_mode="80").chunk_first_flush_ms == 80


def test_lone_opener_counts_as_unfinished_question():
    from app.session import looks_incomplete
    assert looks_incomplete("Now.")          # "Now... what shape am I showing you?"
    assert looks_incomplete("Okay, so.")
    assert looks_incomplete("So")
    assert not looks_incomplete("Now what shape am I showing you right now?")
    assert not looks_incomplete("Stop.")
    assert not looks_incomplete("Yes.")
    assert looks_incomplete("What is the")   # existing rule still works


def test_first_phrase_flush_does_not_restart_its_timer():
    import asyncio
    from app.chunker import phrase_chunks

    async def tokens():  # leading-space tokens, as vLLM streams them; slow at first
        yield "The"
        await asyncio.sleep(0.07)       # limit (60 ms) passes with only one whole word
        yield " number"
        await asyncio.sleep(0.02)
        yield " on"                     # now "The number" is whole: speak immediately
        await asyncio.sleep(0.2)
        yield " the card is 7."

    async def run():
        loop = asyncio.get_running_loop()
        t0, out = loop.time(), []
        async for p in phrase_chunks(tokens(), first_flush_ms=60):
            out.append((round(loop.time() - t0, 2), p))
        return out

    out = asyncio.run(run())
    assert out[0][1].strip() == "The number"
    assert out[0][0] < 0.12, out          # ~0.09 s; the old code restarted the timer (~0.15 s)
    assert "".join(p for _, p in out).split() == "The number on the card is 7.".split()


def test_short_unpunctuated_fragments_count_as_unfinished():
    from app.session import looks_incomplete
    assert looks_incomplete("What shape")        # "What shape ... is at the top?"
    assert looks_incomplete("What?")             # "What ... color was the card?"
    assert not looks_incomplete("Is the square blue")   # complete, just unpunctuated: no extra wait
    assert not looks_incomplete("How many squares are there")
    assert not looks_incomplete("Which circle is bigger?")
    assert not looks_incomplete("Yes.")
    assert not looks_incomplete("Stop")


def test_looks_incomplete_punctuation_only():
    # The recogniser can return a transcript that is only punctuation; it must not crash.
    for t in [",", ", ,", "...", "?", "-"]:
        assert looks_incomplete(t) is False
