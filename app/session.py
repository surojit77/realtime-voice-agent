"""One conversation = one Session.

Pipeline (each box is its own asyncio task, connected by the event bus)::

  transport --AudioFrame--> [audio loop: VAD + ASR feed] --SpeechStarted/Paused--> [turn manager]
            --VideoFrame--> [vision loop: keyframes, fps control]                        |
                                  ASR --Transcript-------------------------------------->|
                                                                                         v
                     [response run: select frames -> VLM stream -> phrase chunker -> TTS stream]
                                                                                         |
                                                                   [output writer] <-----+

Latency tricks used here (see docs/REPORT for measurements):
* streaming ASR, flushed at the first silent frame, so the transcript is ready
  ~100-200 ms after the user stops;
* **speculative response**: the VLM+TTS run starts as soon as the final
  transcript arrives, *during* the end-of-utterance silence wait; its audio is
  held behind a gate and released the moment the pause is confirmed (or thrown
  away if the user keeps talking);
* keyframes pre-encoded, connections pre-opened, phrases sent to TTS as soon as
  the first clause is complete.
"""
from __future__ import annotations

import asyncio
import re
import dataclasses
import json
import os
import time
from dataclasses import dataclass, field

from .audio.vad import SpeechSegmenter, make_vad
from .chunker import clean, phrase_chunks
from .config import Settings
from .events import AudioFrame, Event, EventBus, SpeechPaused, SpeechStarted, Transcript, VideoFrame, now
from .output import OutputChannel
from .providers.asr import make_asr
from .providers.llm import ModelTimeout, rate_limit_wait
from .providers.tts import make_tts
from .vision.frame_buffer import FrameBuffer

CHARS_PER_SECOND = 15.0  # speaking-rate estimate for truncating interrupted replies
# A transcript ending in one of these is probably not a finished thought: wait a bit longer.
_INCOMPLETE = {"and", "or", "but", "so", "the", "a", "an", "to", "of", "with", "because", "um", "uh",
               "like", "if", "that", "my", "your", "is", "are", "what", "which", "in", "on", "for"}


def _coerce(current, value):
    """Convert a config value from JSON/CLI to the setting's type ("false" -> False, "300" -> 300)."""
    if isinstance(current, bool):
        return value if isinstance(value, bool) else str(value).strip().lower() in {"1", "true", "yes", "on"}
    return type(current)(value)


def _norm(text: str) -> str:
    return " ".join("".join(c for c in text.lower() if c.isalnum() or c.isspace()).split())


_PAST = re.compile(
    r"\b(a moment ago|moments? ago|minutes? ago|earlier|before|previous(ly)?|last time|at first|first time|"
    r"(did|had) (i|you) (show|hold|say|tell|mention)|(i|you) (showed|held|said|told|mentioned|saw)|"
    r"you (just )?saw)\b", re.I)


_SEVERAL = re.compile(
    r"\b(two|both|three|several|each|all the|chang\w*|differen\w*|compar\w*|switch\w*|swap\w*|"
    r"sequence|in order|first|then|before|after|earlier|previous\w*|moved?|went|became|just (showed|held|did))\b",
    re.I)


def needs_several_views(text: str) -> bool:
    """True when a question is about a change or several things seen over time, so the model
    needs more than the current view: "Which two colours did I just show you?", "What changed?" """
    return bool(_SEVERAL.search(text or ""))


def refers_to_past(text: str) -> bool:
    """True for questions about earlier turns: "What number did I show you a moment ago?" """
    return bool(_PAST.search(text or ""))


# A lone opener ("Now.", "So.", "Okay,") is how many questions start, followed by a short pause:
# "Now... what shape am I showing you?". The recogniser often punctuates it as a full sentence,
# so it counts as unfinished whatever punctuation it gets.
_OPENERS = {"now", "so", "okay", "ok", "well", "um", "uh", "hmm", "and", "but", "also", "then",
            "hey", "alright", "right", "look", "listen", "wait", "actually", "and now", "so now", "okay so"}


# One-word turns that are complete on their own.
_ONE_WORD_REPLIES = {"yes", "no", "yeah", "yep", "nope", "stop", "thanks", "hello", "hi", "sure", "please",
                     "why", "really", "great", "cool", "bye", "goodbye", "correct", "right", "wrong"}


_SHORT_COMPLETE = {"thank you", "thanks a lot", "no thanks", "no thank you", "got it", "that's all", "never mind",
                   "okay thanks", "ok thanks", "good job", "well done", "see you", "go on"}


