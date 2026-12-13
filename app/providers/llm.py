"""Vision-language model back-ends (streaming).

``OpenAICompatLLM`` works with any OpenAI-style ``/chat/completions`` endpoint that
accepts ``image_url`` content parts: Groq (default: Qwen 3.8 27B), OpenAI,
Gemini's OpenAI-compatible endpoint, vLLM, Ollama, etc. Cancelling the consuming
task closes the HTTP stream, which stops generation server-side.
"""
from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from typing import AsyncIterator


class LLMBase:
    name = "base"
    last_usage: dict | None = None

    async def stream(self, messages: list[dict]) -> AsyncIterator[str]:  # pragma: no cover
        yield ""

    async def warmup(self) -> None: ...


class ModelTimeout(Exception):
    """The model produced no first token within LLM_FIRST_TOKEN_TIMEOUT_S."""


def rate_limit_wait(exc: BaseException) -> float | None:
    """Seconds to wait if ``exc`` is a provider rate-limit error, else None.

    Understands provider retry hints such as "try again in 9.1s", "in 450ms" and the
    daily-limit form "in 7m12.5s" or "in 1h2m3s".
    """
    text = str(exc)
    if getattr(exc, "status_code", None) != 429 and "429" not in text and "rate limit" not in text.lower():
        return None
    m = re.search(r"try again in ([0-9hms.]+)", text)
    if not m:
        return 10.0
    hint = m.group(1).rstrip(".")
    if hint.endswith("ms") and not re.search(r"\d[hm]\d", hint):
        return float(hint[:-2] or 0) / 1000
    total = 0.0
    for val, unit in re.findall(r"([0-9.]+)([hms])", hint):
        total += float(val) * {"h": 3600, "m": 60, "s": 1}[unit]
    return total or 10.0


def _is_server_error(exc: BaseException) -> bool:
    """A provider-side failure worth one retry: HTTP 5xx, or an error event in the stream with no
    status (the OpenAI client raises APIError("Internal server error") for those). Never 429/4xx."""
    status = getattr(exc, "status_code", None)
    if status is not None:
        return 500 <= int(status) < 600
    if isinstance(exc, (asyncio.TimeoutError, asyncio.CancelledError)):
        return False
    return type(exc).__name__ in {"APIError", "InternalServerError", "APIConnectionError"} and rate_limit_wait(exc) is None


def describe_error(exc: Exception) -> str:
    """Status code plus the provider's own error message, as short as possible."""
    status = getattr(exc, "status_code", None)
    body = getattr(exc, "body", None)
    detail = ""
    if isinstance(body, list) and body:
        body = body[0]
    if isinstance(body, dict):
        err = body.get("error", body)
        detail = err.get("message", "") if isinstance(err, dict) else str(err)
    if not detail:
        response = getattr(exc, "response", None)
        try:
            detail = response.text if response is not None else str(exc)
        except Exception:
            detail = str(exc)
    return f"{status or ''} {detail}".strip()[:400]


@dataclass
class Endpoint:
    """One OpenAI-compatible chat endpoint (provider + model + how to switch off thinking)."""

    name: str
    base_url: str
    api_key: str
    model: str
    reasoning_effort: str = ""  # sent as reasoning_effort when set ("none", "minimal", ...)


