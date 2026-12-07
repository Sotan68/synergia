"""Engine E in the Cobalt look: two-colour risograph prints (cobalt and orange ink on cream).

Signs quiz: every sign gets its own print, a giant orange number ("03") overprinted by a cobalt
ring, and a row of dots that fill in as you go. The score key is three printed arches, short to
tall. Pick-one: the options are cream cards with their symbol printed in orange or cobalt, the
countdown is a printed orange disc that runs out like a clock, and each reveal prints that
option's symbol huge.

Used by synergia/engines/identity.py when the theme's [quiz] style is "poster".
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

from synergia.brand import paper as P, riso
from synergia.brand.animate import Step
from synergia.brand.canvas import SAFE, Box
from synergia.brand.typography import TextLayout, font, layout_text
from synergia.config import CFG, hex_to_rgb
from synergia.engines.identity_editorial import paste_card

W, H = CFG.brand.width, CFG.brand.height


def _c(key: str, default: str):
    return hex_to_rgb(getattr(CFG.layout, key, default))


ORANGE, COBALT = _c("orange", "#E8622C"), _c("cobalt", "#1F3A93")
INK, SOFT, SHEET = P.INK, P.SOFT, P.PAPER
CARD = hex_to_rgb(CFG.quiz.surface)
HEAD, STRONG, TEXT, NUM = P.SERIF, P.STRONG_W, P.TEXT_W, P.NUM_W
X, R = SAFE.x, SAFE.right
LOW = SAFE.bottom - 104                   # content stays above this (footer row below)
INKS = [ORANGE, COBALT]


def nf(size: int):
    return font(NUM, size)


# ---------------------------------------------------------------- basics
def sheet(seed: int, variant: int) -> Image.Image:
    return P.background(seed, W, H, variant)


def text(s: str, y: int, weight: str, size: int, min_size: int, maxh: int, x: int = X, w: int = SAFE.w,
         color=None, ls: float = 1.0, align: str = "left") -> TextLayout:
    """Cobalt text whose top is at y; **accent** words in orange."""
    kw = P.highlight("text")
    if color is not None:
        kw["color"] = color
    lay = layout_text(s, Box(x, y, w, maxh), weight=weight, max_size=size, min_size=min_size,
                      align=align, valign="top", line_spacing=ls, **kw)
    return lay.moved(dy=y - lay.top)


def caps(d: ImageDraw.ImageDraw, x: float, y: float, s: str, size: int = 34, fill=None,
         spacing: int = 5) -> float:
    """Letter-spaced caps on the baseline y; returns the end x."""
    f = font(STRONG, size)
    for ch in s.upper():
        d.text((x, y), ch, font=f, fill=tuple(fill or INK), anchor="ls")
        x += f.getlength(ch) + spacing
    return x


def caps_width(s: str, size: int = 34, spacing: int = 5) -> float:
    f = font(STRONG, size)
    return sum(f.getlength(ch) + spacing for ch in s.upper()) - spacing


def down_arrow(d: ImageDraw.ImageDraw, x: float, y: float, color, size: int = 40) -> None:
    d.line([(x, y - size * 0.75), (x, y)], fill=color, width=5)
    d.polygon([(x - size * 0.32, y - size * 0.3), (x + size * 0.32, y - size * 0.3), (x, y + size * 0.12)],
              fill=color)


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


# ---------------------------------------------------------------- symbols as ink
def symbol(style: str, i: int, opt: dict, cx: float, cy: float, size: float):
    """A draw(d, s) for riso.ink printing the option's symbol (one flat shape) at (cx, cy)."""
    from synergia.engines.identity import _shape_points

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        r = size * 0.48
        if style == "numbers":
            riso.glyphs(d, s, (cx, cy), str(i + 1), nf, int(size * 1.15), anchor="mm")
        elif style == "doors":
            riso.arch(d, s, cx - r * 0.62, cy - r, cx + r * 0.62, cy + r)
            kr = r * 0.09
            d.ellipse([(cx + r * 0.3 - kr) * s, (cy + r * 0.15 - kr) * s, (cx + r * 0.3 + kr) * s,
                       (cy + r * 0.15 + kr) * s], fill=0)
        elif style == "colours" or opt.get("shape") == "circle":
            riso.circle(d, s, cx, cy, r)
        else:
            d.polygon([(px * s, py * s) for px, py in _shape_points(opt.get("shape", "square"), cx, cy, r)],
                      fill=255)

    return draw


