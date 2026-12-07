"""Night-sky ornaments for the Midnight theme: the Art Deco gold frame, four-point stars, moon phases,
roman numerals and tarot cards."""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

from synergia.brand.elements import _patch

# The frame around every Midnight slide (outer line); the footer row sits inside it.
FRAME = (56, 186, 1080 - 56, 1494)


def roman(n: int) -> str:
    out = ""
    for v, s in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"),
                 (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            out += s
            n -= v
    return out or "0"


def star_points(cx: float, cy: float, r: float, waist: float = 0.28) -> list[tuple[float, float]]:
    """A four-point star (a sparkle)."""
    pts = []
    for k in range(8):
        a = -math.pi / 2 + k * math.pi / 4
        rr = r if k % 2 == 0 else r * waist
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def frame(img: Image.Image, color, box=FRAME, gap: int = 12) -> Image.Image:
    """A double gold line with stepped Art Deco corners."""
    x0, y0, x1, y1 = box
    col = tuple(color)

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        w, h = (x1 - x0), (y1 - y0)
        c = 34                                   # corner step
        for k, wd in ((0, 2.0), (gap, 1.2)):
            a0, b0, a1, b1 = 10 + k, 10 + k, 10 + w - k, 10 + h - k
            cc = c - k * 0.6
            pts = [(a0 + cc, b0), (a1 - cc, b0), (a1 - cc, b0 + cc * 0.0), (a1, b0 + cc), (a1, b1 - cc),
                   (a1 - cc, b1), (a0 + cc, b1), (a0, b1 - cc), (a0, b0 + cc), (a0 + cc, b0)]
            d.line([(px * s, py * s) for px, py in pts], fill=col + (200 if k == 0 else 120,), width=int(wd * s),
                   joint="curve")

    return _patch(img, x0 - 10, y0 - 10, x1 - x0 + 20, y1 - y0 + 20, draw)


def sunburst(img: Image.Image, cx: float, cy: float, r: float, color) -> Image.Image:
    """An Art Deco medallion: two thin rings, long and short gold rays, a four-point star in the
    middle and small sparkles around it. Fills the empty sky above Midnight's low titles."""
    col = tuple(color)
    pad = int(r * 0.2)
    size = int(2 * r) + 2 * pad

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        c = size / 2 * s
        ring = r * 0.36
        for rr, a, wd in ((ring, 230, 2.2), (ring * 1.14, 140, 1.2)):
            d.ellipse([c - rr * s, c - rr * s, c + rr * s, c + rr * s], outline=col + (a,), width=int(wd * s))
        for k in range(32):
            ang = -math.pi / 2 + k * math.pi / 16
            long = k % 2 == 0
            r0, r1 = ring * 1.3, r * (1.0 if k % 4 == 0 else 0.8 if long else 0.6)
            d.line([(c + r0 * s * math.cos(ang), c + r0 * s * math.sin(ang)),
                    (c + r1 * s * math.cos(ang), c + r1 * s * math.sin(ang))],
                   fill=col + (210 if long else 120,), width=int((2.0 if long else 1.2) * s))
        d.polygon([(c + x * s, c + y * s) for x, y in star_points(0, 0, ring * 0.72)], fill=col + (255,))
        for k, (fx, fy, fr) in enumerate(((-0.92, -0.55, 0.07), (0.88, -0.7, 0.05), (0.95, 0.5, 0.06),
                                          (-0.8, 0.75, 0.045))):
            d.polygon([(c + (fx * r + x) * s, c + (fy * r + y) * s) for x, y in star_points(0, 0, r * fr)],
                      fill=col + (200,))

    return _patch(img, int(cx - size / 2), int(cy - size / 2), size, size, draw)


def moon(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, phase: float, color, bg, width: float = 3) -> None:
    """A moon: phase 0 = new (an outline), 0.5 = half (right side lit), 1 = full."""
    box = [cx - r, cy - r, cx + r, cy + r]
    d.ellipse(box, outline=tuple(color), width=int(width))
    if phase >= 1:
        d.ellipse(box, fill=tuple(color))
    elif phase > 0:
        d.pieslice(box, -90, 90, fill=tuple(color))
        if phase < 0.5:                          # a crescent: cover part of the lit half
            k = (0.5 - phase) * 2
            d.ellipse([cx - r * k, cy - r, cx + r * k, cy + r], fill=tuple(bg))
        elif phase > 0.5:                        # gibbous: light part of the dark half
            k = (phase - 0.5) * 2
            d.ellipse([cx - r * k, cy - r, cx + r * k, cy + r], fill=tuple(color))


def card_back(w: int, h: int, surface, gold) -> Image.Image:
    """The back of a tarot card: night blue, a gold border, a sun-and-star medallion."""
    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        _card_edge(d, s, w, h, surface, gold)
        cx, cy = w / 2 * s, h / 2 * s
        r = min(w, h) * 0.22 * s
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=tuple(gold) + (255,), width=int(2 * s))
        for k in range(16):
            a = k * math.pi / 8
            r0, r1 = r * 1.12, r * (1.5 if k % 2 == 0 else 1.3)
            d.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))],
                   fill=tuple(gold) + (220,), width=int(2 * s))
        d.polygon([(x, y) for x, y in star_points(cx, cy, r * 0.7)], fill=tuple(gold) + (255,))

    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    return _patch(tile, 0, 0, w, h, draw)


def _card_edge(d: ImageDraw.ImageDraw, s: int, w: int, h: int, surface, gold) -> None:
    rad = min(w, h) * 0.06
    d.rounded_rectangle([2 * s, 2 * s, (w - 2) * s, (h - 2) * s], radius=rad * s, fill=tuple(surface) + (255,),
                        outline=tuple(gold) + (255,), width=int(3 * s))
    m = min(w, h) * 0.045
    d.rounded_rectangle([m * s, m * s, (w - m) * s, (h - m) * s], radius=rad * 0.6 * s,
                        outline=tuple(gold) + (150,), width=max(1, int(1.4 * s)))
    for px, py in ((m, m), (w - m, m), (m, h - m), (w - m, h - m)):
        d.polygon([(x * s, y * s) for x, y in star_points(px, py, m * 0.55)], fill=tuple(gold) + (255,))


def card_face(w: int, h: int, surface, gold) -> Image.Image:
    """A blank tarot card face (border and corner stars); draw its contents on top."""
    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    return _patch(tile, 0, 0, w, h, lambda d, s: _card_edge(d, s, w, h, surface, gold))


def flip(face: Image.Image, back: Image.Image, p: float) -> Image.Image:
    """The card turning over from its back (p = 0) to its face (p = 1), squeezed sideways."""
    p = max(0.0, min(1.0, p))
    side = back if p < 0.5 else face
    sx = abs(math.cos(math.pi * p))
    w = max(1, int(face.width * sx))
    out = Image.new("RGBA", face.size, (0, 0, 0, 0))
    out.alpha_composite(side.resize((w, face.height), Image.BICUBIC), ((face.width - w) // 2, 0))
    return out
