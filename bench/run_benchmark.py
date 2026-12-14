"""End-to-end benchmark client.

Acts like the browser: streams a real-time "microphone" (spoken prompts padded
with silence, 32 ms frames) and a synthetic "webcam" over the same WebSocket
protocol, then measures on the *client* clock:

* TTFAB  = arrival of the first reply audio byte - send time of the last frame of
           the spoken question (true end of utterance, independent of the VAD);
           ``ttfab_vad`` uses the server's detected end-of-speech frame instead.
* Barge-in = arrival of the ``interrupt`` message - send time of the first frame of
           the interrupting speech (``_vad`` variant: from the VAD onset frame).
* Visual-verbal accuracy = expected keywords present in the spoken reply.

Usage:
    python -m bench.run_benchmark --url ws://localhost:8000/ws --runs 5
    python -m bench.run_benchmark --compare-vision adaptive,latest,uniform --runs 3
"""
from __future__ import annotations

import argparse
import asyncio
import re
import json
import random
import struct
import time
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
from websockets.asyncio.client import connect

from .prompts import prompt_pcm
from .scenarios import BY_ID, SCENARIOS, SUITES, Scenario
from .scenes import BLANK

FRAME_BYTES = 1024  # 512 samples int16
pc = time.perf_counter


class BenchClient:
    def __init__(self, url: str) -> None:
        self.url = url
        self.ws = None
        self.seq = 0
        self.send_t: dict[int, float] = {}
        self.pending: deque[bytes] = deque()
        self.scene = BLANK
        self.fps = 1.0
        self.cam_side = 640
        self.cond = asyncio.Condition()
        self.turn_start: dict[int, dict] = {}
        self.turn_end: dict[int, dict] = {}
        self.first_audio: dict[int, float] = {}
        self.audio_bytes: dict[int, int] = defaultdict(int)
        self.audio_after_interrupt: dict[int, int] = defaultdict(int)
        self.interrupts: list[dict] = []
        self.pauses: list[dict] = []
        self.metrics: dict[int, dict] = {}
        self.vision_stats: dict = {}
        self.ready: dict = {}
        self.tts_sr = 24000
        self.rtts: list[float] = []
        self.errors: dict[int, str] = {}
        self._cam_wake = asyncio.Event()
        self._tasks: list[asyncio.Task] = []

    # ------------------------------------------------------------ plumbing
    async def start(self) -> None:
        self.ws = await connect(self.url, max_size=None)
        self._tasks = [asyncio.create_task(f()) for f in (self._recv, self._mic, self._cam, self._pinger)]
        await self.wait(lambda: bool(self.ready), 10)

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        await self.ws.close()

    async def send_json(self, obj: dict) -> None:
        await self.ws.send(json.dumps(obj))

    async def wait(self, pred, timeout: float):
        async with self.cond:
            await asyncio.wait_for(self.cond.wait_for(pred), timeout)

    async def _notify(self) -> None:
        async with self.cond:
            self.cond.notify_all()

    async def _mic(self) -> None:
        nxt = pc()
        rng = np.random.default_rng(0)
        while True:
            if self.pending:
                frame = self.pending.popleft()
            else:  # room tone, well below speech level
                frame = (rng.normal(0, 30, 512)).astype("<i2").tobytes()
            self.seq += 1
            self.send_t[self.seq] = pc()
            await self.ws.send(struct.pack("<BI", 1, self.seq) + frame)
            nxt += 0.032
            await asyncio.sleep(max(0.0, nxt - pc()))

    async def _cam(self) -> None:
        """Webcam stand-in: sends at the rate the server asks for, and at once on capture_now
        or a rate change (like the browser, which reschedules its timer)."""
        seq = 0
        while True:
            seq += 1
            jpeg = await asyncio.to_thread(self.scene.jpeg, self.cam_side)
            await self.ws.send(struct.pack("<BI", 2, seq) + jpeg)
            self._cam_wake.clear()
            try:
                await asyncio.wait_for(self._cam_wake.wait(), 1.0 / max(0.5, self.fps))
            except asyncio.TimeoutError:
                pass

    async def _pinger(self) -> None:
        while True:
            await self.send_json({"type": "ping", "t": pc()})
            await asyncio.sleep(2.0)

    async def _recv(self) -> None:
        async for msg in self.ws:
            t = pc()
            if isinstance(msg, bytes):
                if msg[0] == 0x10:
                    _, turn, _idx = struct.unpack_from("<BII", msg)
                    self.first_audio.setdefault(turn, t)
                    self.audio_bytes[turn] += len(msg) - 9
                    if any(i["turn"] == turn for i in self.interrupts):
                        self.audio_after_interrupt[turn] += 1
                    if self.first_audio[turn] == t:
                        await self._notify()
                continue
            m = json.loads(msg)
            kind = m.get("type")
            if kind == "ready":
                self.ready, self.tts_sr = m, m.get("tts_sample_rate", 24000)
            elif kind == "turn_start":
                self.turn_start[m["turn"]] = {**m, "t": t}
            elif kind == "turn_end":
                self.turn_end[m["turn"]] = {**m, "t": t}
            elif kind == "interrupt":
                self.interrupts.append({**m, "t": t})
            elif kind == "pause":
                self.pauses.append({**m, "t": t})
            elif kind == "metrics":
                self.metrics[m["turn"]] = m
            elif kind == "video_config":
                self.fps, self.cam_side = float(m.get("fps", 1)), int(m.get("max_side", 640))
                self._cam_wake.set()
            elif kind == "capture_now":
                self._cam_wake.set()
            elif kind == "vision_stats":
                self.vision_stats = m
            elif kind == "error":
                self.errors[m.get("turn") or -1] = m.get("message", "")
            elif kind == "pong":
                self.rtts.append((t - m["t"]) * 1000)
            await self._notify()

    def speak(self, pcm: bytes) -> tuple[int, int]:
        """Queue audio; returns the (first, last) frame seq it will be sent with."""
        frames = [pcm[i : i + FRAME_BYTES].ljust(FRAME_BYTES, b"\0") for i in range(0, len(pcm), FRAME_BYTES)]
        first = self.seq + len(self.pending) + 1
        self.pending.extend(frames)
        return first, first + len(frames) - 1

    # ------------------------------------------------------------ scenario
    async def run(self, sc: Scenario) -> dict:
        res: dict = {"scenario": sc.id, "tests": sc.tests}
        await self.send_json({"type": "hint", "text": sc.question})
        self.scene = sc.timeline[0][1]
        await asyncio.sleep(sc.lead_in_s)
        known_turns = set(self.turn_start)
        pauses_before = len(self.pauses)
        pcm = prompt_pcm(sc.question, sc.voice)
        t_q = pc()
        first, last = self.speak(pcm)
        changers = [asyncio.create_task(self._scene_at(t_q + off, scene)) for off, scene in sc.timeline[1:]]
        # The reply is the first new turn that actually produces audio (a turn can be
        # announced and then cancelled if the user turns out to be still talking).
        def answered():
            return [t for t in self.turn_start if t not in known_turns and t in self.first_audio]

        try:
            await self.wait(lambda: answered(), 30)
        except asyncio.TimeoutError:
            res["error"] = "no reply audio"
            return res
        turn = min(answered())
        res["turn"] = turn
        res["false_starts"] = len([t for t in self.turn_start if t not in known_turns and t < turn])
        for c in changers:
            c.cancel()
        eos = self.turn_start[turn]["eos_seq"]
        if last not in self.send_t or self.send_t[last] > self.first_audio[turn]:
            res["error"] = "agent answered before the question ended (mid-utterance pause > EOU)"
        elif turn in self.first_audio:
            res["ttfab_ms"] = round((self.first_audio[turn] - self.send_t[last]) * 1000, 1)
            res["ttfab_vad_ms"] = round((self.first_audio[turn] - self.send_t.get(eos, self.send_t[last])) * 1000, 1)
            res["vad_eos_offset_ms"] = (eos - last) * 32

        if sc.barge_in:
            await asyncio.sleep(1.2)
            await self.send_json({"type": "hint", "text": sc.barge_in})
            n_int, n_pause = len(self.interrupts), len(self.pauses)
            b_first, _ = self.speak(prompt_pcm(sc.barge_in))
            try:
                # Only count reactions to THIS speech: onset at or after its first frame.
                ours = lambda ev: (ev.get("onset_seq") or 0) >= b_first  # noqa: E731
                await self.wait(lambda: any(ours(i) for i in self.interrupts[n_int:]), 6)
                early = [i for i in self.interrupts[n_int:] if not ours(i)]
                if early:
                    res["note"] = f"{len(early)} interruption(s) fired before the test speech (ignored)"
                intr = next(i for i in self.interrupts[n_int:] if ours(i))
                pz = next((p for p in self.pauses[n_pause:] if ours(p)), None)
                if pz:  # stage 1: when the agent's voice stopped
                    res["barge_pause_ms"] = round((pz["t"] - self.send_t[b_first]) * 1000, 1)
                    if pz.get("onset_seq") in self.send_t:
                        res["barge_pause_vad_ms"] = round((pz["t"] - self.send_t[pz["onset_seq"]]) * 1000, 1)
                cancel_ms = round((intr["t"] - self.send_t[b_first]) * 1000, 1)
                # Confirming needs a second 32 ms frame of speech, so a cancel faster than ~25 ms after
                # the first frame can't have been caused by this speech (a leftover onset); keep it
                # visible in the results but out of the statistics.
                if cancel_ms < 25:
                    res["barge_in_suspect_ms"] = cancel_ms
                    res["note"] = (res.get("note", "") + f" cancel {cancel_ms} ms is faster than one audio frame:"
                                   " excluded as a measurement artifact").strip()
                else:
                    res["barge_in_ms"] = cancel_ms
                if intr.get("onset_seq") in self.send_t:
                    res["barge_in_vad_ms"] = round((intr["t"] - self.send_t[intr["onset_seq"]]) * 1000, 1)
                await self.wait(lambda: turn in self.turn_end, 5)
                await asyncio.sleep(0.3)
                res["audio_chunks_after_interrupt"] = self.audio_after_interrupt.get(turn, 0)
            except asyncio.TimeoutError:
                res["error"] = "agent was not interrupted"
            # let the reply to the interruption play out
            known = set(self.turn_start)
            try:
                await self.wait(lambda: set(self.turn_start) - known, 10)
                nxt = max(self.turn_start)
                await self.wait(lambda: nxt in self.turn_end, 30)
                await self._wait_playback(nxt)
            except asyncio.TimeoutError:
                pass
        else:
            try:
                await self.wait(lambda: turn in self.turn_end, 40)
            except asyncio.TimeoutError:
                res["error"] = "turn did not finish"
            await self._wait_playback(turn)

        err = self.errors.get(turn, "")
        if "rate limit" in err.lower():
            # provider quota, not a pipeline result: exclude it and wait for the quota to refill
            for k in ("ttfab_ms", "ttfab_vad_ms"):
                res.pop(k, None)
            res["error"] = "provider rate limit"
            import re as _re

            m = _re.search(r"~(\d+)", err)
            wait = float(m.group(1)) + 2 if m else 15.0
            print(f"   rate-limited by the model provider; waiting {wait:.0f}s")
            await asyncio.sleep(wait)
            return res
        reply = (self.turn_end.get(turn, {}).get("text") or "").strip()
        res["reply"] = reply
        if not sc.barge_in:
            res["false_pauses"] = len(self.pauses) - pauses_before
        if sc.expect_any or sc.expect_all:
            res["correct"] = grade(reply, sc.expect_any, sc.expect_all)
        await asyncio.sleep(0.1)
        if turn in self.metrics:
            m = self.metrics[turn]
            res["server"] = {k: m.get(k) for k in (
                "asr_final_ms", "eou_commit_ms", "run_start_ms", "vision_select_ms", "llm_ttft_ms",
                "first_phrase_ms", "tts_ttfb_ms", "ttfab_server_ms", "images", "speculative", "usage",
                "barge_in", "user_text")}
        return res

    async def _scene_at(self, at: float, scene) -> None:
        await asyncio.sleep(max(0.0, at - pc()))
        self.scene = scene

    async def _wait_playback(self, turn: int) -> None:
        """Wait as long as a real client would be playing the reply."""
        if turn in self.first_audio:
            dur = self.audio_bytes[turn] / 2 / self.tts_sr
            await asyncio.sleep(max(0.0, self.first_audio[turn] + dur - pc()))
        await self.send_json({"type": "playback", "event": "drained", "turn": turn})
        await asyncio.sleep(0.6)