class OpenAICompatLLM(LLMBase):
    """Streams from one OpenAI-compatible endpoint: Groq, Gemini, OpenAI, vLLM, Ollama..."""

    def __init__(self, cfg, ep: Endpoint) -> None:
        from openai import AsyncOpenAI
        import httpx

        self.cfg, self.ep, self.name = cfg, ep, ep.name
        self._include_usage = cfg.llm_include_usage
        self._reasoning = ep.reasoning_effort
        # One pooled HTTP keep-alive client per endpoint: no TLS handshake per turn.
        self.client = AsyncOpenAI(
            api_key=ep.api_key,
            base_url=ep.base_url,
            max_retries=0,
            timeout=httpx.Timeout(20.0, connect=5.0),
            http_client=httpx.AsyncClient(
                limits=httpx.Limits(max_keepalive_connections=8, keepalive_expiry=120)
            ),
        )

    async def warmup(self) -> None:
        """Open the TLS connection early (cheap models list call). For a self-hosted model, also
        send a few real-shaped questions: vLLM compiles GPU kernels for each new input shape the
        first time it sees it. (A first run on a T4 was about 130 ms slower than later ones, but a
        later test suggests differences between Kaggle sessions explain most of that.)"""
        try:
            await self.client.models.list()
        except Exception as exc:
            print(f"[llm] {self.name} warmup failed: {exc!r}")
            return
        if self.ep.name == "local" and self.cfg.llm_warmup_questions > 0:
            await self._warm_shapes(self.cfg.llm_warmup_questions)

    async def _warm_shapes(self, rounds: int) -> None:
        import time as _time
        from ..vision.frame_buffer import warmup_images

        t0, n = _time.perf_counter(), 0
        history = [{"role": "user", "content": "What is this?"},
                   {"role": "assistant", "content": "That is a small red square on a white card."}]
        for r in range(rounds):
            for url in warmup_images(self.cfg, seed=r):
                msgs = [{"role": "system", "content": self.cfg.system_prompt}] + history * (r % 3) + [
                    {"role": "user", "content": [{"type": "text", "text": "What do you see? Answer briefly."},
                                                 {"type": "image_url", "image_url": {"url": url}}]}]
                try:
                    await self.client.chat.completions.create(model=self.ep.model, messages=msgs, max_tokens=2)
                    n += 1
                except Exception as exc:  # noqa: BLE001 - warm-up is best effort
                    print(f"[llm] {self.name} shape warm-up stopped: {exc!r}")
                    return
        print(f"[llm] {self.name} warmed up with {n} questions in {_time.perf_counter() - t0:.1f} s")

    async def stream(self, messages: list[dict]) -> AsyncIterator[str]:
        """Streams the reply. A server-side failure before the first token (HTTP 5xx, or an
        "Internal server error" in the stream, as a self-hosted vLLM behind a tunnel produced once)
        is retried once, so the user hears an answer instead of silence. Rate limits are not."""
        produced = False
        for attempt in (1, 2):
            try:
                async for tok in self._stream_once(messages):
                    produced = True
                    yield tok
                return
            except Exception as exc:
                if produced or attempt == 2 or not _is_server_error(exc):
                    raise
                print(f"[llm] {self.name} server error before the first token ({str(exc)[:80]}); retrying once")

    async def _stream_once(self, messages: list[dict]) -> AsyncIterator[str]:
        self.last_usage = None
        kwargs = dict(
            model=self.ep.model,
            messages=messages,
            stream=True,
            max_tokens=self.cfg.llm_max_tokens,
            temperature=self.cfg.llm_temperature,
        )
        if self._include_usage:
            kwargs["stream_options"] = {"include_usage": True}
        if self._reasoning:
            kwargs["extra_body"] = {"reasoning_effort": self._reasoning}
        try:
            resp = await self.client.chat.completions.create(**kwargs)
        except Exception as exc:
            if getattr(exc, "status_code", None) != 400:
                raise
            resp = await self._retry_400(exc, kwargs)
        in_think = False
        try:
            async for chunk in resp:
                usage = getattr(chunk, "usage", None) or getattr(getattr(chunk, "x_groq", None), "usage", None)
                if usage:
                    self.last_usage = {
                        "prompt_tokens": getattr(usage, "prompt_tokens", None),
                        "completion_tokens": getattr(usage, "completion_tokens", None),
                    }
                if chunk.choices:
                    delta = chunk.choices[0].delta.content
                    if not delta:
                        continue
                    if in_think or "<think>" in delta:  # never speak hidden reasoning
                        in_think = "</think>" not in delta
                        delta = delta.split("</think>", 1)[1] if "</think>" in delta else ""
                        if not delta:
                            continue
                    yield delta
        finally:
            await resp.close()


    async def _retry_400(self, exc: Exception, kwargs: dict):
        """Some endpoints reject optional parameters with a 400. Step down one at a time and
        remember what worked, so later turns don't pay for the failed attempt.

        A refused thinking level steps to the next LOWEST-latency level the model may accept
        ("minimal" -> "low"); it is never silently dropped, because dropping it lets the model
        think at its default level, which can take many seconds.
        """
        detail = describe_error(exc)
        lowered = detail.lower()
        if "extra_body" in kwargs and ("thinking" in lowered or "reasoning" in lowered):
            ladder = ["none", "minimal", "low"]
            nxt = next((lv for lv in ladder[ladder.index(self._reasoning) + 1:]), None) \
                if self._reasoning in ladder else None
            if nxt is None:
                raise exc
            print(f"[llm] {self.name}:{self.ep.model} refused reasoning_effort={self._reasoning!r} "
                  f"({detail}); trying {nxt!r}")
            self._reasoning = nxt
            kwargs["extra_body"] = {"reasoning_effort": nxt}
        elif "stream_options" in kwargs:
            print(f"[llm] {self.name} rejected stream_options ({detail}); retrying without it")
            self._include_usage = False
            kwargs.pop("stream_options")
        else:
            raise exc
        try:
            return await self.client.chat.completions.create(**kwargs)
        except Exception as again:
            if getattr(again, "status_code", None) != 400:
                raise
            return await self._retry_400(again, kwargs)