def ink_of(style: str, i: int, opt: dict):
    if style == "colours" and opt.get("color"):
        return hex_to_rgb(opt["color"])
    return INKS[i % 2]


def option_card(style: str, i: int, opt: dict, w: int, h: int, seed: int) -> Image.Image:
    """A cream card with a thin cobalt edge, the symbol printed in ink, the label in cobalt."""
    img = Image.new("RGB", (w, h), CARD)
    col = ink_of(style, i, opt)
    if w > h * 1.3:                                   # wide card: symbol on the left, label beside it
        sym = min(h * 0.72, w * 0.38)
        img = riso.ink(img, symbol(style, i, opt, h * 0.12 + sym / 2, h / 2, sym), col, seed + i)
        lx = int(h * 0.12 + sym + 26)
        box = Box(lx, 16, w - lx - 24, h - 32)
        size, align = min(int(h * 0.2), 52), "left"
    else:
        lab_h = int(h * 0.22)
        sym = min(w * 0.6, (h - lab_h) * 0.78)
        img = riso.ink(img, symbol(style, i, opt, w / 2, (h - lab_h) / 2 + 8, sym), col, seed + i)
        box = Box(16, h - lab_h - 14, w - 32, lab_h)
        size, align = int(h * 0.15), "center"
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, h - 1], outline=COBALT, width=3)
    lab = layout_text(opt["label"], box, weight=HEAD, max_size=size, min_size=24, align=align,
                      valign="center", color=INK)
    img = lab.draw(img)
    return img.convert("RGBA")