# ---------------------------------------------------------------- reporting
def pct(vals: list[float]) -> dict:
    v = np.array([x for x in vals if x is not None], dtype=float)
    if v.size == 0:
        return {"n": 0}
    return {"n": int(v.size), "mean": round(v.mean(), 1), "p50": round(np.percentile(v, 50), 1),
            "p90": round(np.percentile(v, 90), 1), "p95": round(np.percentile(v, 95), 1),
            "min": round(v.min(), 1), "max": round(v.max(), 1)}


_NEGATION = re.compile(r"\b(not|no|never|isn't|aren't|wasn't|weren't|don't|doesn't|didn't|can't|cannot|without)\b")


def _affirmed(low: str, keyword: str) -> bool:
    """keyword appears and is not negated by one of the three words just before it
    ("the circle is not red" does not count as answering "red")."""
    for m in re.finditer(r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])", low):
        clause = re.split(r"[,.;:!?]", low[: m.start()])[-1]  # only words in the same clause
        before = clause.split()[-3:]
        if not _NEGATION.search(" ".join(before)):
            return True
    return False


def grade(reply: str, expect_any: list[str], expect_all: list[str]) -> bool:
    low = reply.lower().replace("\u2019", "'")
    return ((not expect_any or any(_affirmed(low, k) for k in expect_any))
            and all(_affirmed(low, k) for k in expect_all))