class RaceLLM(LLMBase):
    """Hedged request: send the turn to every endpoint, stream from whichever answers first.

    The slower streams are cancelled as soon as one produces its first token, so only one
    answer is ever spoken. If one provider errors (a free-tier rate limit, an outage), the
    other still answers; only when all fail is the first error raised.
    """

    name = "race"

    def __init__(self, llms: list[LLMBase]) -> None:
        self.llms = llms
        self.last_winner: str | None = None
        self._blocked_until: dict[str, float] = {}  # provider -> time its rate limit lifts
        self._cleanup: set[asyncio.Task] = set()  # losers being closed in the background

    async def warmup(self) -> None:
        await asyncio.gather(*(m.warmup() for m in self.llms))

    @staticmethod
    async def _close_losers(losers) -> None:
        for task, gen in losers:
            try:
                await task
            except BaseException:  # noqa: BLE001 - cancelled or failed: both fine here
                pass
            try:
                await gen.aclose()
            except BaseException:  # noqa: BLE001
                pass

    async def stream(self, messages: list[dict]) -> AsyncIterator[str]:
        self.last_usage, self.last_winner = None, None
        loop_now = asyncio.get_running_loop().time()
        ready = [m for m in self.llms if self._blocked_until.get(m.name, 0) <= loop_now] or self.llms
        gens = {m: m.stream(messages) for m in ready}
        pending = {asyncio.ensure_future(g.__anext__()): m for m, g in gens.items()}
        errors: list[BaseException] = []
        winner = first = None
        also_ready: list = []  # providers that answered in the same instant as the winner
        try:
            while pending and winner is None:
                done, _ = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    m = pending.pop(task)
                    exc = task.exception()
                    if exc is None and winner is None:
                        winner, first = m, task.result()
                    elif exc is None:
                        also_ready.append((task, gens[m]))  # a tie: this one lost, close it too
                    elif isinstance(exc, StopAsyncIteration):
                        continue  # empty reply from this one
                    elif exc is not None:
                        wait = rate_limit_wait(exc)
                        if wait is not None:  # don't ask this provider again until its limit lifts
                            self._blocked_until[m.name] = asyncio.get_running_loop().time() + wait
                            print(f"[llm] {m.name} rate-limited; skipping it for {wait:.0f} s")
                        else:
                            print(f"[llm] {m.name} failed in race: {str(exc)[:160]}")
                        errors.append(exc)
        finally:
            # Losers: cancel now, but close their HTTP streams in the background so the winner's
            # first token is not held back by a slow connection teardown.
            losers = [(task, gens[m]) for task, m in pending.items()] + also_ready
            for task, _ in losers:
                task.cancel()
            if losers:
                t = asyncio.ensure_future(self._close_losers(losers))
                self._cleanup.add(t)
                t.add_done_callback(self._cleanup.discard)
        if winner is None:
            if errors:
                raise errors[0]
            return
        self.last_winner = winner.name
        try:
            yield first
            async for tok in gens[winner]:
                yield tok
            self.last_usage = winner.last_usage
        finally:
            await gens[winner].aclose()  # stop the winner's stream too if the reply is cancelled


