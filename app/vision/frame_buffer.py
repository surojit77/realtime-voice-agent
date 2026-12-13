"""Dynamic visual buffering and token optimisation (Phase 2).

The camera produces far more frames than a VLM can use. This module keeps the
model's context small without losing what the user showed:

1. **Source-side downsampling.** A rate controller tells the browser how many
   frames per second to send (1-5 fps): low when the scene is static, high when
   it moves or while the user is talking.
2. **Cheap change detection.** Each frame is decoded at 1/8 scale (JPEG draft
   mode) into a 64x48 grey thumbnail. Mean-normalised absolute difference against
   the last keyframe (robust to auto-exposure drift) decides whether the frame
   carries new information. A Laplacian-variance sharpness score avoids keeping
   motion-blurred frames as keyframes.
3. **Keyframes are pre-encoded** (resized to ``VISION_MAX_SIDE``, JPEG q70,
   base64) off the event loop as soon as they're accepted, so nothing has to be
   encoded on the critical path when the user stops talking.
4. **Turn-time selection.** For each turn we pick at most ``VISION_MAX_IMAGES``
   keyframes from the utterance window, always including the newest view, using
   farthest-point selection on the thumbnails so the chosen images are maximally
   different from each other.
"""
from __future__ import annotations

import asyncio
import base64
import io
import time
from collections import deque
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

THUMB_W, THUMB_H = 64, 48


def analyze_jpeg(jpeg: bytes) -> tuple[np.ndarray, float]:
    """Return (thumbnail features, sharpness) for a JPEG frame.

    Features are a 64x48 YCbCr thumbnail: luma is mean-normalised (robust to
    auto-exposure drift) and the two chroma planes are kept, so a red card swapped
    for a blue card of the same brightness still registers as a change.
    """
    im = Image.open(io.BytesIO(jpeg))
    im.draft("YCbCr", (THUMB_W * 2, THUMB_H * 2))  # decode at reduced scale: ~10x faster
    im = im.convert("YCbCr").resize((THUMB_W, THUMB_H), Image.BILINEAR)
    a = np.asarray(im, dtype=np.float32) / 255.0
    y = a[..., 0]
    lap = -4 * y[1:-1, 1:-1] + y[:-2, 1:-1] + y[2:, 1:-1] + y[1:-1, :-2] + y[1:-1, 2:]
    sharp = float(lap.var())
    a[..., 0] = y - y.mean()
    return a, sharp


def frame_distance(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.mean(np.abs(a - b)))