def summarise(results: list[dict], extra: dict) -> dict:
    ttfab = [r.get("ttfab_ms") for r in results if "ttfab_ms" in r]
    s = {
        "ttfab_ms": pct(ttfab),
        "ttfab_vad_ms": pct([r.get("ttfab_vad_ms") for r in results if "ttfab_vad_ms" in r]),
        "ttfab_under_500ms": round(float(np.mean([x < 500 for x in ttfab])), 3) if ttfab else None,
        "barge_pause_ms": pct([r.get("barge_pause_ms") for r in results if "barge_pause_ms" in r]),
        "barge_pause_vad_ms": pct([r.get("barge_pause_vad_ms") for r in results if "barge_pause_vad_ms" in r]),
        "barge_in_ms": pct([r.get("barge_in_ms") for r in results if "barge_in_ms" in r]),
        "barge_in_vad_ms": pct([r.get("barge_in_vad_ms") for r in results if "barge_in_vad_ms" in r]),
        "barge_in_server_cancel_ms": pct([r["server"]["barge_in"].get("detect_to_cancel_ms")
                                         for r in results if (r.get("server") or {}).get("barge_in")]),
        "accuracy": None,
        "false_pauses": sum(r.get("false_pauses", 0) for r in results),
        "stages_ms": {},
        "errors": [f"{r['scenario']}: {r['error']}" for r in results if r.get("error")],
        **extra,
    }
    graded = [r["correct"] for r in results if "correct" in r]
    if graded:
        s["accuracy"] = round(float(np.mean(graded)), 3)
        s["accuracy_n"] = len(graded)
    for k in ("asr_final_ms", "eou_commit_ms", "run_start_ms", "vision_select_ms", "llm_ttft_ms",
              "first_phrase_ms", "tts_ttfb_ms", "ttfab_server_ms", "images"):
        s["stages_ms"][k] = pct([(r.get("server") or {}).get(k) for r in results if r.get("server")])
    return s