class MockLLM(LLMBase):
    """Deterministic streaming text with configurable time-to-first-token."""

    name = "mock"

    def __init__(self, ttft_ms: float = 180.0, tok_ms: float = 12.0) -> None:
        self.ttft = ttft_ms / 1000
        self.tok = tok_ms / 1000

    async def stream(self, messages: list[dict]) -> AsyncIterator[str]:
        user = messages[-1]["content"]
        text = user if isinstance(user, str) else next(
            (p["text"] for p in user if p.get("type") == "text"), ""
        )
        n_img = 0 if isinstance(user, str) else sum(1 for p in user if p.get("type") == "image_url")
        long = bool(re.search(r"\b(describe|detail|everything|story)\b", text, re.I))
        reply = (
            f"I am a mock model and received {n_img} camera image{'s' if n_img != 1 else ''}. "
            f"You asked: {text.strip()[:80]}. "
        )
        if long:
            reply += " ".join(
                f"This is filler sentence number {i} so the answer runs long enough to be interrupted."
                for i in range(1, 9)
            )
        self.last_usage = {"prompt_tokens": None, "completion_tokens": None}
        await asyncio.sleep(self.ttft)
        for tok in re.findall(r"\S+\s*", reply):
            yield tok
            await asyncio.sleep(self.tok)


def gemini_reasoning(model: str, configured: str) -> str:
    """Lowest thinking level per Gemini family: 2.5 models can switch thinking off ("none");
    Gemini 3 and later cannot, so start at "minimal" (stepped up to "low" if refused)."""
    if configured and configured != "auto":
        return configured
    return "none" if model.startswith("gemini-2.5") else "minimal"


def endpoints(cfg) -> dict[str, Endpoint]:
    eps = {}
    if cfg.llm_api_key:
        eps["groq"] = Endpoint("groq", cfg.llm_base_url, cfg.llm_api_key, cfg.llm_model, cfg.llm_reasoning_effort)
    if cfg.gemini_api_key:
        eps["gemini"] = Endpoint("gemini", cfg.gemini_base_url, cfg.gemini_api_key, cfg.gemini_model,
                                 gemini_reasoning(cfg.gemini_model, cfg.gemini_reasoning_effort))
    if cfg.local_llm_url:
        # vLLM / llama.cpp / Ollama OpenAI-compatible server; no key and no reasoning switch needed
        eps["local"] = Endpoint("local", cfg.local_llm_url, cfg.local_llm_api_key or "local", cfg.local_llm_model, "")
    return eps


def make_llm(cfg) -> LLMBase:
    kind, eps = cfg.resolved_llm(), endpoints(cfg)
    if kind == "race":
        return RaceLLM([OpenAICompatLLM(cfg, ep) for ep in eps.values()])
    if kind in ("groq", "openai"):
        return OpenAICompatLLM(cfg, eps["groq"])
    if kind == "gemini":
        return OpenAICompatLLM(cfg, eps["gemini"])
    if kind == "local":
        if "local" not in eps:
            raise RuntimeError("LLM_PROVIDER=local needs LOCAL_LLM_URL (e.g. http://127.0.0.1:8001/v1)")
        return OpenAICompatLLM(cfg, eps["local"])
    if kind == "mock-race":  # offline test of the race logic
        return RaceLLM([MockLLM(ttft_ms=180), MockLLM(ttft_ms=260)])
    return MockLLM()
