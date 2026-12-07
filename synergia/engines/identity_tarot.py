"""Engine E in the Midnight look: a tarot reading under a night sky.

Signs quiz: the cover turns over a card; then every sign is a title card of its own, centred like a
film's opening titles, with a row of stars that light up one by one. The score key is three cards,
a new, a half and a full moon. Pick-one: the options are dealt as tarot cards in a fan, the
countdown is a gold roman numeral in a ring that runs out, and each reveal turns the card over.

Used by synergia/engines/identity.py when the theme's [quiz] style is "cinematic".
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

from synergia.brand import deco, paper as P
from synergia.brand.animate import Step
from synergia.brand.canvas import SAFE, Box
from synergia.brand.elements import _patch
from synergia.brand.typography import TextLayout, font, layout_text
from synergia.config import CFG, hex_to_rgb
from synergia.engines.identity_editorial import paste_card

W, H = CFG.brand.width, CFG.brand.height
GOLD, INK, SOFT = P.ACCENT, P.INK, P.SOFT
SURFACE = hex_to_rgb(CFG.quiz.surface)
HEAD, TEXT, STRONG, NUM = P.SERIF, P.TEXT_W, P.STRONG_W, P.NUM_W
CX = W // 2
HALF = SAFE.right - CX                    # centred column: CX +- HALF stays inside the safe zone
LOW = SAFE.bottom - 104


def sky(seed: int, variant: int) -> Image.Image:
    img = P.background(seed, W, H, variant)
    return deco.frame(img, GOLD)


def text(s: str, y: int, weight: str, size: int, min_size: int, maxh: int, color=None, ls: float = 1.08,
         half: int = HALF - 20, align: str = "center") -> TextLayout:
    kw = P.highlight("text")
    if color is not None:
        kw["color"] = color
    lay = layout_text(s, Box(CX - half, y, 2 * half, maxh), weight=weight, max_size=size, min_size=min_size,
                      align=align, valign="top", line_spacing=ls, **kw)
    return lay.moved(dy=y - lay.top)


def caps(d: ImageDraw.ImageDraw, cx: float, y: float, s: str, size: int = 30, fill=None, spacing: int = 7) -> None:
    """Letter-spaced caps centred on cx (baseline y)."""
    f = font(STRONG, size)
    s = s.upper()
    w = sum(f.getlength(ch) + spacing for ch in s) - spacing
    x = cx - w / 2
    for ch in s:
        d.text((x, y), ch, font=f, fill=tuple(fill or GOLD), anchor="ls")
        x += f.getlength(ch) + spacing


def kicker(img: Image.Image, s: str, y: int) -> None:
    """"—  III  —": a centred gold word between two short rules."""
    d = ImageDraw.Draw(img)
    f = font(STRONG, 30)
    w = sum(f.getlength(ch) + 7 for ch in s.upper()) - 7
    caps(d, CX, y, s)
    for side in (-1, 1):
        x = CX + side * (w / 2 + 24)
        d.line([(x, y - 11), (x + side * 80, y - 11)], fill=GOLD, width=2)


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


# ---------------------------------------------------------------- cards
def line_symbol(tile: Image.Image, style: str, i: int, opt: dict, cx: float, cy: float, size: float) -> Image.Image:
    """The option's symbol as gold line art (colours: a disc of that colour in a gold ring)."""
    if style == "numbers":
        ImageDraw.Draw(tile).text((cx, cy), str(i + 1), font=font(NUM, int(size * 1.1)), fill=GOLD, anchor="mm")
        return tile
    from synergia.engines.identity import _shape_points
    box = int(size + 20)
    g = GOLD + (255,)

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        c = box * s / 2
        r = size * s * 0.46
        wd = max(2, int(size * 0.035 * s))
        if style == "doors":
            for k in (1.0, 0.7):                     # an arched doorway, and a smaller arch inside
                w2, top = r * 0.62 * k, c - r * k
                d.arc([c - w2, top, c + w2, top + 2 * w2], 180, 360, fill=g, width=wd)
                d.line([(c - w2, top + w2), (c - w2, c + r)], fill=g, width=wd)
                d.line([(c + w2, top + w2), (c + w2, c + r)], fill=g, width=wd)
            d.line([(c - r * 0.8, c + r), (c + r * 0.8, c + r)], fill=g, width=wd)
            kr = r * 0.06
            d.ellipse([c + r * 0.3 - kr, c + r * 0.25 - kr, c + r * 0.3 + kr, c + r * 0.25 + kr], fill=g)
        elif style == "colours":
            col = hex_to_rgb(opt.get("color", "#D8B36A")) + (255,)
            d.ellipse([c - r, c - r, c + r, c + r], outline=g, width=wd)
            d.ellipse([c - r * 0.78, c - r * 0.78, c + r * 0.78, c + r * 0.78], fill=col)
        elif opt.get("shape") == "circle":
            d.ellipse([c - r, c - r, c + r, c + r], outline=g, width=wd)
            d.ellipse([c - r * 0.7, c - r * 0.7, c + r * 0.7, c + r * 0.7], outline=g, width=max(1, wd // 2))
        else:
            for k in (1.0, 0.66):
                pts = _shape_points(opt.get("shape", "square"), c, c, r * k)
                d.line(pts + pts[:1], fill=g, width=wd if k == 1 else max(1, wd // 2), joint="curve")

    return _patch(tile, int(cx - box / 2), int(cy - box / 2), box, box, draw)


def option_card(style: str, i: int, opt: dict, w: int, h: int) -> Image.Image:
    """A tarot card: roman numeral on top, the symbol in gold line art, the name on the plaque."""
    tile = deco.card_face(w, h, SURFACE, GOLD)
    d = ImageDraw.Draw(tile)
    d.text((w // 2, int(h * 0.13)), deco.roman(i + 1), font=font(NUM, int(h * 0.075)), fill=GOLD, anchor="ms")
    tile = line_symbol(tile, style, i, opt, w / 2, h * 0.47, min(w * 0.6, h * 0.42))
    py = int(h * 0.78)
    d = ImageDraw.Draw(tile)
    d.line([(w * 0.18, py), (w * 0.82, py)], fill=GOLD, width=max(1, h // 300))
    lab = layout_text(opt["label"].upper(), Box(int(w * 0.1), py + 8, int(w * 0.8), int(h * 0.14)), weight=STRONG,
                      max_size=int(h * 0.05), min_size=14, align="center", valign="center", color=INK)
    for k in range(len(lab.words)):
        spr, wx, wy = lab.sprite(k)
        tile.alpha_composite(spr, (wx, wy))
    return tile


def moon_card(k: int, rng: str, w: int, h: int) -> Image.Image:
    """Score card: a new / half / full moon, the range on top."""
    tile = deco.card_face(w, h, SURFACE, GOLD)
    d = ImageDraw.Draw(tile)
    d.text((w // 2, int(h * 0.2)), rng, font=font(NUM, int(h * 0.12)), fill=GOLD, anchor="ms")

    def draw(dd, s):
        deco.moon(dd, w / 2 * s, h * 0.55 * s, w * 0.26 * s, (0.0, 0.5, 1.0)[k], GOLD + (255,),
                  SURFACE + (255,), 3 * s)

    return _patch(tile, 0, 0, w, h, draw)


def back(w: int, h: int) -> Image.Image:
    return deco.card_back(w, h, SURFACE, GOLD)


def stars(img: Image.Image, n: int, lit: int, y: int, glow: float = 1.0) -> Image.Image:
    """n sparkles in a row; the first `lit` are gold, the last of them flaring as it lights."""
    gap = 64
    x0 = CX - gap * (n - 1) / 2

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        for k in range(n):
            cx, cy = (x0 + k * gap - (x0 - 40)) * s, 40 * s
            if k < lit:
                r = 17
                if k == lit - 1 and glow < 1:
                    e = _ease(glow)
                    r = 17 * (e + 0.6 * math.sin(math.pi * e))
                d.polygon(deco.star_points(cx, cy, r * s), fill=GOLD + (255,))
            else:
                pts = deco.star_points(cx, cy, 14 * s)
                d.line(pts + pts[:1], fill=SOFT + (150,), width=int(1.5 * s))

    return _patch(img, int(x0 - 40), y - 40, int(gap * (n - 1) + 80), 80, draw)


def fan(n: int, cw: int, cy: int, spread: float = 7.0):
    """Centres and angles of n cards dealt in a fan around (CX, cy)."""
    step = min(cw * 0.86, (2 * HALF - cw) / max(1, n - 1))
    out = []
    for k in range(n):
        u = k - (n - 1) / 2
        out.append((int(CX + u * step), int(cy + abs(u) ** 1.6 * 14), -u * spread))
    return out


# ================================================================ checklist
def checklist_steps(data: dict, seed: int, window, chars) -> tuple[list[Step], list[float]]:
    signs = data["signs"]
    n = len(signs)
    steps, durs = [], []

    # ---- cover: a card turns over, the title beneath it
    base = sky(seed, 0)
    P.footer(base, None)
    cw, ch = 340, 540
    ccy = SAFE.y + 60 + ch // 2
    face = deco.card_face(cw, ch, SURFACE, GOLD)
    fd = ImageDraw.Draw(face)
    fd.text((cw // 2, int(ch * 0.14)), deco.roman(n), font=font(NUM, 46), fill=GOLD, anchor="ms")
    def sparkles(d, s):                                   # a big sparkle and two small ones
        for x, y, r in ((0.5, 0.47, 92), (0.3, 0.33, 30), (0.7, 0.6, 24)):
            d.polygon(deco.star_points(cw * x * s, ch * y * s, r * s), fill=GOLD + (255,))

    face = _patch(face, 0, 0, cw, ch, sparkles)
    caps(ImageDraw.Draw(face), cw / 2, int(ch * 0.86), "The signs", 24, INK, 6)
    title = text(data["cover_title"], ccy + ch // 2 + 60, HEAD, 92, 56, 300, ls=1.04)
    sub = text("Count the ones that are **you**.", title.top + title.height + 40, TEXT, 46, 34, 120,
               color=SOFT)
    bk = back(cw, ch)
    w = window(chars(title, sub), 1.0, 2.2)

    def cover_overlay(img, t, face=face, bk=bk):
        im = img.convert("RGBA")
        paste_card(im, deco.flip(face, bk, (t - 0.3) / 0.6), CX, ccy, 0)
        return im.convert("RGB")

    steps.append(Step(base, [title, sub], overlay=cover_overlay, sfx=[(0.3, "whoosh")],
                      type_start=0.8, type_window=w))
    durs.append(0.8 + w + 1.3)

    # ---- one title card per sign
    for i, sg in enumerate(signs):
        base = sky(seed, i + 1)
        P.footer(base, i + 2, n + 2)
        lay = text(sg, 0, HEAD, 96, 56, 560, ls=1.06)
        top = (SAFE.y + LOW) // 2 - lay.height // 2 - 30
        lay = lay.moved(dy=top - lay.top)
        kicker(base, f"Sign {deco.roman(i + 1)}", top - 70)
        d = ImageDraw.Draw(base)
        y = lay.top + lay.height + 60
        d.line([(CX - 60, y), (CX + 60, y)], fill=GOLD, width=2)
        star_y = LOW - 70

        def overlay(img, t, i=i):
            return stars(img, n, i + 1, star_y, (t - 0.15) / 0.5)

        w = window(chars(lay), 0.9, 2.0)
        steps.append(Step(base, [lay], overlay=overlay, sfx=[(0.15, "ding")], type_start=0.3, type_window=w))
        durs.append(0.3 + w + (1.6 if i == n - 1 else 0.8))

    # ---- score: three moon cards turn over
    base = sky(seed, n + 1)
    P.footer(base, n + 2, n + 2)
    q = text("How many were **you**?", SAFE.y + 70, HEAD, 100, 60, 260, ls=1.04)
    a, b = max(1, round(n * 0.3)), max(2, round(n * 0.7))
    band = lambda lo, hi: f"{lo}" if lo == hi else f"{lo}–{hi}"    # noqa: E731
    cols = [(band(0, a), "Not you. Yet."), (band(a + 1, b), "Kinda you."), (band(b + 1, n), "Literally you.")]
    gap = 28
    cw = (2 * HALF - 2 * gap) // 3
    ch = int(cw * 1.6)
    cy = q.top + q.height + 70 + ch // 2
    xs = [CX - HALF + cw // 2 + k * (cw + gap) for k in range(3)]
    faces = [moon_card(k, rng, cw, ch) for k, (rng, _) in enumerate(cols)]
    bk = back(cw, ch)
    labels = [layout_text(lab, Box(x - cw // 2, cy + ch // 2 + 26, cw, 90), weight=STRONG, max_size=36, min_size=24,
                          align="center", valign="top", color=INK) for x, (_, lab) in zip(xs, cols)]
    w = window(chars(q), 0.8, 1.6)
    t_cards = 0.2 + w + 0.1
    t_cta = t_cards + 3 * 0.35 + 0.5
    cta = text("Comment your number", LOW - 70, HEAD, 60, 44, 80, color=GOLD)

    def score_overlay(img, t):
        im = img.convert("RGBA")
        for k in range(3):
            p = (t - t_cards - k * 0.35) / 0.5
            if p <= 0:
                paste_card(im, bk, xs[k], cy, 0)
                continue
            paste_card(im, deco.flip(faces[k], bk, p), xs[k], cy, 0)
            if p >= 1:
                im = labels[k].draw(im).convert("RGBA")
        im = im.convert("RGB")
        if t >= t_cta:
            im = cta.draw(im, [min(1.0, (t - t_cta) / 0.4)] * len(cta.words))
        return im

    steps.append(Step(base, [q], overlay=score_overlay,
                      sfx=[(t_cards + k * 0.35, "whoosh") for k in range(3)] + [(t_cta, "ding")],
                      type_start=0.2, type_window=w))
    durs.append(t_cta + 2.2)
    return steps, durs


# ================================================================ pick one
def pick_steps(data: dict, seed: int, window, chars, timer_secs: int,
               reveal_secs: float) -> tuple[list[Step], list[float]]:
    opts, style = data["options"], data["style"]
    n = len(opts)
    steps, durs = [], []

    # ---- cover: cards dealt in a fan, a roman countdown in a ring
    base = sky(seed, 0)
    P.footer(base, 1, n + 2)
    title = text(data["cover_title"], SAFE.y + 70, HEAD, 92, 56, 330, ls=1.04)
    cw = 220 if n == 4 else 250
    ch = int(cw * 1.62)
    cards_cy = title.top + title.height + 60 + ch // 2
    spots = fan(n, cw, cards_cy)
    cards = [option_card(style, k, o, cw, ch) for k, o in enumerate(opts)]
    prompt = text("Pick a card. Remember it.", cards_cy + ch // 2 + 70, TEXT, 44, 32, 70, color=SOFT)
    ring_r = 70
    ring_c = (CX, min(LOW - ring_r - 10, prompt.top + prompt.height + 40 + ring_r))
    w = window(chars(title), 1.0, 2.0)
    t_deal = 0.15 + w + 0.2
    stagger = 0.22
    t_timer = t_deal + n * stagger + 0.4

    def cover_overlay(img, t):
        im = img.convert("RGBA")
        for k, ((x, y, ang), card) in enumerate(zip(spots, cards)):
            p = _ease((t - t_deal - k * stagger) / 0.3)
            if p <= 0:
                continue
            paste_card(im, card, int(CX + (x - CX) * p), int(y + (1 - p) * 300), ang * p, min(1.0, p * 1.5))
        im = im.convert("RGB")
        if t >= t_deal + n * stagger:
            im = prompt.draw(im, [min(1.0, (t - t_deal - n * stagger) / 0.3)] * len(prompt.words))
            left = 1.0 if t < t_timer else max(0.0, 1 - (t - t_timer) / timer_secs)
            secs = timer_secs if t < t_timer else max(1, math.ceil(timer_secs - (t - t_timer)))

            def ring(d, s):
                c = (ring_r + 8) * s
                d.ellipse([c - ring_r * s, c - ring_r * s, c + ring_r * s, c + ring_r * s],
                          outline=SOFT + (90,), width=int(2 * s))
                if left > 0:
                    d.arc([c - ring_r * s, c - ring_r * s, c + ring_r * s, c + ring_r * s], -90, -90 + 360 * left,
                          fill=GOLD + (255,), width=int(4 * s))

            im = _patch(im, ring_c[0] - ring_r - 8, ring_c[1] - ring_r - 8, 2 * ring_r + 16, 2 * ring_r + 16, ring)
            ImageDraw.Draw(im).text(ring_c, deco.roman(secs), font=font(NUM, 64), fill=GOLD, anchor="mm")
        return im

    steps.append(Step(base, [title], overlay=cover_overlay,
                      sfx=[(t_deal + k * stagger, "whoosh") for k in range(n)] +
                          [(t_timer + i, "tick") for i in range(timer_secs)],
                      type_start=0.15, type_window=w))
    durs.append(t_timer + timer_secs + 0.2)

    # ---- each reveal turns the card over
    big_w, big_h = 360, 584
    for k, o in enumerate(opts):
        base = sky(seed, k + 1)
        P.footer(base, k + 2, n + 2)
        kicker(base, "If you drew", SAFE.y + 70)
        ccy = SAFE.y + 110 + big_h // 2
        face, bk = option_card(style, k, o, big_w, big_h), back(big_w, big_h)
        trait = text(o["trait"], ccy + big_h // 2 + 70, TEXT, 54, 38, LOW - (ccy + big_h // 2 + 70), ls=1.24)

        def reveal_overlay(img, t, face=face, bk=bk, ccy=ccy):
            im = img.convert("RGBA")
            paste_card(im, deco.flip(face, bk, (t - 0.1) / 0.6), CX, ccy, 0)
            return im.convert("RGB")

        w = window(chars(trait), 1.2, 2.8)
        steps.append(Step(base, [trait], overlay=reveal_overlay, sfx=[(0.1, "whoosh")],
                          type_start=0.75, type_window=w))
        durs.append(0.75 + w + reveal_secs)

    # ---- ending
    base = sky(seed, n + 1)
    P.footer(base, n + 2, n + 2)
    q = text("Which card did you **draw**?", SAFE.y + 70, HEAD, 96, 58, 300, ls=1.04)
    cw = 210 if n == 4 else 240
    ch = int(cw * 1.62)
    cy = q.top + q.height + 70 + ch // 2
    rgba = base.convert("RGBA")
    for k, ((x, y, ang), o) in enumerate(zip(fan(n, cw, cy), opts)):
        paste_card(rgba, option_card(style, k, o, cw, ch), x, y, ang)
    base = rgba.convert("RGB")
    cta = text("Tell me in the comments", min(LOW - 70, cy + ch // 2 + 90), HEAD, 60, 44, 80, color=GOLD)
    w = window(chars(q, cta), 0.8, 2.0)
    steps.append(Step(base, [q, cta], type_start=0.2, type_window=w))
    durs.append(0.2 + w + 2.0)
    return steps, durs
