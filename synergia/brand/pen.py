"""Hand-drawn marks: pen strokes, tick boxes, ticks, loose circles, curly arrows, strike-throughs and
highlighter swipes. Each takes its colour, so every theme draws them in its own ink. All of them can
be drawn partially (progress 0..1) to animate the stroke."""
from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw

from synergia.brand.elements import _patch


def jitter(rng: random.Random, amount: float) -> float:
    return rng.uniform(-amount, amount)


def stroke(d: ImageDraw.ImageDraw, pts: list[tuple[float, float]], width: float, fill) -> None:
    """A pen line through pts with round ends and joins."""
    if len(pts) < 2:
        return
    d.line(pts, fill=fill, width=int(width), joint="curve")
    r = width / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def partial(pts: list[tuple[float, float]], p: float) -> list[tuple[float, float]]:
    """The first fraction p of a polyline (by length)."""
    if p >= 1:
        return pts
    segs = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    goal, out = sum(segs) * max(0.0, p), [pts[0]]
    for (a, b), L in zip(zip(pts, pts[1:]), segs):
        if goal <= 0:
            break
        if L <= goal:
            out.append(b)
            goal -= L
        else:
            k = goal / L
            out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
            goal = 0
    return out


def curve(ctrl: list[tuple[float, float]], n: int = 40) -> list[tuple[float, float]]:
    """A smooth Catmull-Rom curve through the control points."""
    pts = [ctrl[0]] + ctrl + [ctrl[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - e) * t * t
                                    + (-a + 3 * b - 3 * c + e) * t ** 3)
                             for a, b, c, e in zip(p0, p1, p2, p3)))
    out.append(ctrl[-1])
    return out


def box(img: Image.Image, x: int, y: int, size: int, seed: int, color, width: float = 3.2) -> Image.Image:
    """An empty tick box drawn by hand: four slightly crooked strokes that overlap at the corners."""
    rng = random.Random(seed)
    pad = 10

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        c = [(pad + jitter(rng, 2), pad + jitter(rng, 2)),
             (pad + size + jitter(rng, 2), pad + jitter(rng, 2)),
             (pad + size + jitter(rng, 2), pad + size + jitter(rng, 2)),
             (pad + jitter(rng, 2), pad + size + jitter(rng, 2))]
        for a, b in zip(c, c[1:] + c[:1]):
            over = 3 + rng.uniform(0, 3)
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy)
            ux, uy = dx / L, dy / L
            stroke(d, [((a[0] - ux * over) * s, (a[1] - uy * over) * s),
                       ((b[0] + ux * over) * s, (b[1] + uy * over) * s)], width * s, tuple(color) + (190,))

    return _patch(img, x - pad, y - pad, size + 2 * pad, size + 2 * pad, draw)


def tick(img: Image.Image, x: int, y: int, size: int, progress: float, seed: int, color) -> Image.Image:
    """A quick tick through the box at (x, y), overshooting it like a real pen."""
    if progress <= 0:
        return img
    rng = random.Random(seed * 31 + 7)
    pad = int(size * 0.5)
    ctrl = [(0.12, 0.52), (0.42, 0.86), (0.78, 0.25), (1.28, -0.38)]
    ctrl = [((u + jitter(rng, 0.03)) * size + pad, (v + jitter(rng, 0.03)) * size + pad) for u, v in ctrl]
    pts = curve(ctrl[:2], 10) + curve(ctrl[1:], 24)[1:]

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        stroke(d, [(px * s, py * s) for px, py in partial(pts, progress)], size * 0.17 * s, tuple(color) + (255,))

    return _patch(img, x - pad, y - pad, size + 2 * pad, size + 2 * pad, draw)


def cross(img: Image.Image, x: int, y: int, size: int, progress: float, seed: int, color,
          width: float = 0.15) -> Image.Image:
    """An X through the box at (x, y): two quick strokes, the second after the first."""
    if progress <= 0:
        return img
    rng = random.Random(seed * 17 + 3)
    pad = int(size * 0.3)
    a = [(0.05 + jitter(rng, .04), 0.08 + jitter(rng, .04)), (0.95 + jitter(rng, .04), 0.92 + jitter(rng, .04))]
    b = [(0.92 + jitter(rng, .04), 0.06 + jitter(rng, .04)), (0.08 + jitter(rng, .04), 0.95 + jitter(rng, .04))]

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        for line, (p0, p1) in ((a, (0.0, 0.5)), (b, (0.5, 1.0))):
            p = (progress - p0) / (p1 - p0)
            if p <= 0:
                continue
            pts = [((u * size + pad) * s, (v * size + pad) * s) for u, v in line]
            stroke(d, partial(pts, p), size * width * s, tuple(color) + (255,))

    return _patch(img, x - pad, y - pad, size + 2 * pad, size + 2 * pad, draw)


