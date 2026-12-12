"""Synthetic camera scenes with known ground truth, for repeatable visual-verbal accuracy tests."""
from __future__ import annotations

import io
import random
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 640, 480
COLORS = {
    "red": (220, 40, 40), "blue": (40, 80, 220), "green": (40, 170, 70), "yellow": (240, 210, 30),
    "white": (245, 245, 245), "gray": (200, 200, 205), "black": (20, 20, 20), "orange": (245, 140, 30),
    "purple": (140, 60, 190),
}


def _font(size: int):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


@dataclass(frozen=True)
class Scene:
    bg: str = "gray"
    shape: str | None = None  # circle | square | triangle | card
    color: str = "red"
    text: str | None = None
    text_color: str = "black"

    def render(self, jitter: int = 4, noise: float = 3.0) -> Image.Image:
        im = Image.new("RGB", (W, H), COLORS[self.bg])
        d = ImageDraw.Draw(im)
        dx, dy = random.randint(-jitter, jitter), random.randint(-jitter, jitter)
        cx, cy = W // 2 + dx, H // 2 + dy
        c = COLORS[self.color]
        if self.shape == "circle":
            d.ellipse([cx - 130, cy - 130, cx + 130, cy + 130], fill=c)
        elif self.shape == "square":
            d.rectangle([cx - 125, cy - 125, cx + 125, cy + 125], fill=c)
        elif self.shape == "triangle":
            d.polygon([(cx, cy - 150), (cx - 150, cy + 120), (cx + 150, cy + 120)], fill=c)
        elif self.shape == "card":
            d.rounded_rectangle([cx - 140, cy - 180, cx + 140, cy + 180], radius=18, fill=c,
                                outline=(30, 30, 30), width=4)
        if self.text:
            f = _font(150 if len(self.text) <= 3 else 90)
            box = d.textbbox((0, 0), self.text, font=f)
            tw, th = box[2] - box[0], box[3] - box[1]
            d.text((cx - tw / 2 - box[0], cy - th / 2 - box[1]), self.text, font=f, fill=COLORS[self.text_color])
        if noise:
            a = np.asarray(im, dtype=np.int16)
            a = a + np.random.normal(0, noise, a.shape).astype(np.int16)
            im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        return im

    def jpeg(self, max_side: int = 640, quality: int = 75) -> bytes:
        im = self.render()
        if max(im.size) > max_side:
            im.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=quality)
        return buf.getvalue()


BLANK = Scene(bg="gray")