def grid(n: int, top: int, bottom: int):
    """Centres and size of n cards between top and bottom (2 x 2 for four, a row for three)."""
    gap = 26
    if n == 4:
        tw = (SAFE.w - gap) // 2
        th = min(int(tw * 0.86), (bottom - top - gap) // 2)
        return [(X + tw // 2 + (k % 2) * (tw + gap), top + th // 2 + (k // 2) * (th + gap)) for k in range(4)], tw, th
    tw = (SAFE.w - gap * (n - 1)) // n
    th = min(int(tw * 1.45), bottom - top)
    return [(X + tw // 2 + k * (tw + gap), top + th // 2) for k in range(n)], tw, th


def dots(img: Image.Image, n: int, done: int, y: int, pop: float = 1.0) -> Image.Image:
    """n rings in a row; the first `done` filled in cobalt, the last of them popping in."""
    r, gap = 20, 22
    x = X + r
    d = ImageDraw.Draw(img)
    for k in range(n):
        cx = x + k * (2 * r + gap)
        d.ellipse([cx - r, y - r, cx + r, y + r], outline=INK, width=3)
        if k < done:
            rr = r - 7
            if k == done - 1 and pop < 1:
                e = _ease(pop)
                rr = rr * (e + 0.25 * math.sin(math.pi * e))
            if rr > 0:
                d.ellipse([cx - rr, y - rr, cx + rr, y + rr], fill=ORANGE)
    return img


# ================================================================ checklist
def checklist_steps(data: dict, seed: int, window, chars) -> tuple[list[Step], list[float]]:
    signs = data["signs"]
    n = len(signs)
    steps, durs = [], []

    # ---- cover: an orange sun behind the title
    base = sheet(seed, 0)
    title = text(data["cover_title"], SAFE.y + 120, HEAD, 150, 80, 640, ls=0.95)
    y = title.top + title.height + 90
    sub = text("Count every one that's **you**.", y + 70, STRONG, 56, 40, 160)
    free = sub.top + sub.height + 70                      # an orange sun rises below the text
    r = min(380, LOW - 40 - free)
    base = riso.ink(base, lambda d, s: riso.half_sun(d, s, W // 2 + 140, LOW - 40, r), ORANGE, seed)
    base = dots(base, n, 0, y)
    P.footer(base, 1, n + 2)
    w = window(chars(title, sub), 1.0, 2.4)
    steps.append(Step(base, [title, sub], type_start=0.2, type_window=w))
    durs.append(0.2 + w + 1.3)

    # ---- one print per sign
    for i, sg in enumerate(signs):
        base = sheet(seed, i + 1)
        num_base = SAFE.y + 360
        base = riso.ink(base, lambda d, s, i=i: riso.glyphs(d, s, (X - 16, num_base), f"{i + 1:02d}", nf, 400),
                        ORANGE, seed + i)
        nw = nf(400).getlength(f"{i + 1:02d}")
        base = riso.ink(base, lambda d, s, nw=nw: riso.ring(d, s, X + nw - 40, num_base - 250, 120, 10),
                        COBALT, seed + 50 + i, (2, -2))
        ImageDraw.Draw(base).text((X + nw + 6, num_base), f"/{n:02d}", font=nf(100), fill=INK, anchor="ls")
        P.footer(base, i + 2, n + 2)
        dot_y = num_base + 90
        lay = text(sg, dot_y + 90, HEAD, 100, 56, 420, ls=1.0)
        plus = text("+1 if this is **you**", lay.top + lay.height + 56, STRONG, 48, 36, 80, color=SOFT)

        def overlay(img, t, i=i, dot_y=dot_y):
            return dots(img, n, i + 1, dot_y, (t - 0.2) / 0.35)

        w = window(chars(lay, plus), 0.8, 1.8)
        steps.append(Step(base, [lay, plus], overlay=overlay, sfx=[(0.0, "whoosh"), (0.2, "pop")],
                          type_start=0.3, type_window=w))
        durs.append(0.3 + w + (1.6 if i == n - 1 else 0.7))

    # ---- score: three printed arches, short to tall
    plain = sheet(seed, n + 1)
    q = text("How many were **you**?", SAFE.y + 70, HEAD, 130, 76, 420, ls=0.96)
    a, b = max(1, round(n * 0.3)), max(2, round(n * 0.7))
    band = lambda lo, hi: f"{lo}" if lo == hi else f"{lo}–{hi}"    # noqa: E731
    cols = [(band(0, a), "Not you. Yet.", 0.45), (band(a + 1, b), "Kinda you.", 0.72),
            (band(b + 1, n), "Literally you.", 1.0)]
    floor = LOW - 250
    tallest = floor - (q.top + q.height + 80)
    gap = 26
    cw = (SAFE.w - 2 * gap) // 3
    printed = plain
    for k, (rng, _, frac) in enumerate(cols):
        x0 = X + k * (cw + gap)
        top = floor - int(tallest * frac)
        printed = riso.ink(printed, lambda d, s, x0=x0, top=top: riso.arch(d, s, x0, top, x0 + cw, floor),
                           INKS[k % 2], seed + k)
        ImageDraw.Draw(printed).text((x0 + cw // 2, top + cw // 2 + 30), rng, font=nf(84), fill=SHEET,
                                     anchor="ms")
    base = plain.copy()
    P.footer(base, n + 2, n + 2)
    labels = [text(lab, floor + 30, STRONG, 40, 28, 110, x=X + k * (cw + gap), w=cw, align="center")
              for k, (_, lab, _) in enumerate(cols)]
    w = window(chars(q), 0.8, 1.6)
    t_cols = 0.2 + w + 0.1
    t_cta = t_cols + 3 * 0.3 + 0.4
    cta = "Comment your number"
    cta_y = LOW - 10

    def score_overlay(img, t):
        for k in range(3):
            p = _ease((t - t_cols - k * 0.3) / 0.45)
            if p <= 0:
                continue
            x0 = X + k * (cw + gap)
            top = floor - int(tallest * cols[k][2] * p)               # rises from the floor
            img.paste(printed.crop((x0, top, x0 + cw, floor)), (x0, top))
            if p >= 1:
                img = labels[k].draw(img)
        if t >= t_cta:
            d = ImageDraw.Draw(img)
            e = caps(d, X, cta_y, cta, 40, ORANGE)
            down_arrow(d, e + 30, cta_y - 4, ORANGE)
        return img

    steps.append(Step(base, [q], overlay=score_overlay,
                      sfx=[(t_cols + k * 0.3, "pop") for k in range(3)] + [(t_cta, "ding")],
                      type_start=0.2, type_window=w))
    durs.append(t_cta + 2.2)
    return steps, durs


# ================================================================ pick one
def pick_steps(data: dict, seed: int, window, chars, timer_secs: int,
               reveal_secs: float) -> tuple[list[Step], list[float]]:
    opts, style = data["options"], data["style"]
    n = len(opts)
    steps, durs = [], []

    # ---- cover: the question, the cards, a printed disc that runs out like a clock
    plain = sheet(seed, 0)
    title = text(data["cover_title"], SAFE.y + 60, HEAD, 112, 64, 420, ls=0.96)
    disc_r = 64
    row_y = LOW - 30                                   # the "pick one" row
    disc_c = (R - disc_r, row_y - disc_r + 18)
    inked = riso.ink(plain, lambda d, s: riso.circle(d, s, disc_c[0], disc_c[1], disc_r), ORANGE, seed + 9)
    base = plain.copy()
    P.footer(base, 1, n + 2)
    caps(ImageDraw.Draw(base), X, row_y, "Pick one. Remember it.", 38, INK)
    cells, tw, th = grid(n, title.top + title.height + 60, row_y - 2 * disc_r - 10)
    cards = [option_card(style, k, o, tw, th, seed) for k, o in enumerate(opts)]
    w = window(chars(title), 1.0, 2.0)
    t_cards = 0.15 + w + 0.2
    stagger = 0.2
    t_timer = t_cards + n * stagger + 0.3
    box = (disc_c[0] - disc_r - 2, disc_c[1] - disc_r - 2, disc_c[0] + disc_r + 2, disc_c[1] + disc_r + 2)
    disc = inked.crop(box)

    def cover_overlay(img, t, cells=cells, tiles=cards):
        im = img.convert("RGBA")
        for k, ((cx, cy), card) in enumerate(zip(cells, tiles)):
            p = (t - t_cards - k * stagger) / 0.2
            if p > 0:
                paste_card(im, card, cx, cy - int((1 - _ease(p)) * 30), 0, min(1.0, p))
        im = im.convert("RGB")
        if t >= t_cards + n * stagger:
            left = 1.0 if t < t_timer else max(0.0, 1 - (t - t_timer) / timer_secs)
            m = Image.new("L", disc.size, 0)
            riso.pie(ImageDraw.Draw(m), 1, disc.width / 2, disc.height / 2, disc_r + 1, left)
            im.paste(disc, box[:2], m)
            secs = timer_secs if t < t_timer else max(1, math.ceil(timer_secs - (t - t_timer)))
            ImageDraw.Draw(im).text(disc_c, str(secs), font=nf(70), fill=INK if left < 0.5 else SHEET,
                                    anchor="mm")
        return im

    steps.append(Step(base, [title], overlay=cover_overlay,
                      sfx=[(t_cards + k * stagger, "pop") for k in range(n)] +
                          [(t_timer + i, "tick") for i in range(timer_secs)],
                      type_start=0.15, type_window=w))
    durs.append(t_timer + timer_secs + 0.2)

    # ---- one print per option: its symbol huge, a ring in the other ink
    for k, o in enumerate(opts):
        base = sheet(seed, k + 1)
        col, other = ink_of(style, k, o), INKS[(k + 1) % 2]
        cx, cy = R - 250, SAFE.y + 330
        base = riso.ink(base, lambda d, s: riso.ring(d, s, cx - 150, cy + 60, 190, 9), other, seed + k, (2, -1))
        base = riso.ink(base, symbol(style, k, o, cx, cy, 420), col, seed + 20 + k)
        P.footer(base, k + 2, n + 2)
        d = ImageDraw.Draw(base)
        caps(d, X, SAFE.y + 70, "If you picked", 34, SOFT)
        lab = layout_text(o["label"], Box(X, cy + 260, SAFE.w, 220), weight=HEAD, max_size=170, min_size=80,
                          valign="top", line_spacing=0.92, color=INK)
        base = lab.draw(base)
        y = lab.top + lab.height + 70
        trait = text(o["trait"], y, TEXT, 60, 40, LOW - y, ls=1.2)
        w = window(chars(trait), 1.2, 2.8)
        steps.append(Step(base, [trait], sfx=[(0.0, "whoosh")], type_start=0.35, type_window=w))
        durs.append(0.35 + w + reveal_secs)

    # ---- ending
    base = sheet(seed, n + 1)
    P.footer(base, n + 2, n + 2)
    q = text("Which one did you **pick**?", SAFE.y + 60, HEAD, 120, 70, 360, ls=0.96)
    cta_y = LOW - 10
    cells, tw, th = grid(n, q.top + q.height + 70, cta_y - 110)
    rgba = base.convert("RGBA")
    for k, ((cx, cy), o) in enumerate(zip(cells, opts)):
        paste_card(rgba, option_card(style, k, o, tw, th, seed), cx, cy, 0)
    base = rgba.convert("RGB")
    w = window(chars(q), 0.8, 1.6)
    t_cta = 0.2 + w + 0.3

    def end_overlay(img, t):
        if t < t_cta:
            return img
        d = ImageDraw.Draw(img)
        e = caps(d, X, cta_y, "Tell me in the comments", 40, ORANGE)
        down_arrow(d, e + 30, cta_y - 4, ORANGE)
        return img

    steps.append(Step(base, [q], overlay=end_overlay, sfx=[(t_cta, "ding")], type_start=0.2, type_window=w))
    durs.append(t_cta + 2.2)
    return steps, durs
