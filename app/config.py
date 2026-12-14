"""Runtime configuration, loaded from environment variables (and an optional .env file).

Every tunable that affects latency or quality lives here so benchmarks can sweep
them without code changes.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # optional dependency
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover
    pass

ROOT = Path(__file__).resolve().parent.parent


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _int(name: str, default: int) -> int:
    return int(_env(name, str(default)))


def _float(name: str, default: float) -> float:
    return float(_env(name, str(default)))


def _bool(name: str, default: bool) -> bool:
    return _env(name, "1" if default else "0").lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    # ---- API keys -----------------------------------------------------------
    deepgram_api_key: str = field(default_factory=lambda: _env("DEEPGRAM_API_KEY"))
    groq_api_key: str = field(default_factory=lambda: _env("GROQ_API_KEY"))
    cartesia_api_key: str = field(default_factory=lambda: _env("CARTESIA_API_KEY"))

    # ---- Provider selection ("auto" picks the real provider if its key exists, else mock)
    asr_provider: str = field(default_factory=lambda: _env("ASR_PROVIDER", "auto"))  # deepgram|groq|mock
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "auto"))  # openai|mock
    tts_provider: str = field(default_factory=lambda: _env("TTS_PROVIDER", "auto"))  # deepgram|cartesia|mock
    vad_provider: str = field(default_factory=lambda: _env("VAD_PROVIDER", "silero"))  # silero|energy

    # ---- ASR ---------------------------------------------------------------
    deepgram_stt_model: str = field(default_factory=lambda: _env("DEEPGRAM_STT_MODEL", "nova-3"))
    groq_whisper_model: str = field(default_factory=lambda: _env("GROQ_WHISPER_MODEL", "whisper-large-v3-turbo"))
    asr_language: str = field(default_factory=lambda: _env("ASR_LANGUAGE", "en"))
    asr_finalize_timeout_ms: int = field(default_factory=lambda: _int("ASR_FINALIZE_TIMEOUT_MS", 700))

    # ---- LLM / VLM (any OpenAI-compatible endpoint; Groq by default) ----------
    llm_base_url: str = field(default_factory=lambda: _env("LLM_BASE_URL", "https://api.groq.com/openai/v1"))
    llm_api_key: str = field(default_factory=lambda: _env("LLM_API_KEY") or _env("GROQ_API_KEY"))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "qwen/qwen3.8-27b"))
    llm_max_tokens: int = field(default_factory=lambda: _int("LLM_MAX_TOKENS", 140))
    llm_temperature: float = field(default_factory=lambda: _float("LLM_TEMPERATURE", 0.3))
    llm_history_turns: int = field(default_factory=lambda: _int("LLM_HISTORY_TURNS", 8))
    # Qwen 3.8 on Groq can think before answering; "none" disables that (essential for latency).
    llm_reasoning_effort: str = field(default_factory=lambda: _env("LLM_REASONING_EFFORT", "none"))
    gemini_api_key: str = field(default_factory=lambda: _env("GEMINI_API_KEY"))
    gemini_base_url: str = field(
        default_factory=lambda: _env("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
    )
    gemini_model: str = field(default_factory=lambda: _env("GEMINI_MODEL", "gemini-flash-lite-latest"))
    # auto = "none" for Gemini 2.5 (thinking off), "minimal" for Gemini 3+ (stepped to "low" if refused)
    gemini_reasoning_effort: str = field(default_factory=lambda: _env("GEMINI_REASONING_EFFORT", "auto"))
    # Self-hosted vision model (e.g. vLLM on a GPU next to the server): no rate limits, no internet hop.
    local_llm_url: str = field(default_factory=lambda: _env("LOCAL_LLM_URL", ""))  # e.g. http://127.0.0.1:8001/v1
    local_llm_api_key: str = field(default_factory=lambda: _env("LOCAL_LLM_API_KEY", "local"))  # vLLM --api-key
    local_llm_model: str = field(default_factory=lambda: _env("LOCAL_LLM_MODEL", "Qwen/Qwen3-VL-4B-Instruct"))
    # Self-hosted model only: rounds of real-shaped warm-up questions at startup (0 = off)
    llm_warmup_questions: int = field(default_factory=lambda: _int("LLM_WARMUP_QUESTIONS", 3))
    llm_first_token_timeout_s: float = field(default_factory=lambda: _float("LLM_FIRST_TOKEN_TIMEOUT_S", 4.0))
    llm_include_usage: bool = field(default_factory=lambda: _bool("LLM_INCLUDE_USAGE", True))

    # ---- TTS ---------------------------------------------------------------
    tts_sample_rate: int = field(default_factory=lambda: _int("TTS_SAMPLE_RATE", 24000))
    deepgram_tts_model: str = field(default_factory=lambda: _env("DEEPGRAM_TTS_MODEL", "aura-2-thalia-en"))
    # Deepgram voice: at session start, open this many connections, time a tiny test phrase on
    # each and keep the fastest (0 or 1 = a single connection). To be measured.
    tts_probe_connections: int = field(default_factory=lambda: _int("TTS_PROBE_CONNECTIONS", 0))
    cartesia_model: str = field(default_factory=lambda: _env("CARTESIA_MODEL", "sonic-3"))
    cartesia_voice_id: str = field(
        default_factory=lambda: _env("CARTESIA_VOICE_ID", "a0e99841-438c-4a64-b679-ae501e7d6091")
    )
    cartesia_version: str = field(default_factory=lambda: _env("CARTESIA_VERSION", "2025-04-16"))

    # ---- Voice activity detection / turn taking -----------------------------
    vad_model_path: str = field(default_factory=lambda: _env("VAD_MODEL_PATH", str(ROOT / "models" / "silero_vad.onnx")))
    vad_threshold: float = field(default_factory=lambda: _float("VAD_THRESHOLD", 0.5))
    vad_neg_threshold: float = field(default_factory=lambda: _float("VAD_NEG_THRESHOLD", 0.35))
    vad_start_frames: int = field(default_factory=lambda: _int("VAD_START_FRAMES", 3))  # 3 x 32 ms
    eou_silence_ms: int = field(default_factory=lambda: _int("EOU_SILENCE_MS", 220))
    eou_incomplete_extra_ms: int = field(default_factory=lambda: _int("EOU_INCOMPLETE_EXTRA_MS", 400))
    # vad = Silero pause + streaming ASR (measured setup); flux = Deepgram Flux model-based turn detection
    turn_detection: str = field(default_factory=lambda: _env("TURN_DETECTION", "vad"))
    flux_eager_threshold: float = field(default_factory=lambda: _float("FLUX_EAGER_EOT_THRESHOLD", 0.4))
    flux_eot_threshold: float = field(default_factory=lambda: _float("FLUX_EOT_THRESHOLD", 0.7))
    flux_eot_timeout_ms: int = field(default_factory=lambda: _int("FLUX_EOT_TIMEOUT_MS", 2000))
    preroll_ms: int = field(default_factory=lambda: _int("PREROLL_MS", 320))
    speculative: bool = field(default_factory=lambda: _bool("SPECULATIVE", True))
    # "stream" = VLM tokens -> phrases -> TTS while generating; "sequential" = baseline, TTS after the full reply
    pipeline: str = field(default_factory=lambda: _env("PIPELINE", "stream"))
    rtc_ice_servers: str = field(default_factory=lambda: _env("RTC_ICE_SERVERS", ""))
    allowed_origins: str = field(default_factory=lambda: _env("ALLOWED_ORIGINS", ""))
    # Start the model on the transcript's first draft (checked against the final one before any
    # audio plays). "auto": on for a self-hosted model, where a discarded attempt costs nothing
    # (measured -142 ms median on a Kaggle T4); off for hosted free tiers, where it spends quota.
    speculate_on_interim_mode: str = field(default_factory=lambda: _env("SPECULATE_ON_INTERIM", "auto").lower())
    speculate_on_interim: bool = False  # resolved in __post_init__
    barge_in_enabled: bool = field(default_factory=lambda: _bool("BARGE_IN", True))
    # Two-stage barge-in: pause the agent's voice on the first likely-speech frame, cancel once confirmed
    barge_pause_threshold: float = field(default_factory=lambda: _float("BARGE_PAUSE_THRESHOLD", 0.25))
    barge_confirm_frames: int = field(default_factory=lambda: _int("BARGE_CONFIRM_FRAMES", 2))
    barge_pause_max_ms: int = field(default_factory=lambda: _int("BARGE_PAUSE_MAX_MS", 300))
    energy_vad_db: float = field(default_factory=lambda: _float("ENERGY_VAD_DB", -38.0))

    # ---- Vision ------------------------------------------------------------
    vision_enabled: bool = field(default_factory=lambda: _bool("VISION_ENABLED", True))
    vision_strategy: str = field(default_factory=lambda: _env("VISION_STRATEGY", "adaptive"))  # adaptive|latest|uniform
    vision_max_images: int = field(default_factory=lambda: _int("VISION_MAX_IMAGES", 2))
    vision_debug_dir: str = field(default_factory=lambda: _env("VISION_DEBUG_DIR", ""))
    vision_tile: bool = field(default_factory=lambda: _bool("VISION_TILE", True))
    vision_max_side: int = field(default_factory=lambda: _int("VISION_MAX_SIDE", 320))
    vision_jpeg_quality: int = field(default_factory=lambda: _int("VISION_JPEG_QUALITY", 70))
    vision_change_threshold: float = field(default_factory=lambda: _float("VISION_CHANGE_THRESHOLD", 0.015))
    vision_keyframe_refresh_s: float = field(default_factory=lambda: _float("VISION_KEYFRAME_REFRESH_S", 4.0))
    vision_window_s: float = field(default_factory=lambda: _float("VISION_WINDOW_S", 8.0))
    # After asking the browser for a fresh frame at the pause, wait up to this long for it before
    # choosing images (0 = don't wait). Long enough for a nearby client, short for a far one.
    vision_fresh_wait_ms: int = field(default_factory=lambda: _int("VISION_FRESH_WAIT_MS", 120))
    # First spoken phrase: cut at a clause boundary after at least MIN words, or after MAX words.
    chunk_first_min_words: int = field(default_factory=lambda: _int("CHUNK_FIRST_MIN_WORDS", 3))
    chunk_first_max_words: int = field(default_factory=lambda: _int("CHUNK_FIRST_MAX_WORDS", 7))
    # Speak the first finished words if no phrase boundary arrives this long after the first token.
    # "auto": 60 ms for a self-hosted model (phrase buffering fell from 195 to 126 ms on a Kaggle T4),
    # off for hosted models, which write fast enough that a phrase is ready in about 70 ms.
    chunk_first_flush_mode: str = field(default_factory=lambda: _env("CHUNK_FIRST_FLUSH_MS", "auto").lower())
    chunk_first_flush_ms: int = 0  # resolved in __post_init__
    # Question-aware views: send one view (the current one) unless the question is about a change or
    # several things ("what changed", "which two"), then up to VISION_MAX_IMAGES views.
    vision_views_by_question: bool = field(default_factory=lambda: _bool("VISION_VIEWS_BY_QUESTION", False))
    vision_fps_min: float = field(default_factory=lambda: _float("VISION_FPS_MIN", 1.0))
    vision_fps_max: float = field(default_factory=lambda: _float("VISION_FPS_MAX", 5.0))
    vision_capture_side: int = field(default_factory=lambda: _int("VISION_CAPTURE_SIDE", 640))

    # ---- Misc ----------------------------------------------------------------
    metrics_dir: str = field(default_factory=lambda: _env("METRICS_DIR", str(ROOT / "logs")))
    allow_debug_hints: bool = field(default_factory=lambda: _bool("ALLOW_DEBUG_HINTS", True))
    system_prompt: str = field(
        default_factory=lambda: _env(
            "SYSTEM_PROMPT",
            "You are a real-time voice assistant that can see the user through their webcam. "
            "The attached image(s) are frames from the live camera, oldest first. When several views are "
            "tiled side by side they are numbered 1, 2, ...; the highest number (right-most, or the last "
            "image) is what the camera shows right now, earlier ones show what happened while the user "
            "was talking. Never mention the numbering or tiling. "
            "The person in front of the camera is the user: speak to them as \"you\" "
            "(\"You are holding a pen\", never \"I am holding\"). "
            "A question about something the user showed earlier (a moment ago, before, first) is "
            "about the conversation so far: answer it from the earlier turns even if the current "
            "view no longer shows it. "
            "Your reply is spoken aloud: answer in one or two short sentences, put the direct answer "
            "first, and never use markdown, lists, emojis or stage directions. If you cannot see "
            "something clearly, say so briefly.",
        )
    )

    # Resolved providers ------------------------------------------------------
    def resolved_asr(self) -> str:
        if self.asr_provider != "auto":
            return self.asr_provider
        if self.deepgram_api_key:
            return "deepgram"
        if self.groq_api_key:
            return "groq"
        return "mock"

    def resolved_llm(self) -> str:
        """auto: a self-hosted model if LOCAL_LLM_URL is set; else race Groq and Gemini when both
        keys are set, else whichever is set, else mock."""
        if self.llm_provider != "auto":
            return self.llm_provider
        if self.local_llm_url:
            return "local"
        if self.llm_api_key and self.gemini_api_key:
            return "race"
        if self.llm_api_key:
            return "groq"
        if self.gemini_api_key:
            return "gemini"
        return "mock"

    def resolved_turn_detection(self) -> str:
        if self.turn_detection == "flux" and (self.deepgram_api_key or self.resolved_asr() == "mock"):
            return "flux"
        return "vad"

    def llm_label(self) -> str:
        kind = self.resolved_llm()
        if kind == "race":
            return f"race:{self.llm_model}|{self.gemini_model}"
        if kind in ("groq", "openai"):
            return f"{kind}:{self.llm_model}"
        if kind == "gemini":
            return f"gemini:{self.gemini_model}"
        if kind == "local":
            return f"local:{self.local_llm_model}"
        return kind

    def __post_init__(self) -> None:
        flush = self.chunk_first_flush_mode
        self.chunk_first_flush_ms = (60 if self.resolved_llm() == "local" else 0) if flush == "auto" else int(flush or 0)
        mode = self.speculate_on_interim_mode
        if mode == "auto":
            self.speculate_on_interim = self.resolved_llm() == "local"
        else:
            self.speculate_on_interim = mode in {"1", "true", "yes", "on"}

    def resolved_tts(self) -> str:
        if self.tts_provider != "auto":
            return self.tts_provider
        # Deepgram Aura first: same median as Cartesia in the 13 December runs, a tighter tail, and the
        # same key as speech-to-text (Cartesia's free credits ran out during benchmarking).
        if self.deepgram_api_key:
            return "deepgram"
        if self.cartesia_api_key:
            return "cartesia"
        return "mock"

    def summary(self) -> dict:
        return {
            "asr": self.resolved_asr(),
            "llm": self.llm_label(),
            "tts": self.resolved_tts(),
            "vad": self.vad_provider,
            "turn_detection": self.resolved_turn_detection(),
            "vision_strategy": self.vision_strategy,
            "pipeline": self.pipeline,
            "speculative": self.speculative,
            "speculate_on_interim": self.speculate_on_interim,
            "eou_silence_ms": self.eou_silence_ms,
        }


settings = Settings()
