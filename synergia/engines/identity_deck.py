"""Engine E in the Sunset look: a deck of cream cards under a golden-hour sky, and a magenta stamp.

Signs quiz: the title sits on top of a little deck; every sign is the next card, and a rubber stamp
thumps "THAT'S ME" onto its corner. The score key is three cards fanning open. Pick-one: the
options are a hand of cards, the countdown is a magenta sticker that bounces every second, and each
reveal gets stamped "THAT'S YOU".

Used by synergia/engines/identity.py when the theme's [quiz] style is "cards".
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from synergia.brand import paper as P
from synergia.brand.animate import Step
from synergia.brand.canvas import SAFE, Box
from synergia.brand.typography import TextLayout, font, layout_text
from synergia.config import CFG, hex_to_rgb
from synergia.engines.identity_editorial import paste_card

W, H = CFG.brand.width, CFG.brand.height
INK, SOFT, ROSE = P.INK, P.SOFT, P.ACCENT
CREAM = hex_to_rgb(getattr(CFG.layout, "card", "#FFF8F1"))
HEAD, HEAD_I, TEXT, STRONG = P.SERIF, P.SERIF_I, P.TEXT_W, P.STRONG_W
CX = W // 2
HALF = SAFE.right - CX
LOW = SAFE.bottom - 104


def sky(seed: int, variant: int) -> Image.Image:
    return P.background(seed, W, H, variant)


def text(s: str, y: int, weight: str, size: int, min_size: int, maxh: int, half: int = HALF - 40,
         color=None, ls: float = 1.1, where: str = "text") -> TextLayout:
    kw = P.highlight(where)
    if color is not None:
        kw["color"] = color
    lay = layout_text(s, Box(CX - half, y, 2 * half, maxh), weight=weight, max_size=size, min_size=min_size,
                      align="center", valign="top", line_spacing=ls, **kw)
    return lay.moved(dy=y - lay.top)


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


# ---------------------------------------------------------------- cards and the stamp
M = 50                                    # shadow margin around a card tile


def card(w: int, h: int, color=CREAM) -> Image.Image:
    """A cream card with round corners and a soft plum shadow (the tile has an M px margin)."""
    tile = Image.new("RGBA", (w + 2 * M, h + 2 * M), (0, 0, 0, 0))
    sh = Image.new("L", tile.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([M, M + 18, M + w, M + h + 18], radius=44, fill=70)
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    tile.alpha_composite(Image.merge("RGBA", (*[Image.new("L", tile.size, v) for v in (110, 40, 70)], sh)))
    ImageDraw.Draw(tile).rounded_rectangle([M, M, M + w, M + h], radius=44, fill=tuple(color) + (255,))
    return tile


def put_text(tile: Image.Image, lay: TextLayout) -> Image.Image:
    for k in range(len(lay.words)):
        spr, wx, wy = lay.sprite(k)
        tile.alpha_composite(spr, (wx, wy))
    return tile


def stamp(s: str, size: int = 46, seed: int = 0) -> Image.Image:
    """A rubber stamp: caps in a double rounded border, magenta ink that didn't take everywhere."""
    f = font("quiz_heavy", size)
    tw = int(f.getlength(s))
    w, h = tw + size * 2, int(size * 2.3)
    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    col = ROSE + (255,)
    d.rounded_rectangle([3, 3, w - 4, h - 4], radius=size * 0.4, outline=col, width=max(3, size // 9))
    d.rounded_rectangle([size * 0.28, size * 0.28, w - size * 0.28, h - size * 0.28], radius=size * 0.25,
                        outline=col, width=max(2, size // 18))
    d.text((w / 2, h / 2 + 2), s, font=f, fill=col, anchor="mm")
    rng = np.random.default_rng(seed)
    a = np.asarray(tile.getchannel("A"), np.float32)
    patchy = rng.uniform(0, 1, a.shape) < 0.12
    small = rng.uniform(0.75, 1.0, (max(2, h // 12), max(2, w // 12))).astype(np.float32)
    wash = np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
    a = a * wash * np.where(patchy, 0.35, 1.0)
    tile.putalpha(Image.fromarray(a.clip(0, 255).astype(np.uint8)))
    return tile


def thump(im: Image.Image, st: Image.Image, cx: int, cy: int, angle: float, p: float) -> None:
    """The stamp coming down: big and faint, then pressed flat (p 0 -> 1)."""
    if p <= 0:
        return
    e = _ease(p)
    sc = 1.6 - 0.6 * e
    t = st.resize((max(1, int(st.width * sc)), max(1, int(st.height * sc))), Image.BICUBIC)
    paste_card(im, t, cx, cy, angle, min(1.0, p * 1.6))


def option_card(style: str, i: int, opt: dict, w: int, h: int, label: int = 50) -> Image.Image:
    from synergia.engines.identity import draw_symbol
    tile = card(w, h)
    lab_h = int(h * 0.24)
    sym = int(min(w * 0.58, (h - lab_h) * 0.66))
    tile = draw_symbol(tile, style, i, opt, M + w // 2, M + (h - lab_h) // 2 + 14, sym)
    lab = layout_text(opt["label"], Box(M + 20, M + h - lab_h - 20, w - 40, lab_h), weight=HEAD,
                      max_size=label, min_size=22, align="center", valign="center", color=INK)
    return put_text(tile, lab)


def fan(n: int, cw: int, cy: int, spread: float = 8.0, step: float | None = None):
    step = step or min(cw * 1.04, (2 * HALF - cw) / max(1, n - 1))
    return [(int(CX + (k - (n - 1) / 2) * step), int(cy + abs(k - (n - 1) / 2) ** 1.7 * 16),
             -(k - (n - 1) / 2) * spread) for k in range(n)]


def deck_behind(im: Image.Image, w: int, h: int, cx: int, cy: int, n: int = 2) -> None:
    for k, ang in enumerate((-5.0, 4.0)[:n]):
        paste_card(im, card(w, h), cx + (-14 if k == 0 else 16), cy + 10, ang)


# ================================================================ checklist
def checklist_steps(data: dict, seed: int, window, chars) -> tuple[list[Step], list[float]]:
    signs = data["signs"]
    n = len(signs)
    steps, durs = [], []
    cw = 2 * HALF - 40

    # ---- cover: the title on top of a little deck
    base = sky(seed, 0)
    P.footer(base, 1, n + 2)
    title = text(data["cover_title"], 0, HEAD, 112, 64, 520, half=cw // 2 - 60, ls=1.02, where="headline")
    sub = text("Stamp every one that's **you**.", 0, TEXT, 46, 34, 120, half=cw // 2 - 60, color=SOFT)
    ch = title.height + sub.height + 260
    top = SAFE.y + 60 + max(0, (LOW - SAFE.y - 60 - ch) // 2) - 30
    title = title.moved(dy=top + 130 - title.top)
    sub = sub.moved(dy=title.top + title.height + 50 - sub.top)
    rgba = base.convert("RGBA")
    deck_behind(rgba, cw, ch, CX, top + ch // 2)
    paste_card(rgba, card(cw, ch), CX, top + ch // 2, 0)
    base = rgba.convert("RGB")
    _pill(base, "Quick quiz", CX, top)
    w = window(chars(title, sub), 1.0, 2.4)
    steps.append(Step(base, [title, sub], type_start=0.2, type_window=w))
    durs.append(0.2 + w + 1.3)

    # ---- one card per sign, stamped
    ch = 860
    ccy = SAFE.y + 40 + (LOW - SAFE.y - 40) // 2
    st = stamp("THAT'S ME", 44, seed)
    for i, sg in enumerate(signs):
        base = sky(seed, i + 1)
        P.footer(base, i + 2, n + 2)
        rgba = base.convert("RGBA")
        deck_behind(rgba, cw, ch, CX, ccy)
        paste_card(rgba, card(cw, ch), CX, ccy, 0)
        base = rgba.convert("RGB")
        d = ImageDraw.Draw(base)
        d.text((CX, ccy - ch // 2 + 90), f"{i + 1} / {n}", font=font(STRONG, 34), fill=SOFT, anchor="ms")
        lay = text(sg, 0, HEAD, 92, 54, 520, half=cw // 2 - 70, ls=1.06, where="headline")
        lay = lay.moved(dy=ccy - 60 - lay.height // 2 - lay.top)
        w = window(chars(lay), 0.8, 1.8)
        t_st = 0.2 + w + 0.15
        sx, sy = CX + cw // 2 - 190, ccy + ch // 2 - 130

        def overlay(img, t, t_st=t_st, sx=sx, sy=sy, i=i):
            if t < t_st:
                return img
            im = img.convert("RGBA")
            thump(im, st, sx, sy, -12 + (i % 3) * 4, (t - t_st) / 0.16)
            return im.convert("RGB")

        steps.append(Step(base, [lay], overlay=overlay, sfx=[(t_st + 0.12, "pop")], type_start=0.2, type_window=w))
        durs.append(t_st + 0.4 + (1.5 if i == n - 1 else 0.5))

    # ---- score: three cards fan open
    base = sky(seed, n + 1)
    P.footer(base, n + 2, n + 2)
    q = text("How many did you **stamp**?", SAFE.y + 60, HEAD, 104, 60, 280, ls=1.02, where="headline")
    a, b = max(1, round(n * 0.3)), max(2, round(n * 0.7))
    band = lambda lo, hi: f"{lo}" if lo == hi else f"{lo}–{hi}"    # noqa: E731
    cols = [(band(0, a), "Not you. Yet."), (band(a + 1, b), "Kinda you."), (band(b + 1, n), "Literally you.")]
    sw, sh = 250, 380
    fcy = q.top + q.height + 80 + sh // 2
    tiles = []
    for rng, lab in cols:
        tile = card(sw, sh)
        ImageDraw.Draw(tile).text((M + sw // 2, M + 180), rng, font=font(HEAD, 110), fill=ROSE, anchor="ms")
        tile = put_text(tile, layout_text(lab, Box(M + 20, M + 220, sw - 40, 130), weight=HEAD, max_size=42,
                                          min_size=26, align="center", valign="center", color=INK))
        tiles.append(tile)
    spots = fan(3, sw, fcy, 8.0, 265)
    cta = text("Comment your number", fcy + sh // 2 + 110, HEAD_I, 64, 44, 90, color=ROSE)
    w = window(chars(q), 0.8, 1.6)
    t_fan = 0.2 + w + 0.1
    t_cta = t_fan + 0.8

    def score_overlay(img, t):
        im = img.convert("RGBA")
        e = _ease((t - t_fan) / 0.6)
        for (x, y, ang), tile in zip(spots, tiles):
            paste_card(im, tile, int(CX + (x - CX) * e), int(fcy + (y - fcy) * e), ang * e)
        im = im.convert("RGB")
        if t >= t_cta:
            im = cta.draw(im, [min(1.0, (t - t_cta) / 0.4)] * len(cta.words))
        return im

    steps.append(Step(base, [q], overlay=score_overlay, sfx=[(t_fan, "whoosh"), (t_cta, "ding")],
                      type_start=0.2, type_window=w))
    durs.append(t_cta + 2.2)
    return steps, durs


def _pill(img: Image.Image, s: str, cx: int, cy: int) -> None:
    f = font(STRONG, 34)
    w = f.getlength(s)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([cx - w / 2 - 34, cy - 32, cx + w / 2 + 34, cy + 32], radius=32, fill=ROSE)
    d.text((cx, cy + 2), s, font=f, fill=(255, 255, 255), anchor="mm")


# ================================================================ pick one
def pick_steps(data: dict, seed: int, window, chars, timer_secs: int,
               reveal_secs: float) -> tuple[list[Step], list[float]]:
    opts, style = data["options"], data["style"]
    n = len(opts)
    steps, durs = [], []

    # ---- cover: a hand of cards, a bouncing sticker countdown
    base = sky(seed, 0)
    P.footer(base, 1, n + 2)
    title = text(data["cover_title"], SAFE.y + 60, HEAD, 96, 58, 330, ls=1.02, where="headline")
    cw = 185 if n == 4 else 240
    ch = int(cw * 1.4)
    cards_cy = title.top + title.height + 80 + ch // 2
    spots = fan(n, cw, cards_cy)
    cards = [option_card(style, k, o, cw, ch, 40) for k, o in enumerate(opts)]
    prompt = text("Pick one. Remember it.", cards_cy + ch // 2 + 90, TEXT, 46, 34, 70, color=SOFT)
    sticker_c = (CX, min(LOW - 70, prompt.top + prompt.height + 110))
    w = window(chars(title), 1.0, 2.0)
    t_deal = 0.15 + w + 0.2
    stagger = 0.2
    t_timer = t_deal + n * stagger + 0.4

    def cover_overlay(img, t):
        im = img.convert("RGBA")
        for k, ((x, y, ang), c) in enumerate(zip(spots, cards)):
            p = _ease((t - t_deal - k * stagger) / 0.3)
            if p > 0:
                paste_card(im, c, int(CX + (x - CX) * p), int(y + (1 - p) * 260), ang * p, min(1.0, p * 1.5))
        im = im.convert("RGB")
        if t >= t_deal + n * stagger:
            im = prompt.draw(im, [min(1.0, (t - t_deal - n * stagger) / 0.3)] * len(prompt.words))
        if t >= t_timer - 0.3:
            el = max(0.0, t - t_timer)
            secs = max(1, timer_secs - int(el)) if t >= t_timer else timer_secs
            beat = el % 1.0 if t >= t_timer else 1.0
            r = 62 * (1 + 0.18 * math.exp(-beat * 9))               # bounces on every second
            d = ImageDraw.Draw(im)
            d.ellipse([sticker_c[0] - r, sticker_c[1] - r, sticker_c[0] + r, sticker_c[1] + r], fill=ROSE)
            d.text((sticker_c[0], sticker_c[1] + 4), str(secs), font=font(HEAD, int(r * 1.3)), fill=(255, 255, 255),
                   anchor="mm")
        return im

    steps.append(Step(base, [title], overlay=cover_overlay,
                      sfx=[(t_deal + k * stagger, "whoosh") for k in range(n)] +
                          [(t_timer + i, "tick") for i in range(timer_secs)],
                      type_start=0.15, type_window=w))
    durs.append(t_timer + timer_secs + 0.2)

    # ---- each reveal: the card, stamped "THAT'S YOU", the trait beneath
    st = stamp("THAT'S YOU", 46, seed + 1)
    bw, bh = 520, 600
    for k, o in enumerate(opts):
        base = sky(seed, k + 1)
        P.footer(base, k + 2, n + 2)
        ccy = SAFE.y + 40 + bh // 2
        rgba = base.convert("RGBA")
        paste_card(rgba, option_card(style, k, o, bw, bh, 64), CX, ccy, -3 + (k % 2) * 6)
        base = rgba.convert("RGB")
        trait = text(o["trait"], ccy + bh // 2 + 80, TEXT, 54, 38, LOW - (ccy + bh // 2 + 80), ls=1.24)
        w = window(chars(trait), 1.2, 2.8)

        def reveal_overlay(img, t, ccy=ccy):
            if t < 0.35:
                return img
            im = img.convert("RGBA")
            thump(im, st, CX + bw // 2 - 60, ccy - bh // 2 + 70, 12, (t - 0.35) / 0.16)
            return im.convert("RGB")

        steps.append(Step(base, [trait], overlay=reveal_overlay, sfx=[(0.0, "whoosh"), (0.47, "pop")],
                          type_start=0.6, type_window=w))
        durs.append(0.6 + w + reveal_secs)

    # ---- ending
    base = sky(seed, n + 1)
    P.footer(base, n + 2, n + 2)
    q = text("Which one did you **pick**?", SAFE.y + 60, HEAD, 100, 60, 300, ls=1.02, where="headline")
    cw = 185 if n == 4 else 240
    ch = int(cw * 1.4)
    cy = q.top + q.height + 80 + ch // 2
    rgba = base.convert("RGBA")
    for k, ((x, y, ang), o) in enumerate(zip(fan(n, cw, cy), opts)):
        paste_card(rgba, option_card(style, k, o, cw, ch, 40), x, y, ang)
    base = rgba.convert("RGB")
    cta = text("Tell me in the comments", min(LOW - 80, cy + ch // 2 + 110), HEAD_I, 64, 44, 90, color=ROSE)
    w = window(chars(q, cta), 0.8, 2.0)
    steps.append(Step(base, [q, cta], type_start=0.2, type_window=w))
    durs.append(0.2 + w + 2.0)
    return steps, durs