def encode_for_llm(jpeg: bytes, max_side: int, quality: int) -> str:
    im = Image.open(io.BytesIO(jpeg)).convert("RGB")
    im.thumbnail((max_side, max_side), Image.BILINEAR)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality, optimize=False)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def tile_for_llm(jpegs: list[bytes], max_side: int, quality: int, max_width: int = 1600) -> str:
    """Place several frames side by side in one image, numbered oldest -> newest.

    Many VLM APIs bill a fixed number of tokens per image, so one tiled image keeps
    the temporal context of several views for the price of one.
    """
    from PIL import ImageDraw, ImageFont

    try:
        font = ImageFont.load_default(size=22)
    except TypeError:  # Pillow < 10.1
        font = ImageFont.load_default()

    side = min(max_side, max_width // max(1, len(jpegs)))
    ims = []
    for j in jpegs:
        im = Image.open(io.BytesIO(j)).convert("RGB")
        im.thumbnail((side, side), Image.BILINEAR)
        ims.append(im)
    h = max(i.height for i in ims)
    gap = 8
    canvas = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) - 1), h), (0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    x = 0
    for n, im in enumerate(ims, 1):
        canvas.paste(im, (x, 0))
        label = f"{n} NOW" if n == len(ims) else f"{n} earlier"
        w = int(draw.textlength(label, font=font)) + 16
        draw.rectangle([x, 0, x + w, 32], fill=(200, 0, 0) if n == len(ims) else (0, 0, 0))
        draw.text((x + 8, 4), label, fill=(255, 255, 255), font=font)
        x += im.width + gap
    buf = io.BytesIO()
    canvas.save(buf, format="JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


@dataclass
class Frame:
    seq: int
    t: float
    jpeg: bytes
    thumb: np.ndarray
    sharp: float
    encoded: str | None = None  # data URL, filled in for keyframes


@dataclass
class VisionStats:
    frames_in: int = 0
    bytes_in: int = 0
    keyframes: int = 0
    represented: int = 0  # frames whose content is within threshold of a kept keyframe
    images_sent: int = 0
    image_bytes_sent: int = 0
    naive_images: int = 0  # what "send every received frame in the window" would have sent
    analyze_ms_total: float = 0.0
    fps_target: float = 0.0
    history: list = field(default_factory=list)

    def as_dict(self) -> dict:
        fi = max(1, self.frames_in)
        return {
            "frames_in": self.frames_in,
            "keyframes": self.keyframes,
            "keyframe_ratio": round(self.keyframes / fi, 3),
            "compute_saving": round(1 - self.keyframes / fi, 3),
            "retention": round(self.represented / fi, 3),
            "images_sent": self.images_sent,
            "naive_images": self.naive_images,
            "image_saving": round(1 - self.images_sent / max(1, self.naive_images), 3),
            "image_kb_sent": round(self.image_bytes_sent / 1024, 1),
            "avg_analyze_ms": round(self.analyze_ms_total / fi, 3),
            "fps_target": round(self.fps_target, 2),
        }


class FrameBuffer:
    def __init__(self, cfg) -> None:
        self.cfg = cfg
        self.threshold = cfg.vision_change_threshold
        self.raw: deque[Frame] = deque()
        self.keyframes: deque[Frame] = deque()
        self.latest: Frame | None = None
        self.stats = VisionStats(fps_target=cfg.vision_fps_min)
        self._motion = 0.0
        self._speaking = False
        self._pending: Frame | None = None  # changed-but-blurry candidate
        self._pending_since = 0.0
        self._encode_tasks: set[asyncio.Task] = set()
        self.last_panels = 0  # >1 when the last selection was tiled into one image
        self._new_frame = asyncio.Event()

    # ------------------------------------------------------------------ ingest
    async def ingest(self, seq: int, t: float, jpeg: bytes) -> bool:
        """Analyse a frame; returns True if it became a keyframe."""
        t0 = time.perf_counter()
        thumb, sharp = await asyncio.to_thread(analyze_jpeg, jpeg)
        self.stats.analyze_ms_total += (time.perf_counter() - t0) * 1000
        f = Frame(seq, t, jpeg, thumb, sharp)
        self.stats.frames_in += 1
        self.stats.bytes_in += len(jpeg)

        if self.latest is not None:
            self._motion = 0.7 * self._motion + 0.3 * frame_distance(thumb, self.latest.thumb)
        self.latest = f
        self._new_frame.set()
        self.raw.append(f)
        self._trim(t)

        is_key = self._decide(f)
        last = self.keyframes[-1] if self.keyframes else None
        if last is not None and frame_distance(f.thumb, last.thumb) <= self.threshold:
            self.stats.represented += 1
        return is_key

    def _decide(self, f: Frame) -> bool:
        last = self.keyframes[-1] if self.keyframes else None
        if last is None:
            self._accept(f)
            return True
        d = frame_distance(f.thumb, last.thumb)
        stale = (f.t - last.t) >= self.cfg.vision_keyframe_refresh_s
        if d > self.threshold:
            # Prefer a sharp frame; hold a blurry one as a candidate for ~300 ms.
            ref_sharp = max(1e-6, float(np.median([k.sharp for k in self.keyframes])))
            if f.sharp >= 0.5 * ref_sharp or (self._pending and f.t - self._pending_since >= 0.3):
                best = f if not self._pending or f.sharp >= self._pending.sharp else self._pending
                self._pending = None
                self._accept(best)
                return best is f
            if not self._pending:
                self._pending_since = f.t
            if not self._pending or f.sharp > self._pending.sharp:
                self._pending = f
            return False
        if self._pending is not None and d <= self.threshold:
            self._pending = None  # scene went back to the keyframe
        if stale:
            self._accept(f)
            return True
        return False

    def _accept(self, f: Frame) -> None:
        self.keyframes.append(f)
        self.stats.keyframes += 1
        task = asyncio.get_running_loop().create_task(self._encode(f))
        self._encode_tasks.add(task)
        task.add_done_callback(self._encode_tasks.discard)

    async def _encode(self, f: Frame) -> None:
        f.encoded = await asyncio.to_thread(
            encode_for_llm, f.jpeg, self.cfg.vision_max_side, self.cfg.vision_jpeg_quality
        )

    def _trim(self, t: float) -> None:
        horizon = t - self.cfg.vision_window_s
        while self.raw and self.raw[0].t < horizon:
            self.raw.popleft()
        # keep the newest keyframe even if it is old (static scene)
        while len(self.keyframes) > 1 and self.keyframes[0].t < horizon:
            self.keyframes.popleft()

    # ----------------------------------------------------------- rate control
    def set_speaking(self, speaking: bool) -> None:
        self._speaking = speaking

    def target_fps(self) -> float:
        lo, hi = self.cfg.vision_fps_min, self.cfg.vision_fps_max
        level = min(1.0, self._motion / (2 * self.threshold))
        if self._speaking:
            level = max(level, 0.6)
        fps = round((lo + (hi - lo) * level) * 2) / 2  # 0.5 fps steps
        self.stats.fps_target = fps
        return fps

    # -------------------------------------------------------------- selection
    async def wait_newer(self, t: float, timeout_s: float) -> bool:
        """Wait (briefly) for a frame received at or after ``t``: the one asked for with
        capture_now when the user paused. Returns False if none arrived in time."""
        loop = asyncio.get_running_loop()
        end = loop.time() + timeout_s
        while self.latest is None or self.latest.t < t:
            remaining = end - loop.time()
            if remaining <= 0:
                return False
            self._new_frame.clear()
            try:
                await asyncio.wait_for(self._new_frame.wait(), remaining)
            except asyncio.TimeoutError:
                return False
        return True

    async def select(self, window_start: float, max_images: int | None = None) -> list[str]:
        """Pick images for a turn whose user speech began at ``window_start`` (at most
        ``max_images`` views, default VISION_MAX_IMAGES)."""
        if not self.cfg.vision_enabled or self.latest is None:
            return []
        strategy = self.cfg.vision_strategy
        start = window_start - 1.0  # include what was visible just before speaking
        in_window = [f for f in self.raw if f.t >= start] or [self.latest]
        self.stats.naive_images += len(in_window)
        n = max(1, self.cfg.vision_max_images if max_images is None else max_images)

        if strategy == "latest":
            chosen = [self.latest]
        elif strategy == "uniform":
            idx = np.linspace(0, len(in_window) - 1, num=min(n, len(in_window))).round().astype(int)
            chosen = [in_window[i] for i in sorted(set(idx.tolist()))]
        else:  # adaptive
            # The view on screen when the user started talking, then every change since.
            # (Older views are left out: they belong to earlier turns.)
            cands = [k for k in self.keyframes if k.t > window_start]
            at_start = [k for k in self.keyframes if k.t <= window_start]
            if at_start:
                cands.insert(0, at_start[-1])
            newest = self.latest
            if cands and frame_distance(newest.thumb, cands[-1].thumb) <= self.threshold:
                newest = cands[-1]  # the last keyframe already shows the current view
            if not cands or cands[-1] is not newest:
                cands.append(newest)
            chosen = self._farthest_point(cands, n)

        if self.cfg.vision_tile and len(chosen) > 1:
            url = await asyncio.to_thread(tile_for_llm, [f.jpeg for f in chosen], self.cfg.vision_max_side,
                                          self.cfg.vision_jpeg_quality)
            self.stats.images_sent += 1
            self.stats.image_bytes_sent += len(url) * 3 // 4
            self.last_panels = len(chosen)
            return [url]
        self.last_panels = 1 if len(chosen) == 1 else 0
        urls = []
        for f in chosen:
            if f.encoded is None:
                f.encoded = await asyncio.to_thread(
                    encode_for_llm, f.jpeg, self.cfg.vision_max_side, self.cfg.vision_jpeg_quality
                )
            urls.append(f.encoded)
        self.stats.images_sent += len(urls)
        self.stats.image_bytes_sent += sum(len(u) * 3 // 4 for u in urls)
        return urls

    @staticmethod
    def _farthest_point(cands: list[Frame], n: int) -> list[Frame]:
        if len(cands) <= n:
            return cands
        chosen = [len(cands) - 1]  # always keep the newest view
        while len(chosen) < n:
            best_i, best_d = -1, -1.0
            for i, c in enumerate(cands):
                if i in chosen:
                    continue
                d = min(frame_distance(c.thumb, cands[j].thumb) for j in chosen)
                if d > best_d:
                    best_i, best_d = i, d
            chosen.append(best_i)
        return [cands[i] for i in sorted(chosen)]


def warmup_images(cfg, seed: int = 0) -> list[str]:
    """Images shaped like the ones a turn sends (one view, and tiles of 2..VISION_MAX_IMAGES views),
    with random content so a model server's image cache can't skip the work."""
    rng = np.random.default_rng(seed)
    views = []
    for _ in range(max(1, cfg.vision_max_images)):
        arr = (rng.random((480, 640, 3)) * 255).astype("uint8")
        buf = io.BytesIO()
        Image.fromarray(arr).save(buf, "JPEG", quality=cfg.vision_jpeg_quality)
        views.append(buf.getvalue())
    urls = [encode_for_llm(views[0], cfg.vision_max_side, cfg.vision_jpeg_quality)]
    for k in range(2, len(views) + 1):
        urls.append(tile_for_llm(views[:k], cfg.vision_max_side, cfg.vision_jpeg_quality))
    return urls