def looks_incomplete(text: str) -> bool:
    t = text.strip().lower()
    if not t:
        return False
    bare = " ".join(re.sub(r"[^\w\s']", " ", t).split())
    if not bare:  # punctuation only, e.g. ","
        return False
    if bare in _OPENERS:
        return True
    words = bare.split()
    # A lone word ("What?") or a short fragment the recogniser left unpunctuated ("What shape") is
    # usually the start of a question cut by a pause. Longer unpunctuated phrases are left alone:
    # complete questions such as "Is the square blue" often arrive without a question mark.
    if len(words) == 1 and words[0] not in _ONE_WORD_REPLIES:
        return True
    if 2 <= len(words) <= 3 and t[-1] not in ".?!" and bare not in _SHORT_COMPLETE:
        return True
    if t[-1] in ".?!":
        return False
    return t.replace(",", " ").split()[-1] in _INCOMPLETE or t.endswith(",")


def ms(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else round((a - b) * 1000, 1)


@dataclass
class TurnRun:
    turn_id: int
    user_text: str
    speech_end_t: float
    eos_seq: int
    utt_start_t: float
    committed: bool
    gate: asyncio.Event = field(default_factory=asyncio.Event)
    task: asyncio.Task | None = None
    held_audio: list = field(default_factory=list)
    chunk_idx: int = 0
    audio_sent: bool = False
    audio_bytes: int = 0
    reply_text: str = ""
    finished: bool = False
    t: dict = field(default_factory=dict)  # timestamps
    info: dict = field(default_factory=dict)


class Session:
    def __init__(self, cfg: Settings, llm, out: OutputChannel, session_id: str) -> None:
        self.cfg = dataclasses.replace(cfg)  # per-session copy (benchmarks may override knobs)
        self.llm = llm
        self.out = out
        self.id = session_id
        self.bus = EventBus()
        self.vad = make_vad(cfg.vad_provider, cfg.vad_model_path, cfg.energy_vad_db)
        self.seg = SpeechSegmenter(cfg.vad_threshold, cfg.vad_neg_threshold, cfg.vad_start_frames)
        self.asr = make_asr(cfg)
        self.tts = make_tts(cfg)
        self.vision = FrameBuffer(cfg)
        self.history: list[dict] = []
        self.turn_counter = 0
        self.run: TurnRun | None = None
        self.speaking_until = 0.0
        # utterance state
        self.utt_start_t: float | None = None
        self.pause: SpeechPaused | None = None
        self.pause_gen = 0
        self.capture_requested_t = 0.0
        self.committed = False
        self.final_text: str | None = None
        self.final_t: float | None = None
        self.latest_text = ""
        self._tasks: list[asyncio.Task] = []
        self._fps_sent = 0.0
        self._last_run: TurnRun | None = None
        self.transport = "websocket"
        self._bpause: dict | None = None  # barge-in stage 1 (playback paused, not yet confirmed)
        self._brun = 0
        self._brun_start = (0, 0.0)
        self.interim_restarts = 0
        self.llm_cooldown_until = 0.0
        self._commit_t = 0.0
        self._audio_q = self.bus.subscribe(AudioFrame)
        self._video_q = self.bus.subscribe(VideoFrame, maxsize=4)  # only the newest frames matter
        self._ctl_q = self.bus.subscribe(SpeechStarted, SpeechPaused, Transcript, Event)
        os.makedirs(cfg.metrics_dir, exist_ok=True)
        self._metrics_path = os.path.join(cfg.metrics_dir, "turns.jsonl")

    # ------------------------------------------------------------- lifecycle
    def _wire_asr(self) -> None:
        self.asr.on_transcript = lambda text, final: self.bus.publish(Transcript(text, final))
        self.asr.on_turn = lambda event, text: self.bus.publish(Event("turn", {"event": event, "text": text}))

    async def _swap_asr(self) -> None:
        """Switch turn detection at runtime (benchmark comparisons)."""
        old, hint = self.asr, self.asr.hint
        self.asr = make_asr(self.cfg)
        self.asr.hint = hint
        self._wire_asr()
        await self.asr.start()
        await old.close()
        self.out.send_json({"type": "config_ack", "config": self.cfg.summary()})

    async def start(self) -> None:
        self._wire_asr()
        await self.asr.start()
        try:
            await self.tts.start()
        except Exception as exc:
            print(f"[session] TTS connect failed (will retry per turn): {exc!r}")
        self._tasks = [
            asyncio.create_task(self._audio_loop()),
            asyncio.create_task(self._video_loop()),
            asyncio.create_task(self._turn_loop()),
            asyncio.create_task(self._stats_loop()),
        ]
        self.out.send_json({
            "type": "ready",
            "session": self.id,
            "config": self.cfg.summary(),
            "transport": self.transport,
            "tts_sample_rate": self.cfg.tts_sample_rate,
        })
        self._send_video_config(self.cfg.vision_fps_min)

    async def close(self) -> None:
        if self.run and self.run.task:
            self.run.task.cancel()
        for t in self._tasks:
            t.cancel()
        await self.asr.close()
        await self.tts.close()

    # ---------------------------------------------------------- ingestion API
    def on_audio(self, seq: int, pcm: bytes) -> None:
        self.bus.publish(AudioFrame(seq, pcm))

    def on_video(self, seq: int, jpeg: bytes) -> None:
        self.bus.publish(VideoFrame(seq, jpeg))

    def on_control(self, msg: dict) -> None:
        kind = msg.get("type")
        if kind == "ping":
            self.out.send_json({"type": "pong", "t": msg.get("t")})
        elif kind == "hint" and self.cfg.allow_debug_hints:
            self.asr.hint = msg.get("text", "")
        elif kind == "reset":
            self.history.clear()
        elif kind == "config" and self.cfg.allow_debug_hints:
            for key in ("vision_strategy", "vision_max_images", "speculative", "speculate_on_interim", "pipeline",
                        "eou_silence_ms", "vision_enabled", "turn_detection", "llm_provider", "vision_fresh_wait_ms", "vision_views_by_question", "vision_max_side", "llm_history_turns", "chunk_first_min_words", "chunk_first_max_words", "chunk_first_flush_ms",
                        "barge_pause_threshold", "barge_confirm_frames", "vad_start_frames"):
                if key in msg:
                    setattr(self.cfg, key, _coerce(getattr(self.cfg, key), msg[key]))
            if "llm_provider" in msg:
                from .providers.llm import make_llm

                self.llm = make_llm(self.cfg)  # this session only (benchmark comparisons)
            if "turn_detection" in msg:
                asyncio.create_task(self._swap_asr())
            else:
                self.out.send_json({"type": "config_ack", "config": self.cfg.summary()})
        elif kind == "playback" and msg.get("event") == "drained":
            if self.run is None or self.run.finished:
                self.speaking_until = min(self.speaking_until, now())

    # ------------------------------------------------------------ audio loop
    async def _audio_loop(self) -> None:
        while True:
            f: AudioFrame = await self._audio_q.get()
            backlog = self._audio_q.qsize()
            if backlog > 10 and backlog % 10 == 1:  # > 320 ms behind real time
                print(f"[session] audio processing is {backlog * 32} ms behind")
            self.asr.push_audio(f.pcm)
            prob = self.vad(f.pcm)
            self._barge_detect(prob, f)
            o = self.seg.update(prob, f.seq, f.t)
            if o.started or o.resumed:
                self.bus.publish(SpeechStarted(o.onset_seq, o.onset_t, resumed=o.resumed))
            elif o.paused:
                self.bus.publish(SpeechPaused(o.last_voiced_seq, o.last_voiced_t))

    def _barge_detect(self, prob: float, f: AudioFrame) -> None:
        """Two-stage barge-in while the agent is speaking.

        Stage 1 (pause): the first frame that is probably speech pauses playback at once.
        Stage 2 (cancel): BARGE_CONFIRM_FRAMES frames of clear speech confirm the interruption
        and cancel generation + synthesis. If speech is not confirmed within
        BARGE_PAUSE_MAX_MS (a cough, a knock), playback resumes where it paused.
        """
        cfg = self.cfg
        if not cfg.barge_in_enabled:
            return
        active = self._agent_active() and not self.seg.in_speech
        if active:
            if self._bpause is None and prob >= cfg.barge_pause_threshold:
                self._bpause = {"t": now(), "onset_t": f.t, "seq": f.seq}
                self.out.send_json_urgent({"type": "pause", "onset_seq": f.seq})
            if prob >= cfg.vad_threshold:
                if self._brun == 0:
                    self._brun_start = (f.seq, f.t)
                self._brun += 1
            elif prob < cfg.vad_neg_threshold:
                self._brun = 0
            if self._brun >= cfg.barge_confirm_frames:
                self._brun = 0
                self.seg.force_start()  # the normal segmenter will not report this start again
                self.bus.publish(SpeechStarted(*self._brun_start, resumed=False))
        else:
            self._brun = 0
        if (self._bpause is not None and not self.seg.in_speech
                and now() - self._bpause["t"] > cfg.barge_pause_max_ms / 1000):
            self._bpause = None  # false alarm: carry on speaking
            self.out.send_json_urgent({"type": "resume"})

    # ----------------------------------------------------------- vision loop
    async def _video_loop(self) -> None:
        while True:
            f: VideoFrame = await self._video_q.get()
            # drop stale frames if analysis falls behind
            while not self._video_q.empty():
                f = self._video_q.get_nowait()
            try:
                await self.vision.ingest(f.seq, f.t, f.jpeg)
            except Exception as exc:
                print(f"[vision] bad frame: {exc!r}")
                continue
            fps = self.vision.target_fps()
            if abs(fps - self._fps_sent) >= 0.5:
                self._send_video_config(fps)

    def _send_video_config(self, fps: float) -> None:
        self._fps_sent = fps
        self.out.send_json({"type": "video_config", "fps": fps, "max_side": self.cfg.vision_capture_side,
                            "enabled": self.cfg.vision_enabled})

    async def _stats_loop(self) -> None:
        while True:
            await asyncio.sleep(2.0)
            self.out.send_json({"type": "vision_stats", **self.vision.stats.as_dict()})

    # ----------------------------------------------------------- turn manager
    async def _turn_loop(self) -> None:
        while True:
            evt = await self._ctl_q.get()
            try:
                if isinstance(evt, SpeechStarted):
                    await self._on_speech_started(evt)
                elif isinstance(evt, SpeechPaused):
                    await self._on_speech_paused(evt)
                elif isinstance(evt, Transcript):
                    await self._on_transcript(evt)
                elif isinstance(evt, Event):
                    await self._on_event(evt)
            except Exception as exc:  # never let one bad event kill the session
                import traceback

                traceback.print_exc()
                print(f"[session] error handling {evt!r}: {exc!r}")

    def _agent_active(self) -> bool:
        r = self.run
        if r is not None and r.audio_sent and not r.finished:
            return True
        return now() < self.speaking_until

    async def _on_speech_started(self, e: SpeechStarted) -> None:
        self.vision.set_speaking(True)
        asyncio.create_task(self._prewarm())
        if self.cfg.barge_in_enabled and self._agent_active():
            await self._barge_in(e)
            self._new_utterance(e)
        elif self.run is not None and not self.run.audio_sent:
            # User kept talking before we said anything: drop the (speculative or
            # committed) run and treat this as a continuation of the same utterance.
            if self.run.committed:
                self.out.send_json({"type": "turn_cancel", "turn": self.run.turn_id})
            await self._cancel_run(self.run, reason="continuation")
            self.run = None
            self._continue_utterance()
        elif self.pause is not None:
            # Speech resumed after a pause and nothing has been said yet: same utterance.
            self._continue_utterance()
        else:
            self._new_utterance(e)
        self.out.send_json({"type": "state", "state": "user_speaking"})

    def _new_utterance(self, e: SpeechStarted) -> None:
        self.utt_start_t = e.onset_t
        self.latest_text = ""
        self.interim_restarts = 0
        self.asr.reset_utterance()
        self.asr.mark_utterance_start()
        self._continue_utterance()

    def _continue_utterance(self) -> None:
        self.pause = None
        self.pause_gen += 1  # invalidates pending EOU timers
        self.committed = False
        self.final_text = None

    async def _prewarm(self) -> None:
        try:
            await self.tts.ensure_connected()
        except Exception as exc:
            print(f"[session] TTS prewarm failed: {exc!r}")

    async def _on_speech_paused(self, e: SpeechPaused) -> None:
        if self.utt_start_t is None:
            return
        self.pause = e
        self.pause_gen += 1
        gen = self.pause_gen
        # Ask the client for a frame right now, so the answer sees the view as it is when the
        # user stops talking, even if the camera rate is low (1 fps when the scene is still).
        if self.cfg.vision_enabled:
            self.capture_requested_t = now()
            self.out.send_json_urgent({"type": "capture_now"})
        self.final_text = None
        self.final_t = None
        self.committed = False
        if self.asr.turn_based:  # the ASR model decides when the turn ends (Flux)
            self.out.send_json({"type": "state", "state": "pause"})
            return
        await self.asr.finalize()
        if (self.cfg.speculative and self.cfg.speculate_on_interim and self.run is None
                and now() >= self.llm_cooldown_until
                and self.latest_text.strip()):
            # start on the interim transcript; confirmed or restarted when the final arrives
            self._start_run(committed=False, text=self.latest_text, from_interim=True)
        wait = self.cfg.eou_silence_ms / 1000 - (now() - e.last_voiced_t)
        asyncio.create_task(self._later(max(0.0, wait), Event("eou", {"gen": gen})))
        asyncio.create_task(self._later(self.cfg.asr_finalize_timeout_ms / 1000, Event("asr_timeout", {"gen": gen})))
        self.out.send_json({"type": "state", "state": "pause"})

    async def _later(self, delay: float, evt: Event) -> None:
        await asyncio.sleep(delay)
        self.bus.publish(evt)

    async def _on_transcript(self, t: Transcript) -> None:
        self.latest_text = t.text
        self.out.send_json({"type": "transcript", "text": t.text, "final": t.is_final})
        if self.asr.turn_based:
            return  # turn events drive the response instead
        if t.is_final and self.pause is not None and self.final_text is None:
            await self._have_final(t.text, t.t)

    async def _have_final(self, text: str, t: float) -> None:
        self.final_text, self.final_t = text.strip(), t
        run = self.run
        if run is not None and run.info.get("from_interim") and not run.info.get("confirmed"):
            if _norm(run.user_text) == _norm(self.final_text):
                run.info["confirmed"] = True
                run.t["final"] = t
                if run.info.get("gate_waiting_final"):
                    self._open_gate(run)
                return
            if run.audio_sent:
                return  # too late to change what is being said
            await self._cancel_run(run, reason="interim_mismatch")
            self.run = None
            self.interim_restarts += 1
        speculate = self.cfg.speculative and now() >= self.llm_cooldown_until
        if self.run is None and (self.committed or speculate):
            self._start_run(committed=self.committed)

    async def _on_turn(self, event: str, text: str) -> None:
        """Model-based turn detection (Flux): eager draft, resume, final end of turn."""
        if not text:
            return
        if self.utt_start_t is None:  # VAD missed the onset (very soft speech)
            self.utt_start_t = now() - 1.0
        if self.pause is None:
            self.pause = SpeechPaused(self.seg.last_voiced_seq, self.seg.last_voiced_t or now())
        run = self.run
        if event == "EagerEndOfTurn":
            if run is None and self.cfg.speculative and now() >= self.llm_cooldown_until:
                self.final_text, self.final_t = text, now()
                self._start_run(committed=False, text=text)
                if self.run:
                    self.run.info["eager"] = True
        elif event == "TurnResumed":
            if run is not None and not run.audio_sent:
                if run.committed:
                    self.out.send_json({"type": "turn_cancel", "turn": run.turn_id})
                await self._cancel_run(run, reason="turn_resumed")
                self.run = None
        elif event == "EndOfTurn":
            if run is not None and run.committed:
                return
            if run is not None and not run.audio_sent and _norm(run.user_text) != _norm(text):
                await self._cancel_run(run, reason="eot_mismatch")
                self.run = None
            self.final_text, self.final_t = text, (run.t.get("final") if self.run else None) or now()
            self._commit()

    async def _on_event(self, e: Event) -> None:
        if e.name == "turn":
            await self._on_turn(e.data["event"], e.data["text"])
            return
        if e.data.get("gen") != self.pause_gen or self.pause is None:
            return  # stale timer
        if e.name == "eou":
            if self.seg.voiced_run > 0:
                # voice is coming back but not yet confirmed as speech: re-check shortly
                asyncio.create_task(self._later(0.064, Event("eou", {"gen": self.pause_gen})))
            elif (self.final_text is not None and looks_incomplete(self.final_text)
                  and not e.data.get("extended")):
                asyncio.create_task(self._later(self.cfg.eou_incomplete_extra_ms / 1000,
                                                Event("eou", {"gen": self.pause_gen, "extended": True})))
            else:
                self._commit()
        elif e.name == "asr_timeout" and self.final_text is None:
            print("[session] ASR finalize timed out; using latest transcript")
            await self._have_final(self.latest_text, now())

    def _commit(self) -> None:
        """The pause lasted EOU_SILENCE_MS: the user's turn is over."""
        self.committed = True
        self.seg.end_utterance()
        self.vision.set_speaking(False)
        commit_t = self._commit_t = now()
        if self.run is not None:
            self.run.t["commit"] = commit_t
            if self.run.info.get("from_interim") and not self.run.info.get("confirmed"):
                self.run.info["gate_waiting_final"] = True  # never speak an unconfirmed transcript
            else:
                self._open_gate(self.run)
        elif self.final_text is not None:
            self._start_run(committed=True)
        self.out.send_json({"type": "state", "state": "thinking"})

    # -------------------------------------------------------------- response
    def _start_run(self, committed: bool, text: str | None = None, from_interim: bool = False) -> None:
        text = (text if text is not None else self.final_text or "").strip()
        if not text:
            if committed:  # noise or empty transcript: back to listening
                self._end_utterance_state()
                self.out.send_json({"type": "state", "state": "listening"})
            return
        self.turn_counter += 1
        run = TurnRun(
            turn_id=self.turn_counter, user_text=text, speech_end_t=self.pause.last_voiced_t,
            eos_seq=self.pause.last_voiced_seq, utt_start_t=self.utt_start_t or self.pause.last_voiced_t,
            committed=committed,
        )
        run.t.update(final=self.final_t, run_start=now())
        if committed:
            run.t["commit"] = self._commit_t or now()
            run.gate.set()
            self._announce(run)
        run.info["speculative"] = not committed
        run.info["from_interim"] = from_interim
        run.info["interim_restarts"] = self.interim_restarts
        self.run = run
        run.task = asyncio.create_task(self._respond(run))

    def _announce(self, run: TurnRun) -> None:
        self.out.send_json({"type": "turn_start", "turn": run.turn_id, "eos_seq": run.eos_seq,
                            "user_text": run.user_text})

    def _open_gate(self, run: TurnRun) -> None:
        run.committed = True
        run.gate.set()
        self._announce(run)
        for pcm in run.held_audio:
            self._emit_audio(run, pcm)
        run.held_audio.clear()

    def _emit_audio(self, run: TurnRun, pcm: bytes) -> None:
        if not run.audio_sent:
            run.audio_sent = True
            run.t["first_audio_sent"] = now()
            self.asr.reset_utterance()  # point of no return for this utterance
            self._end_utterance_state()
            self.out.send_json({"type": "state", "state": "speaking"})
        self.out.send_audio(run.turn_id, run.chunk_idx, pcm)
        run.chunk_idx += 1
        run.audio_bytes += len(pcm)

    def _end_utterance_state(self) -> None:
        self.utt_start_t = None
        self.pause = None
        self.pause_gen += 1
        self.final_text = None

    def _messages(self, user_text: str, images: list[str]) -> list[dict]:
        msgs = [{"role": "system", "content": self.cfg.system_prompt}]
        msgs += self.history[-2 * self.cfg.llm_history_turns :]
        if images and self.history and refers_to_past(user_text):
            # Small models tend to answer from the current image ("I don't see a number") even when the
            # question is about something shown earlier; say plainly where the answer lives.
            user_text = ("[This question is about something from earlier in this conversation. Answer it from "
                         "the conversation above; the camera may no longer show it.]\n" + user_text)
        if images:
            k = self.vision.last_panels
            if k > 1:
                hint = (f"[Camera: one image with {k} views side by side, oldest on the left. "
                        f"View {k} (right-most, marked NOW) is what the camera shows right now.]")
            elif len(images) > 1:
                hint = "[Camera: images in time order; the last one is what the camera shows right now.]"
            else:
                hint = "[Camera: current view.]"
            content = [{"type": "text", "text": f"{hint}\n{user_text}"}]
            content += [{"type": "image_url", "image_url": {"url": u}} for u in images]
            msgs.append({"role": "user", "content": content})
        else:
            msgs.append({"role": "user", "content": user_text})
        return msgs

    async def _respond(self, run: TurnRun) -> None:
        try:
            if now() < self.llm_cooldown_until:
                await run.gate.wait()  # don't spend quota; just explain once the turn is confirmed
                raise RuntimeError(f"429 rate limit: try again in {self.llm_cooldown_until - now():.1f}s")
            if self.cfg.vision_enabled and self.cfg.vision_fresh_wait_ms > 0 and self.capture_requested_t:
                fresh = await self.vision.wait_newer(self.capture_requested_t, self.cfg.vision_fresh_wait_ms / 1000)
                run.info["fresh_frame"] = fresh
            views = None
            if self.cfg.vision_views_by_question and not needs_several_views(run.user_text):
                views = 1  # one current view is enough: fewer pixels for the model to read
            run.info["views_cap"] = views or self.cfg.vision_max_images
            images = await self.vision.select(run.utt_start_t, views)
            run.t["vision_done"] = now()
            run.info["images"] = len(images)
            if self.cfg.vision_debug_dir and images:  # save exactly what the model was shown
                import base64 as _b64

                os.makedirs(self.cfg.vision_debug_dir, exist_ok=True)
                for i, url in enumerate(images):
                    path = os.path.join(self.cfg.vision_debug_dir, f"{self.id}-turn{run.turn_id}-{i}.jpg")
                    with open(path, "wb") as fh:
                        fh.write(_b64.b64decode(url.split(",", 1)[1]))
            messages = self._messages(run.user_text, images)

            async def tokens():
                run.t["llm_start"] = now()
                agen = self.llm.stream(messages)
                try:  # never leave the user in silence: give up if the first token is too slow
                    first = await asyncio.wait_for(agen.__anext__(), self.cfg.llm_first_token_timeout_s)
                except StopAsyncIteration:
                    return
                except asyncio.TimeoutError:
                    await agen.aclose()
                    raise ModelTimeout(f"no answer from the model within {self.cfg.llm_first_token_timeout_s:g} s")
                run.t["llm_first_token"] = now()
                run.info["llm"] = getattr(self.llm, "last_winner", None) or self.llm.name
                yield first
                async for tok in agen:
                    yield tok
                run.t["llm_done"] = now()

            async def phrases():
                if self.cfg.pipeline == "sequential":
                    # Baseline for comparison: wait for the whole reply, then synthesise it in one go.
                    text = clean("".join([t async for t in tokens()])).strip()
                    run.t["first_phrase"] = now()
                    run.reply_text = text + " "
                    if run.committed:
                        self.out.send_json({"type": "agent_text", "turn": run.turn_id, "text": text})
                    if text:
                        yield text
                    return
                async for p in phrase_chunks(tokens(), self.cfg.chunk_first_min_words, self.cfg.chunk_first_max_words,
                                             first_flush_ms=self.cfg.chunk_first_flush_ms):
                    if "first_phrase" not in run.t:
                        run.t["first_phrase"] = now()
                    run.reply_text += p
                    if run.committed:
                        self.out.send_json({"type": "agent_text", "turn": run.turn_id, "text": p})
                    yield p

            async for pcm in self.tts.synth(run.turn_id, phrases()):
                if "tts_first_audio" not in run.t:
                    run.t["tts_first_audio"] = now()
                if run.gate.is_set():
                    self._emit_audio(run, pcm)
                else:
                    run.held_audio.append(pcm)
            # synthesis finished; if still speculative, wait for commit
            await run.gate.wait()
            run.finished = True
            dur = run.audio_bytes / 2 / self.cfg.tts_sample_rate
            run.info["audio_s"] = round(dur, 2)
            if run.audio_sent:
                self.speaking_until = run.t["first_audio_sent"] + dur + 0.25
            self.history += [
                {"role": "user", "content": run.user_text},
                {"role": "assistant", "content": run.reply_text.strip()},
            ]
            self.out.send_json({"type": "turn_end", "turn": run.turn_id, "interrupted": False,
                                "text": run.reply_text.strip()})
            if not run.audio_sent:
                self._end_utterance_state()
            run.info["in_history"] = True
            self._last_run = run
            self._record(run, interrupted=False)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            wait_s = rate_limit_wait(exc)
            if wait_s is not None:
                self.llm_cooldown_until = now() + wait_s
                print(f"[session] LLM rate-limited; cooling down {wait_s:.0f}s")
                if run.committed and not run.audio_sent:
                    await self._speak_notice(run, f"Sorry, I've hit my usage limit. Please ask again in about "
                                                  f"{max(1, round(wait_s))} seconds.")
            elif isinstance(exc, ModelTimeout):
                print(f"[session] {exc}")
                if run.committed and not run.audio_sent:
                    await self._speak_notice(run, "Sorry, the model is taking too long right now. "
                                                  "Please ask me again.")
            else:
                import traceback

                traceback.print_exc()
            run.finished = True
            if not run.committed:
                # a speculative attempt failed: drop it quietly; the confirmed turn will retry or explain
                if self.run is run:
                    self.run = None
                return
            msg = (f"Model rate limit reached (free tier). Retry in ~{round(wait_s)} s."
                   if wait_s is not None else
                   "The model did not answer in time; please ask again." if isinstance(exc, ModelTimeout)
                   else str(exc)[:300])
            self.out.send_json({"type": "error", "turn": run.turn_id, "message": msg})
            self.out.send_json({"type": "turn_end", "turn": run.turn_id, "interrupted": False,
                                "text": run.reply_text})
            if self.run is run:
                self._end_utterance_state()
        finally:
            if self.run is run and run.finished:
                self.run = None

    async def _speak_notice(self, run: TurnRun, text: str) -> None:
        """Say a short fixed sentence (used when the model is unavailable)."""
        async def one():
            yield text

        try:
            async for pcm in self.tts.synth(run.turn_id, one()):
                self._emit_audio(run, pcm)
            run.reply_text = text
            self.speaking_until = now() + run.audio_bytes / 2 / self.cfg.tts_sample_rate + 0.25
        except Exception as exc:
            print(f"[session] could not speak notice: {exc!r}")

    async def _cancel_run(self, run: TurnRun, reason: str) -> float:
        """Stop generation + synthesis without waiting on any network call.

        The TTS's local state is cancelled first (so no stale audio can reach the next turn)
        and its provider message goes out in the background; the VLM stream is cancelled
        in the same step.
        """
        self.tts.cancel_nowait()
        if run.task and not run.task.done():
            run.task.cancel()
        run.finished = True
        run.info["cancel_reason"] = reason
        return now()

    async def _barge_in(self, e: SpeechStarted) -> None:
        t_detect = e.t
        run = self.run if self.run is not None else self._last_run
        dropped = self.out.clear_audio()  # unsent audio never leaves the server
        self.out.send_json_urgent({"type": "interrupt", "turn": run.turn_id if run else None,
                                   "onset_seq": e.onset_seq})
        pause, self._bpause = self._bpause, None
        t_cancelled = now()
        gen_stop_ms = None
        if run is not None and run.task is not None and not run.task.done():
            await self._cancel_run(run, "barge_in")
            t_gen = now()
            try:
                await asyncio.wait_for(asyncio.shield(run.task), 0.25)
            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                pass
            gen_stop_ms = ms(now(), t_detect)
            t_cancelled = max(t_cancelled, t_gen)
        played_s = max(0.0, now() - run.t.get("first_audio_sent", now())) if run else 0.0
        if run is not None:
            spoken = run.reply_text[: int(played_s * CHARS_PER_SECOND)].strip()
            truncated = {"role": "assistant", "content": (spoken + "... [interrupted by the user]").strip()}
            if run.info.get("in_history") and self.history and self.history[-1]["role"] == "assistant":
                self.history[-1] = truncated  # reply finished generating but was cut off while playing
            else:
                self.history += [{"role": "user", "content": run.user_text}, truncated]
            self.out.send_json({"type": "turn_end", "turn": run.turn_id, "interrupted": True, "text": spoken})
            run.info["barge_in"] = {
                "onset_to_detect_ms": ms(t_detect, e.onset_t),
                "detect_to_cancel_ms": ms(t_cancelled, t_detect),
                "generation_stopped_ms": gen_stop_ms,
                "audio_chunks_dropped_server": dropped,
                "onset_to_pause_ms": ms(pause["t"], pause["onset_t"]) if pause else None,
                "pause_lead_ms": ms(t_detect, pause["t"]) if pause else None,
                "onset_seq": e.onset_seq,
            }
            self._record(run, interrupted=True)
            if self.run is run:
                self.run = None
        self.speaking_until = 0.0

    # --------------------------------------------------------------- metrics
    def _record(self, run: TurnRun, interrupted: bool) -> None:
        t = run.t
        rec = {
            "type": "metrics",
            "session": self.id,
            "turn": run.turn_id,
            "ts": time.time(),
            "user_text": run.user_text,
            "reply_text": run.reply_text.strip(),
            "interrupted": interrupted,
            "speculative": run.info.get("speculative", False),
            "from_interim": run.info.get("from_interim", False),
            "interim_restarts": run.info.get("interim_restarts", 0),
            "images": run.info.get("images"),
            "fresh_frame": run.info.get("fresh_frame"),
            "views_cap": run.info.get("views_cap"),
            "audio_s": run.info.get("audio_s"),
            # all relative to the arrival of the user's last voiced audio frame
            "asr_final_ms": ms(t.get("final"), run.speech_end_t),
            "eou_commit_ms": ms(t.get("commit"), run.speech_end_t),
            "run_start_ms": ms(t.get("run_start"), run.speech_end_t),
            "vision_select_ms": ms(t.get("vision_done"), t.get("run_start")),
            "llm_ttft_ms": ms(t.get("llm_first_token"), t.get("llm_start")),
            "first_phrase_ms": ms(t.get("first_phrase"), run.speech_end_t),
            "tts_ttfb_ms": ms(t.get("tts_first_audio"), t.get("first_phrase")),
            "ttfab_server_ms": ms(t.get("first_audio_sent"), run.speech_end_t),
            "usage": getattr(self.llm, "last_usage", None),
            "llm": run.info.get("llm"),
            "barge_in": run.info.get("barge_in"),
            "config": self.cfg.summary(),
            "transport": self.transport,
        }
        self.out.send_json(rec)
        # A reply that finished generating and was then interrupted while playing is recorded
        # once as a turn; the interruption is appended as its own small line, not a duplicate.
        line = rec if not run.info.get("recorded") else {
            "type": "barge_in", "session": self.id, "turn": run.turn_id, "ts": rec["ts"], "barge_in": rec["barge_in"]}
        run.info["recorded"] = True
        try:
            with open(self._metrics_path, "a") as fh:
                fh.write(json.dumps(line) + "\n")
        except OSError:
            pass
