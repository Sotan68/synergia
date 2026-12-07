"""Engine E in the editorial look (the Synergia theme): a magazine personality quiz.

Same fonts as Engines A / B (serif headlines with italic accent words, Inter Display text), the full
safe-zone width, and things a person would draw on a printed quiz: pen boxes that get ticked with a
quick blue stroke, a circled countdown, option cards that look like slips of paper, and a score key
instead of a fill-in score bar.

Used by synergia/engines/identity.py when the theme's [quiz] style is "editorial".
"""
from __future__ import annotations

import math
import random
import re

from PIL import Image, ImageDraw, ImageFilter

from synergia.brand import paper, quiz
from synergia.brand.animate import Step
from synergia.brand.canvas import SAFE, Box
from synergia.brand.elements import _patch
from synergia.brand.typography import TextLayout, font, layout_text
from synergia.config import CFG

W, H = CFG.brand.width, CFG.brand.height
INK, SOFT, ACCENT, ACCENT2 = paper.INK, paper.SOFT, paper.ACCENT, paper.ACCENT2
SERIF, SERIF_I = paper.SERIF, paper.SERIF_I
SANS, SANS_B = paper.TEXT_W, paper.STRONG_W
CARD_FILL = (253, 252, 255)

COL = Box(SAFE.x, SAFE.y, SAFE.w, SAFE.h - 110)          # everything above the footer row
X0 = COL.x


# ---------------------------------------------------------------- text
def headline(text: str, box: Box, max_size: int, min_size: int, align: str = "left",
             valign: str = "top", all_accent: bool = False) -> TextLayout:
    return layout_text(text, box, weight=SERIF, max_size=max_size, min_size=min_size, align=align,
                       valign=valign, line_spacing=1.0, color=INK, accent_color=ACCENT,
                       accent_weight=SERIF_I, all_accent=all_accent)


def body(text: str, box: Box, max_size: int, min_size: int, color=INK, weight: str = SANS,
         align: str = "left", valign: str = "top") -> TextLayout:
    return layout_text(text, box, weight=weight, max_size=max_size, min_size=min_size, align=align,
                       valign=valign, line_spacing=1.22, color=color, accent_color=ACCENT,
                       accent_weight=SERIF_I, accent_scale=paper.SERIF_IN_SANS)


def _v_centre(h: int, box: Box = COL, bias: float = 0.42) -> int:
    """Top y for a block of height h: a little above the middle, like a printed page."""
    return box.y + max(0, int((box.h - h) * bias))


# ---------------------------------------------------------------- pen marks
def _jitter(rng: random.Random, amount: float) -> float:
    return rng.uniform(-amount, amount)


def _stroke(d: ImageDraw.ImageDraw, pts: list[tuple[float, float]], width: float, fill) -> None:
    """A pen line through pts with round ends and joins."""
    if len(pts) < 2:
        return
    d.line(pts, fill=fill, width=int(width), joint="curve")
    r = width / 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def _partial(pts: list[tuple[float, float]], p: float) -> list[tuple[float, float]]:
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


def _curve(ctrl: list[tuple[float, float]], n: int = 40) -> list[tuple[float, float]]:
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


def pen_box(img: Image.Image, x: int, y: int, size: int, seed: int) -> Image.Image:
    """An empty tick box drawn by hand: four slightly crooked strokes that overlap at the corners."""
    rng = random.Random(seed)
    pad = 10

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        c = [(pad + _jitter(rng, 2), pad + _jitter(rng, 2)),
             (pad + size + _jitter(rng, 2), pad + _jitter(rng, 2)),
             (pad + size + _jitter(rng, 2), pad + size + _jitter(rng, 2)),
             (pad + _jitter(rng, 2), pad + size + _jitter(rng, 2))]
        for a, b in zip(c, c[1:] + c[:1]):
            over = 3 + rng.uniform(0, 3)
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy)
            ux, uy = dx / L, dy / L
            _stroke(d, [((a[0] - ux * over) * s, (a[1] - uy * over) * s),
                        ((b[0] + ux * over) * s, (b[1] + uy * over) * s)], 3.2 * s, INK + (190,))

    return _patch(img, x - pad, y - pad, size + 2 * pad, size + 2 * pad, draw)