def loop(img: Image.Image, cx: int, cy: int, rx: int, ry: int, progress: float, seed: int, color,
         width: float = 5) -> Image.Image:
    """A loose hand-drawn loop around (cx, cy): a bit more than one turn, never quite round."""
    if progress <= 0:
        return img
    rng = random.Random(seed)
    start = math.radians(-120 + jitter(rng, 20))
    turn = 2 * math.pi * 1.12
    wob = [rng.uniform(0.94, 1.06) for _ in range(5)]
    pts = []
    for k in range(90):
        t = k / 89
        a = start + turn * t
        f = wob[int(t * 4)] + (wob[min(4, int(t * 4) + 1)] - wob[int(t * 4)]) * ((t * 4) % 1)
        spiral = 1 + 0.06 * t
        pts.append((rx * f * spiral * math.cos(a), ry * f * spiral * math.sin(a)))
    pad = int(width * 2 + max(rx, ry) * 0.15)
    bw, bh = 2 * (rx + pad), 2 * (ry + pad)

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        pp = [((px + bw / 2) * s, (py + bh / 2) * s) for px, py in partial(pts, progress)]
        stroke(d, pp, width * s, tuple(color) + (255,))

    return _patch(img, cx - bw // 2, cy - bh // 2, bw, bh, draw)


def arrow(img: Image.Image, x: int, y: int, size: int, progress: float, seed: int, color,
          width: float = 5) -> Image.Image:
    """A curly arrow pointing down (towards the comments), starting at (x, y)."""
    if progress <= 0:
        return img
    rng = random.Random(seed)
    pad = 20
    ctrl = [(0.0, 0.0), (0.45, 0.12), (0.62, 0.45), (0.5, 0.95)]
    ctrl = [((u + jitter(rng, 0.02)) * size + pad, (v + jitter(rng, 0.02)) * size + pad) for u, v in ctrl]
    shaft = curve(ctrl, 20)
    tip = shaft[-1]
    head = [(tip[0] - size * 0.2, tip[1] - size * 0.2), tip, (tip[0] + size * 0.18, tip[1] - size * 0.24)]
    col = tuple(color) + (255,)

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        p1 = min(1.0, progress / 0.75)
        stroke(d, [(a * s, b * s) for a, b in partial(shaft, p1)], width * s, col)
        if progress > 0.75:
            stroke(d, [(a * s, b * s) for a, b in partial(head, (progress - 0.75) / 0.25)], width * s, col)

    return _patch(img, x - pad, y - pad, int(size * 1.2) + 2 * pad, int(size * 1.2) + 2 * pad, draw)


def strike(img: Image.Image, x0: int, x1: int, y: int, progress: float, seed: int, color,
           width: float = 6) -> Image.Image:
    """A quick line through text from x0 to x1 at height y, slightly uphill."""
    if progress <= 0:
        return img
    rng = random.Random(seed)
    pad = 20
    w = x1 - x0
    pts = [(pad, pad + 10 + jitter(rng, 3)), (pad + w * 0.5, pad + 6 + jitter(rng, 3)),
           (pad + w, pad + 2 + jitter(rng, 3))]

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        stroke(d, [(a * s, b * s) for a, b in partial(pts, progress)], width * s, tuple(color) + (255,))

    return _patch(img, x0 - pad, y - pad - 8, w + 2 * pad, 2 * pad + 20, draw)


def swipe(img: Image.Image, x0: int, x1: int, y0: int, y1: int, progress: float, seed: int, color,
          alpha: int = 150) -> Image.Image:
    """A highlighter swipe from x0 to x1 covering y0..y1: flat-tipped, a little uneven, drawn left to
    right (multiply-like: translucent, so the text shows through)."""
    if progress <= 0:
        return img
    rng = random.Random(seed)
    pad = 12
    w, h = x1 - x0, y1 - y0
    end = w * min(1.0, progress)
    tilt = jitter(rng, 5)

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        top = [(pad + t * end, pad + jitter(rng, 2) + tilt * t) for t in (0, .25, .5, .75, 1)]
        bot = [(pad + t * end, pad + h + jitter(rng, 2) + tilt * t) for t in (1, .75, .5, .25, 0)]
        d.polygon([(a * s, b * s) for a, b in top + bot], fill=tuple(color) + (alpha,))

    return _patch(img, x0 - pad, y0 - pad, w + 2 * pad, h + 2 * pad + 12, draw)
