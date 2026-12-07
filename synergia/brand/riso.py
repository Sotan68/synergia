"""Risograph-style ink for the Cobalt theme: flat shapes printed in a spot colour with a grainy,
slightly uneven coverage, overprinted (multiply) so where two inks overlap they darken like real
ink on paper."""
from __future__ import annotations

from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 2          # shapes are drawn at 2x and scaled down, for smooth edges


def _texture(seed: int, w: int, h: int) -> np.ndarray:
    """Ink coverage in 0..1: mostly solid, a soft mottle, and a sprinkle of tiny unprinted specks."""
    rng = np.random.default_rng(seed)
    small = rng.uniform(0, 1, (max(2, h // 90), max(2, w // 90))).astype(np.float32)
    mottle = np.asarray(Image.fromarray((small * 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC),
                        np.float32) / 255
    speck = rng.uniform(0, 1, (h, w)).astype(np.float32)
    cov = 0.86 + 0.14 * mottle
    cov -= np.where(speck < 0.07, 0.45 * (1 - speck / 0.07), 0)
    return np.clip(cov, 0, 1)


def ink(img: Image.Image, draw: Callable[[ImageDraw.ImageDraw, int], None], color, seed: int = 0,
        offset: tuple[int, int] = (0, 0), strength: float = 1.0) -> Image.Image:
    """Print the shapes `draw(d, s)` makes (white on black, coordinates times s) in `color`.

    offset shifts the print a few px (misregistration). Returns a new RGB image."""
    w, h = img.size
    m = Image.new("L", (w * SS, h * SS), 0)
    draw(ImageDraw.Draw(m), SS)
    m = m.resize((w, h), Image.LANCZOS)
    if offset != (0, 0):
        shifted = Image.new("L", (w, h), 0)
        shifted.paste(m, offset)
        m = shifted
    box = m.getbbox()
    if not box:
        return img.convert("RGB")
    x0, y0, x1, y1 = box
    base = np.asarray(img.convert("RGB"), np.float32).copy()
    cov = np.asarray(m.crop(box), np.float32) / 255 * strength
    cov *= _texture(seed, w, h)[y0:y1, x0:x1]
    tint = np.array(color, np.float32) / 255
    region = base[y0:y1, x0:x1]
    base[y0:y1, x0:x1] = region * (1 - cov[..., None] + cov[..., None] * tint)
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")


def soften(img: Image.Image, radius: float = 0.6) -> Image.Image:
    """A touch of blur, so prints don't look vector-sharp."""
    return img.filter(ImageFilter.GaussianBlur(radius))


# ---------------------------------------------------------------- shapes (call inside ink's draw)
def circle(d: ImageDraw.ImageDraw, s: int, cx: float, cy: float, r: float) -> None:
    d.ellipse([(cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s], fill=255)


def ring(d: ImageDraw.ImageDraw, s: int, cx: float, cy: float, r: float, width: float) -> None:
    d.ellipse([(cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s], outline=255, width=int(width * s))


def half_sun(d: ImageDraw.ImageDraw, s: int, cx: float, base: float, r: float) -> None:
    """A half circle standing on the line y = base."""
    d.pieslice([(cx - r) * s, (base - r) * s, (cx + r) * s, (base + r) * s], 180, 360, fill=255)


def arch(d: ImageDraw.ImageDraw, s: int, x0: float, y0: float, x1: float, y1: float) -> None:
    """A rectangle with a round top (a window / door arch)."""
    r = (x1 - x0) / 2
    d.pieslice([x0 * s, y0 * s, x1 * s, (y0 + 2 * r) * s], 180, 360, fill=255)
    d.rectangle([x0 * s, (y0 + r) * s, x1 * s, y1 * s], fill=255)


def pie(d: ImageDraw.ImageDraw, s: int, cx: float, cy: float, r: float, frac: float) -> None:
    """The part of a circle still left, clockwise from 12 o'clock (frac 1 = whole)."""
    if frac <= 0:
        return
    if frac >= 1:
        circle(d, s, cx, cy, r)
        return
    d.pieslice([(cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s], -90, -90 + 360 * frac, fill=255)


def glyphs(d: ImageDraw.ImageDraw, s: int, xy, txt: str, font_at: Callable[[int], object],
           size: int, anchor: str = "ls") -> None:
    """Text printed as ink (font_at(size) gives the font)."""
    d.text((xy[0] * s, xy[1] * s), txt, font=font_at(size * s), fill=255, anchor=anchor)