def pen_tick(img: Image.Image, x: int, y: int, size: int, progress: float, seed: int) -> Image.Image:
    """A quick blue tick through the box at (x, y), overshooting it like a real pen."""
    if progress <= 0:
        return img
    rng = random.Random(seed * 31 + 7)
    pad = int(size * 0.5)
    ctrl = [(0.12, 0.52), (0.42, 0.86), (0.78, 0.25), (1.28, -0.38)]
    ctrl = [((u + _jitter(rng, 0.03)) * size + pad, (v + _jitter(rng, 0.03)) * size + pad) for u, v in ctrl]
    pts = _curve(ctrl[:2], 10) + _curve(ctrl[1:], 24)[1:]

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        _stroke(d, [(px * s, py * s) for px, py in _partial(pts, progress)], size * 0.17 * s, ACCENT + (255,))

    return _patch(img, x - pad, y - pad, size + 2 * pad, size + 2 * pad, draw)


def pen_circle(img: Image.Image, cx: int, cy: int, rx: int, ry: int, progress: float, seed: int,
               width: float = 5, color=ACCENT) -> Image.Image:
    """A loose hand-drawn loop around (cx, cy): a bit more than one turn, never quite round."""
    if progress <= 0:
        return img
    rng = random.Random(seed)
    start = math.radians(-120 + _jitter(rng, 20))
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
        pp = [((px + bw / 2) * s, (py + bh / 2) * s) for px, py in _partial(pts, progress)]
        _stroke(d, pp, width * s, color + (255,))

    return _patch(img, cx - bw // 2, cy - bh // 2, bw, bh, draw)


def pen_arrow(img: Image.Image, x: int, y: int, size: int, progress: float, seed: int) -> Image.Image:
    """A curly arrow pointing down (towards the comments), starting at (x, y)."""
    if progress <= 0:
        return img
    rng = random.Random(seed)
    pad = 20
    ctrl = [(0.0, 0.0), (0.45, 0.12), (0.62, 0.45), (0.5, 0.95)]
    ctrl = [((u + _jitter(rng, 0.02)) * size + pad, (v + _jitter(rng, 0.02)) * size + pad) for u, v in ctrl]
    shaft = _curve(ctrl, 20)
    tip = shaft[-1]
    head = [(tip[0] - size * 0.2, tip[1] - size * 0.2), tip, (tip[0] + size * 0.18, tip[1] - size * 0.24)]

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        p1 = min(1.0, progress / 0.75)
        _stroke(d, [(a * s, b * s) for a, b in _partial(shaft, p1)], 5 * s, ACCENT + (255,))
        if progress > 0.75:
            _stroke(d, [(a * s, b * s) for a, b in _partial(head, (progress - 0.75) / 0.25)], 5 * s,
                    ACCENT + (255,))

    return _patch(img, x - pad, y - pad, int(size * 1.2) + 2 * pad, int(size * 1.2) + 2 * pad, draw)


# ---------------------------------------------------------------- paper cards (pick one)
def card_tile(w: int, h: int, inside) -> Image.Image:
    """A slip of paper (RGBA, with its soft shadow): inside(img, x, y, w, h) draws its content and
    returns the image."""
    m = 40
    tile = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0))
    sh = Image.new("L", tile.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([m + 4, m + 14, m + w + 4, m + h + 14], 14, fill=70)
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    tile.paste(Image.new("RGBA", tile.size, (40, 30, 90, 255)), (0, 0), sh)
    ImageDraw.Draw(tile).rounded_rectangle([m, m, m + w, m + h], 14, fill=CARD_FILL + (255,),
                                           outline=INK + (26,), width=2)
    return inside(tile, m, m, w, h)


def paste_card(img: Image.Image, tile: Image.Image, cx: int, cy: int, angle: float,
               alpha: float = 1.0) -> None:
    t = tile.rotate(angle, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        t.putalpha(t.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(t, (cx - t.width // 2, cy - t.height // 2))


def option_symbol(img: Image.Image, style: str, i: int, opt: dict, cx: int, cy: int, size: int) -> Image.Image:
    """The option's mark: a serif italic numeral for "numbers", the usual symbols otherwise."""
    if style == "numbers":
        d = ImageDraw.Draw(img)
        d.text((cx, cy + size * 0.08), str(i + 1), font=font(SERIF_I, int(size * 1.05)),
               fill=(ACCENT, ACCENT2)[i % 2], anchor="mm")
        return img
    from synergia.engines.identity import draw_symbol
    return draw_symbol(img, style, i, opt, cx, cy, size)


def option_card(style: str, i: int, opt: dict, w: int, h: int, label_size: int = 46) -> Image.Image:
    def inside(tile: Image.Image, x: int, y: int, cw: int, ch: int) -> Image.Image:
        d = ImageDraw.Draw(tile)
        d.text((x + 22, y + 44), f"No. {i + 1}", font=font(SERIF_I, 30), fill=SOFT, anchor="ls")
        lab_h = int(ch * 0.27)
        sym = int(min(cw * 0.6, (ch - lab_h - 60) * 0.8))
        tile = option_symbol(tile, style, i, opt, x + cw // 2, y + 50 + (ch - lab_h - 50) // 2, sym)
        lab = headline(opt["label"], Box(x + 16, y + ch - lab_h - 14, cw - 32, lab_h), label_size, 22,
                       align="center", valign="center")
        for k in range(len(lab.words)):                 # draw() would flatten the card's alpha
            spr, wx, wy = lab.sprite(k)
            tile.alpha_composite(spr, (wx, wy))
        return tile
    return card_tile(w, h, inside)


# ================================================================ checklist
def _cover_parts(cover: str) -> tuple[str | None, str]:
    """'7 signs you're ...' -> ('7', "signs you're ..."), so the number can be set big."""
    m = re.match(r"\s*(\d{1,2})\s+(.+)", cover)
    return (m.group(1), m.group(2)) if m else (None, cover)


def checklist_steps(data: dict, seed: int, window, chars) -> tuple[list[Step], list[float]]:
    signs = data["signs"]
    n = len(signs)
    pages = n + 2
    steps, durs = [], []

    # ---- cover: a big italic number, the headline, and the empty boxes waiting for ticks
    base = quiz.background(seed, variant=0)
    paper.footer(base, 1, pages)
    num, rest = _cover_parts(data["cover_title"])
    big_num = num is not None
    head = headline(rest if big_num else data["cover_title"], Box(X0, 0, COL.w, 520), 132, 84)
    sub = body("Grab a pen. Tick every one that sounds like **you**.", Box(X0, 0, COL.w - 40, 160), 44, 36,
               color=SOFT)
    num_h = 330 if big_num else 0
    box_size, box_gap = 62, 34
    rows_h = box_size + 60
    block = num_h + head.height + 50 + sub.height + 90 + rows_h
    y = _v_centre(block)
    if big_num:
        ImageDraw.Draw(base).text((X0 - 12, y + 300), num, font=font(SERIF_I, 380), fill=ACCENT2, anchor="ls")
    head = head.moved(dy=y + num_h)
    sub = sub.moved(dy=head.top + head.height + 50)
    by = sub.top + sub.height + 90
    for k in range(n):
        base = pen_box(base, X0 + k * (box_size + box_gap), by, box_size, seed + k)
    w = window(chars(head, sub), 1.0, 2.4)
    steps.append(Step(base, [head, sub], type_start=0.2, type_window=w))
    durs.append(0.2 + w + 1.6)

    # ---- the list: one sign per step, each ticked with a pen stroke
    bg = quiz.background(seed, variant=1)
    top_head = headline(data["cover_title"], Box(X0, COL.y + 10, COL.w, 150), 64, 48)
    rule_y = top_head.top + top_head.height + 30
    area = Box(X0, rule_y + 36, COL.w, COL.bottom - rule_y - 36)
    box = 48
    text_x = X0 + box + 40
    text_w = COL.right - text_x
    gap = 20 if n >= 7 else 30
    slot = (area.h - gap * (n - 1)) // n
    size = min(body(s, Box(0, 0, text_w, slot), 54, 34, weight=SANS_B).size for s in signs)
    rows = [body(s, Box(0, 0, text_w, slot), size, size, weight=SANS_B) for s in signs]
    row_hs = [max(r.height, box) for r in rows]
    total = sum(row_hs) + gap * (n - 1)
    y = area.y + max(0, (area.h - total) // 3)
    box_y, rules = [], []
    for i, r in enumerate(rows):
        first_line = int(r.size * 0.62)                     # box beside the first line of text
        rows[i] = r.moved(dx=text_x, dy=y)
        box_y.append(y + first_line - box // 2 + 4)
        y += row_hs[i] + gap
        rules.append(y - gap // 2)

    sheet = bg.copy()
    paper.footer(sheet, None, None)
    sheet = top_head.draw(sheet)
    d = ImageDraw.Draw(sheet, "RGBA")
    d.line([(X0, rule_y), (COL.right, rule_y)], fill=INK + (60,), width=2)
    for k in range(n):
        sheet = pen_box(sheet, X0, box_y[k], box, seed + 100 + k)

    for i in range(n):
        base = sheet.copy()
        paper.footer(base, i + 2, pages)
        for j in range(i):
            base = rows[j].draw(base)
            base = pen_tick(base, X0, box_y[j], box, 1.0, seed + j)
        w = window(chars(rows[i]), 0.8, 1.7)
        start = 0.15
        tick = start + w + 0.2

        def overlay(img, t, i=i, tick=tick):
            if t < tick:
                return img
            return pen_tick(img, X0, box_y[i], box, min(1.0, (t - tick) / 0.22), seed + i)

        steps.append(Step(base, [rows[i]], overlay=overlay, sfx=[(tick, "pop")],
                          type_start=start, type_window=w))
        durs.append(tick + 0.3 + (1.6 if i == n - 1 else 0.55))

    # ---- the score key
    base = quiz.background(seed, variant=2)
    paper.footer(base, pages, pages)
    q = headline("How many did you **tick**?", Box(X0, 0, COL.w, 300), 132, 90)
    a, b = max(1, round(n * 0.3)), max(2, round(n * 0.7))
    bands = [(0, a, "Not really you. Yet."), (a + 1, b, "Okay, you see **yourself** in this"),
             (b + 1, n, "This is literally **you**")]
    key_rows = []
    for lo, hi, text in bands:
        rng_txt = f"{lo}" if lo == hi else f"{lo}–{hi}"
        key_rows.append((rng_txt, body(text, Box(0, 0, COL.w - 190, 120), 46, 36)))
    cta = body("Comment your **number**", Box(0, 0, COL.w - 160, 80), 44, 36, color=SOFT)
    row_h = [max(110, r.height + 34) for _, r in key_rows]
    block = q.height + 80 + sum(row_h) + 70 + cta.height
    y = _v_centre(block)
    q = q.moved(dy=y)
    y = q.top + q.height + 80
    d = ImageDraw.Draw(base, "RGBA")
    layouts = [q]
    for (rng_txt, r), h in zip(key_rows, row_h):
        d.line([(X0, y), (COL.right, y)], fill=INK + (45,), width=2)
        d.text((X0, y + h // 2 + 26), rng_txt, font=font(SERIF_I, 76), fill=ACCENT2, anchor="ls")
        layouts.append(r.moved(dx=X0 + 190, dy=y + (h - r.height) // 2 + 4))
        y += h
    d.line([(X0, y), (COL.right, y)], fill=INK + (45,), width=2)
    cta = cta.moved(dx=X0, dy=y + 70)
    layouts.append(cta)
    w = window(chars(*layouts), 1.6, 3.0)
    arrow_t = 0.2 + w + 0.2
    cta_right = X0 + cta.width + 24

    def outro_overlay(img, t):
        if t < arrow_t:
            return img
        return pen_arrow(img, cta_right, cta.top + 6, 70, min(1.0, (t - arrow_t) / 0.4), seed)

    steps.append(Step(base, layouts, overlay=outro_overlay, type_start=0.2, type_window=w))
    durs.append(arrow_t + 0.4 + 1.6)
    return steps, durs


# ================================================================ pick one
ANGLES4 = (-3.0, 2.4, 1.8, -2.6)
ANGLES3 = (-3.2, 1.6, -1.4)


def _grid(n: int, top: int, room: int = 10_000) -> tuple[list[tuple[int, int]], int, int, int]:
    """Card centres for n cards below y=top, plus card width, height and the grid height (at most
    `room` px tall)."""
    if n == 4:
        gap = 40
        cw = (COL.w - gap) // 2
        ch = min(330, (room - gap) // 2)
        xs = [X0 + cw // 2, X0 + cw + gap + cw // 2]
        cells = [(xs[k % 2], top + ch // 2 + (k // 2) * (ch + gap)) for k in range(4)]
        return cells, cw, ch, 2 * ch + gap
    gap = 30
    cw = (COL.w - 2 * gap) // 3
    ch = min(420, room - 24)
    cells = [(X0 + cw // 2 + k * (cw + gap), top + ch // 2 + (24 if k == 1 else 0)) for k in range(3)]
    return cells, cw, ch, ch + 24


def pick_steps(data: dict, seed: int, window, chars, timer_secs: int,
               reveal_secs: float) -> tuple[list[Step], list[float]]:
    opts, style = data["options"], data["style"]
    n = len(opts)
    pages = n + 2
    steps, durs = [], []

    # ---- cover: headline, cards dealt one by one, a circled countdown
    base = quiz.background(seed, variant=0)
    paper.footer(base, 1, pages)
    title = headline(data["cover_title"], Box(X0, 0, COL.w, 300), 96, 66)
    prompt = body("Pick one and **remember it**", Box(0, 0, COL.w - 200, 80), 46, 36,
                  color=SOFT)
    room = COL.h - title.height - 60 - 70 - prompt.height
    cells, cw, ch, grid_h = _grid(n, 0, room)
    block = title.height + 60 + grid_h + 70 + prompt.height
    y = _v_centre(block, bias=0.35)
    title = title.moved(dy=y)
    gtop = title.top + title.height + 60
    cells = [(cx, cy + gtop) for cx, cy in cells]
    prompt = prompt.moved(dx=X0, dy=gtop + grid_h + 70)
    angles = ANGLES4 if n == 4 else ANGLES3
    tiles = [option_card(style, k, o, cw, ch, 46 if n == 4 else 40) for k, o in enumerate(opts)]
    w = window(chars(title), 1.0, 2.0)
    t_cards = 0.15 + w + 0.3
    stagger = 0.22
    t_prompt = t_cards + n * stagger + 0.2
    t_timer = t_prompt + 0.45
    timer_c = (COL.right - 70, prompt.top + prompt.height // 2 - 6)

    def cover_overlay(img, t):
        im = img.convert("RGBA")
        for k, ((cx, cy), tile) in enumerate(zip(cells, tiles)):
            a = max(0.0, min(1.0, (t - t_cards - k * stagger) / 0.18))
            if a > 0:
                drop = int((1 - a) * 30)
                paste_card(im, tile, cx, cy - drop, angles[k], a)
        if t >= t_prompt:
            a = min(1.0, (t - t_prompt) / 0.25)
            for i in range(len(prompt.words)):
                spr, x, yy = prompt.sprite(i)
                if a < 1:
                    spr = spr.copy()
                    spr.putalpha(spr.getchannel("A").point(lambda v: int(v * a)))
                im.alpha_composite(spr, (x, yy))
        if t_timer <= t < t_timer + timer_secs:
            left = t_timer + timer_secs - t
            sec = math.ceil(left - 1e-6)
            frac = 1 - (left - (sec - 1))                    # how far this second's loop is drawn
            im = pen_circle(im, *timer_c, 52, 48, min(1.0, frac * 1.6), seed + sec, 5)
            ImageDraw.Draw(im).text((timer_c[0], timer_c[1] + 6), str(sec), font=font(SERIF_I, 78),
                                    fill=ACCENT, anchor="mm")
        return im.convert("RGB")

    steps.append(Step(base, [title], overlay=cover_overlay,
                      sfx=[(t_cards + k * stagger, "pop") for k in range(n)] +
                          [(t_timer + i, "tick") for i in range(timer_secs)],
                      type_start=0.15, type_window=w))
    durs.append(t_timer + timer_secs + 0.15)

    # ---- one reveal per option: its card, its name in italic, what it says about you
    for k, o in enumerate(opts):
        base = quiz.background(seed, variant=k + 1)
        paper.footer(base, k + 2, pages)
        tile = option_card(style, k, o, 300, 360, 44)
        lab = headline(o["label"], Box(X0, 0, COL.w, 240), 120, 76, all_accent=True)
        trait = body(o["trait"], Box(X0, 0, COL.w - 20, 560), 56, 40)
        card_h = 360 + 40
        block = card_h + 50 + lab.height + 40 + trait.height
        y = _v_centre(block, bias=0.38)
        hy = paper.section_header(base, k + 1, "If you picked", y=max(COL.y + 40, y - 40))
        y = max(y, hy + 50)
        rgba = base.convert("RGBA")
        paste_card(rgba, tile, X0 + 150 + 10, y + card_h // 2, angles[k % len(angles)] * 1.3)
        base = rgba.convert("RGB")
        lab = lab.moved(dy=y + card_h + 50)
        trait = trait.moved(dy=lab.top + lab.height + 40)
        base = lab.draw(base)
        w = window(chars(trait), 1.2, 2.8)
        steps.append(Step(base, [trait], sfx=[(0.0, "whoosh")], type_start=0.3, type_window=w))
        durs.append(0.3 + w + reveal_secs)

    # ---- the ending: all the cards small, and the question
    base = quiz.background(seed, variant=n + 1)
    paper.footer(base, pages, pages)
    q = headline("Which one did you **pick**?", Box(X0, 0, COL.w, 300), 132, 90)
    cta = body("Tell me in the **comments**", Box(0, 0, COL.w - 160, 80), 46, 36, color=SOFT)
    mini_w, mini_h = (COL.w - (n - 1) * 24) // n, 250
    block = q.height + 70 + mini_h + 80 + cta.height
    y = _v_centre(block)
    q = q.moved(dy=y)
    my = q.top + q.height + 70 + mini_h // 2
    rgba = base.convert("RGBA")
    for k, o in enumerate(opts):
        mini = option_card(style, k, o, mini_w, mini_h, 30)
        paste_card(rgba, mini, X0 + mini_w // 2 + k * (mini_w + 24), my, angles[k % len(angles)])
    base = rgba.convert("RGB")
    cta = cta.moved(dx=X0, dy=my + mini_h // 2 + 80)
    w = window(chars(q, cta), 1.0, 2.2)
    arrow_t = 0.2 + w + 0.2
    cta_right = X0 + cta.width + 24

    def end_overlay(img, t):
        if t < arrow_t:
            return img
        return pen_arrow(img, cta_right, cta.top + 6, 70, min(1.0, (t - arrow_t) / 0.4), seed)

    steps.append(Step(base, [q, cta], overlay=end_overlay, type_start=0.2, type_window=w))
    durs.append(arrow_t + 0.4 + 1.6)
    return steps, durs