def markdown(summary: dict, results: list[dict], title: str) -> str:
    L = [f"# {title}", "", f"Config: `{json.dumps(summary.get('server_config'))}`", ""]
    L += ["| Metric | n | mean | p50 | p90 | p95 | min | max |", "|---|---|---|---|---|---|---|---|"]
    for name in ("ttfab_ms", "ttfab_vad_ms", "barge_pause_ms", "barge_pause_vad_ms", "barge_in_ms",
                 "barge_in_vad_ms", "barge_in_server_cancel_ms"):
        p = summary[name]
        if p.get("n"):
            L.append(f"| {name} | {p['n']} | {p['mean']} | {p['p50']} | {p['p90']} | {p['p95']} | {p['min']} | {p['max']} |")
    L += ["", "**Server-side stage timings** (ms after the user's last voiced frame, except `llm_ttft_ms`, "
          "`tts_ttfb_ms` and `vision_select_ms`, which are stage durations):", "",
          "| Stage | mean | p50 | p95 |", "|---|---|---|---|"]
    for k, p in summary["stages_ms"].items():
        if p.get("n"):
            L.append(f"| {k} | {p['mean']} | {p['p50']} | {p['p95']} |")
    L += ["", f"- TTFAB under 500 ms: **{summary['ttfab_under_500ms']}** of turns",
          f"- Visual-verbal accuracy: **{summary['accuracy']}** (n={summary.get('accuracy_n', 0)})"
          + (" - mock LLM, so accuracy is not meaningful" if "mock" in str((summary.get('server_config') or {}).get('llm')) else ""),
          f"- Network RTT to server: p50 {summary.get('rtt_ms', {}).get('p50')} ms",
          f"- Barge-in pauses during normal (uninterrupted) replies: {summary.get('false_pauses')}",
          f"- Vision stats: `{json.dumps(summary.get('vision_stats'))}`"]
    if summary["errors"]:
        L += ["", "Errors:"] + [f"- {e}" for e in summary["errors"]]
    L += ["", "## Per-turn results", "", "| run | scenario | TTFAB ms | barge-in ms | correct | reply |",
          "|---|---|---|---|---|---|"]
    for r in results:
        reply = (r.get("reply") or r.get("error") or "").replace("|", "/")[:90]
        L.append(f"| {r.get('run')} | {r['scenario']} | {r.get('ttfab_ms', '')} | {r.get('barge_in_ms', '')} | "
                 f"{r.get('correct', '')} | {reply} |")
    return "\n".join(L) + "\n"


async def bench(args) -> None:
    ids = [s.id for s in SUITES[args.suite]] if args.scenarios == "all" else args.scenarios.split(",")
    if args.compare_vision:
        variants = [("vision_strategy", v) for v in args.compare_vision.split(",")]
    elif args.compare_pipeline:
        variants = [("pipeline", v) for v in args.compare_pipeline.split(",")]
    elif args.compare_llm:
        variants = [("llm_provider", v) for v in args.compare_llm.split(",")]
    elif args.compare_config:
        key, _, vals = args.compare_config.partition("=")
        variants = [(key.strip(), v.strip()) for v in vals.split(",")]
    elif args.compare_turn:
        variants = [("turn_detection", v) for v in args.compare_turn.split(",")]
    else:
        variants = [None]
    out = Path(args.out) / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    all_summaries = {}
    for variant in variants:
        strat = variant[1] if variant else None
        results: list[dict] = []
        client = BenchClient(args.url)
        await client.start()
        if variant:
            await client.send_json({"type": "config", variant[0]: strat})
            await asyncio.sleep(1.5 if variant[0] == "turn_detection" else 0.2)  # ASR reconnect
        server_cfg = client.ready.get("config")
        for run in range(1, args.runs + 1):
            await client.send_json({"type": "reset"})
            for sid in ids:
                sc = BY_ID[sid]
                if variant and sc.barge_in:
                    continue  # comparisons only need the question-answer scenarios
                r = await client.run(sc)
                if r.get("error") == "provider rate limit" and args.retry_rate_limited:
                    # A free-tier per-minute limit, not a pipeline result: let the window refill and ask
                    # the same question again, so no scenario is left without a result.
                    print(f"   retrying {sid} once after {args.retry_rate_limited:.0f}s")
                    await asyncio.sleep(args.retry_rate_limited)
                    r = await client.run(sc)
                    r["retried_after_rate_limit"] = True
                r["run"] = run
                results.append(r)
                print(f"[{strat or 'bench'} run {run}] {sid:14s} ttfab={r.get('ttfab_ms')} "
                      f"barge={r.get('barge_in_ms', r.get('barge_in_suspect_ms') and 'suspect')} correct={r.get('correct')} err={r.get('error', '')}")
                await asyncio.sleep(args.gap + random.random() * 0.2)
        summary = summarise(results, {"server_config": {**(server_cfg or {}), **({variant[0]: strat} if variant else {})},
                                      "vision_stats": client.vision_stats, "rtt_ms": pct(client.rtts),
                                      "runs": args.runs})
        await client.stop()
        tag = strat or "main"
        (out / f"results_{tag}.json").write_text(json.dumps({"summary": summary, "results": results}, indent=2))
        (out / f"summary_{tag}.md").write_text(markdown(summary, results, f"Benchmark ({tag})"))
        all_summaries[tag] = summary
        print(json.dumps({k: summary[k] for k in ("ttfab_ms", "barge_pause_ms", "barge_in_ms", "accuracy")}, indent=1))
    try:
        from .report import make_charts

        make_charts(out)
    except Exception as exc:
        print(f"[bench] charts skipped: {exc!r}")
    print(f"\nResults written to {out}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://localhost:8000/ws")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--scenarios", default="all")
    ap.add_argument("--suite", default="main", choices=sorted(SUITES),
                    help="main: the original 8 scenarios; varied: 24 different questions, pictures and speakers; all: both")
    ap.add_argument("--compare-vision", default="", help="e.g. adaptive,latest,uniform")
    ap.add_argument("--compare-pipeline", default="", help="e.g. stream,sequential")
    ap.add_argument("--compare-turn", default="", help="turn detection, e.g. vad,flux")
    ap.add_argument("--compare-llm", default="", help="model provider, e.g. groq,gemini,race")
    ap.add_argument("--retry-rate-limited", type=float, default=30.0,
                    help="seconds to wait before asking a rate-limited question once more (0 = don't retry)")
    ap.add_argument("--compare-config", default="", help="any session setting, e.g. speculate_on_interim=false,true")
    ap.add_argument("--gap", type=float, default=0.8, help="seconds of silence between scenarios")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "results"))
    asyncio.run(bench(ap.parse_args()))


if __name__ == "__main__":
    main()
