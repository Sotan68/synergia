"""Engine E in the Minimal look: Swiss posters in black on grey-white.

Signs quiz: each sign is set big at the top; its number, condensed and huge, fills the bottom right;
a row of squares fills in as you go. The score key is a typographic table. Pick-one: the options sit
in a hairline grid as cells A, B, C, D; the countdown is one giant digit; each reveal turns the
page to the theme's colour with the letter huge.

Used by synergia/engines/identity.py when the theme's [quiz] style is "swiss".
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

from synergia.brand import paper as P
from synergia.brand.animate import Step
from synergia.brand.canvas import SAFE, Box
from synergia.brand.elements import _patch
from synergia.brand.layouts import top_chrome
from synergia.brand.typography import TextLayout, font, layout_text
from synergia.config import CFG, hex_to_rgb

W, H = CFG.brand.width, CFG.brand.height
INK, SOFT, PAPER, ACC = P.INK, P.SOFT, P.PAPER, P.ACCENT   # ACC: the one colour
ON = P.on(ACC)                             # type on the colour
HEAD, TEXT, STRONG, NUM = P.SERIF, P.TEXT_W, P.STRONG_W, P.NUM_W
X, R = SAFE.x, SAFE.right
TOP = SAFE.y + 60                          # the signature row (bar, name, page)
LOW = SAFE.bottom - 40                     # Minimal has nothing in the footer row


def page(seed: int, variant: int, dark: bool = False) -> Image.Image:
    img = P.background(seed, W, H, variant)
    if dark:
        ImageDraw.Draw(img).rectangle([0, 0, W, H], fill=ACC)
    return img


def text(s: str, y: int, weight: str, size: int, min_size: int, maxh: int, x: int = X, w: int = SAFE.w,
         color=None, ls: float = 1.0, inverted: bool = False) -> TextLayout:
    """Text whose top is at y; **accent** words reversed out of a block."""
    kw = P.highlight("text")
    if inverted:
        kw.update(color=ON, marker=ON, accent_color=ACC)            # on the colour page
    if color is not None:
        kw["color"] = color
    lay = layout_text(s, Box(x, y, w, maxh), weight=weight, max_size=size, min_size=min_size,
                      valign="top", line_spacing=ls, **kw)
    return lay.moved(dy=y - lay.top)


def bottom(lay: TextLayout, y: int) -> TextLayout:
    """Move a block so it ends at y."""
    return lay.moved(dy=y - lay.height - lay.top)


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def squares(img: Image.Image, n: int, done: int, y: int, fill: float = 1.0, ink=INK, color=ACC) -> Image.Image:
    """n squares in a row; the first `done` filled, the last of them filling from the bottom."""
    s, gap = 34, 12
    d = ImageDraw.Draw(img)
    for k in range(n):
        x = X + k * (s + gap)
        d.rectangle([x, y, x + s, y + s], outline=ink, width=3)
        if k < done:
            f = 1.0 if k < done - 1 else _ease(fill)
            if f > 0:
                d.rectangle([x + 3, y + s - (s - 3) * f, x + s - 3, y + s - 3], fill=color)
    return img


def symbol(img: Image.Image, style: str, i: int, opt: dict, cx: float, cy: float, size: float,
           ink=INK, bg=PAPER) -> Image.Image:
    """The option's symbol as one flat shape (colours keep their colour)."""
    if style == "numbers":
        ImageDraw.Draw(img).text((cx, cy), str(i + 1), font=font(NUM, int(size * 1.2)), fill=ink, anchor="mm")
        return img
    from synergia.engines.identity import _shape_points
    box = int(size + 16)
    col = (hex_to_rgb(opt["color"]) if style == "colours" and opt.get("color") else ink) + (255,)

    def draw(d: ImageDraw.ImageDraw, s: int) -> None:
        c = box * s / 2
        r = size * s * 0.46
        if style == "doors":
            w2 = r * 0.6
            d.rectangle([c - w2, c - r, c + w2, c + r], fill=col)
            kr = r * 0.08
            d.ellipse([c + w2 * 0.5 - kr, c + r * 0.1 - kr, c + w2 * 0.5 + kr, c + r * 0.1 + kr], fill=bg + (255,))
        elif style == "colours" or opt.get("shape") == "circle":
            d.ellipse([c - r, c - r, c + r, c + r], fill=col)
        else:
            d.polygon(_shape_points(opt.get("shape", "square"), c, c, r), fill=col)

    return _patch(img, int(cx - box / 2), int(cy - box / 2), box, box, draw)


LETTERS = "ABCDEFGH"


def grid_cells(n: int, top: int, bottom: int):
    """(x0, y0, x1, y1) of n cells in a hairline grid: 2 x 2 for four, a row for three."""
    if n == 4:
        mx, my = X + SAFE.w // 2, (top + bottom) // 2
        return [(X, top, mx, my), (mx, top, R, my), (X, my, mx, bottom), (mx, my, R, bottom)]
    w = SAFE.w / n
    return [(int(X + k * w), top, int(X + (k + 1) * w), bottom) for k in range(n)]


def draw_grid(img: Image.Image, cells, style: str, opts: list[dict], shown: int | None = None) -> Image.Image:
    """The grid lines, and in each cell: its letter, the symbol, the label."""
    d = ImageDraw.Draw(img)
    x0s = sorted({c[0] for c in cells} | {c[2] for c in cells})
    y0s = sorted({c[1] for c in cells} | {c[3] for c in cells})
    for x in x0s:
        d.line([(x, y0s[0]), (x, y0s[-1])], fill=INK, width=2)
    for y in y0s:
        d.line([(x0s[0], y), (x0s[-1], y)], fill=INK, width=2)
    for k, ((a, b, c, e), o) in enumerate(zip(cells, opts)):
        if shown is not None and k >= shown:
            continue
        w, h = c - a, e - b
        d.text((a + 22, b + 20), LETTERS[k], font=font(NUM, int(h * 0.26)), fill=ACC, anchor="lt")
        img = symbol(img, style, k, o, a + w * 0.62, b + h * 0.42, min(w * 0.42, h * 0.46))
        lab = layout_text(o["label"], Box(a + 22, b + h - 80, w - 44, 64), weight=STRONG, max_size=40, min_size=22,
                          valign="bottom", color=INK)
        img = lab.draw(img)
        d = ImageDraw.Draw(img)
    return img


# ================================================================ checklist
def checklist_steps(data: dict, seed: int, window, chars) -> tuple[list[Step], list[float]]:
    signs = data["signs"]
    n = len(signs)
    steps, durs = [], []

    # ---- cover
    base = page(seed, 0)
    top_chrome(base, TOP, 1, n + 2)
    title = text(data["cover_title"], TOP + 150, HEAD, 150, 76, 720, ls=0.95)
    sub = bottom(text("Count every one that's **you**.", 0, TEXT, 52, 38, 140), LOW - 90)
    base = squares(base, n, 0, LOW - 34)
    w = window(chars(title, sub), 1.0, 2.4)
    steps.append(Step(base, [title, sub], type_start=0.2, type_window=w))
    durs.append(0.2 + w + 1.3)

    # ---- one poster per sign
    big = font(NUM, 640)
    for i, sg in enumerate(signs):
        base = page(seed, i + 1)
        top_chrome(base, TOP, i + 2, n + 2)
        ImageDraw.Draw(base).text((R + 20, LOW + 20), f"{i + 1:02d}", font=big, fill=ACC, anchor="rs")
        sq_y = TOP + 90
        lay = text(sg, TOP + 200, HEAD, 92, 52, 440, ls=1.0)

        def overlay(img, t, i=i):
            return squares(img, n, i + 1, sq_y, (t - 0.1) / 0.3)

        w = window(chars(lay), 0.8, 1.8)
        steps.append(Step(base, [lay], overlay=overlay, sfx=[(0.1, "tick")], type_start=0.25, type_window=w))
        durs.append(0.25 + w + (1.6 if i == n - 1 else 0.7))

    # ---- score: a table
    base = page(seed, n + 1)
    top_chrome(base, TOP, n + 2, n + 2)
    q = text("How many were **you**?", TOP + 150, HEAD, 120, 70, 300, ls=0.96)
    a, b = max(1, round(n * 0.3)), max(2, round(n * 0.7))
    band = lambda lo, hi: f"{lo}" if lo == hi else f"{lo}–{hi}"    # noqa: E731
    rows = [(band(0, a), "Not you. Yet."), (band(a + 1, b), "Kinda you."), (band(b + 1, n), "Literally you.")]
    t0 = q.top + q.height + 80
    rh = 190
    labels = [text(lab, t0 + k * rh + rh // 2 - 30, STRONG, 52, 34, 70, x=X + 340, w=SAFE.w - 340)
              for k, (_, lab) in enumerate(rows)]
    cta_y = t0 + 3 * rh + 60
    w = window(chars(q), 0.8, 1.6)
    t_rows = 0.2 + w + 0.1
    t_cta = t_rows + 3 * 0.3 + 0.3
    nf = font(NUM, 170)

    def score_overlay(img, t):
        d = ImageDraw.Draw(img)
        for k, (rng, _) in enumerate(rows):
            p = _ease((t - t_rows - k * 0.3) / 0.35)
            if p <= 0:
                continue
            y = t0 + k * rh
            d.line([(X, y), (X + SAFE.w * p, y)], fill=INK, width=3)
            if p >= 1:
                d.text((X - 6, y + rh - 22), rng, font=nf, fill=ACC, anchor="ls")
                img = labels[k].draw(img)
                d = ImageDraw.Draw(img)
        if t >= t_cta:
            d.line([(X, t0 + 3 * rh), (R, t0 + 3 * rh)], fill=INK, width=3)
            f = font(STRONG, 40)
            s = "COMMENT YOUR NUMBER"
            tw = f.getlength(s)
            d.rectangle([X, cta_y, X + tw + 100, cta_y + 76], fill=ACC)
            d.text((X + 26, cta_y + 52), s, font=f, fill=ON, anchor="ls")
            ax = X + tw + 62
            d.line([(ax, cta_y + 18), (ax, cta_y + 56)], fill=ON, width=4)
            d.line([(ax - 12, cta_y + 44), (ax, cta_y + 58), (ax + 12, cta_y + 44)], fill=ON, width=4)
        return img

    steps.append(Step(base, [q], overlay=score_overlay,
                      sfx=[(t_rows + k * 0.3, "tick") for k in range(3)] + [(t_cta, "pop")],
                      type_start=0.2, type_window=w))
    durs.append(t_cta + 2.2)
    return steps, durs


# ================================================================ pick one
def pick_steps(data: dict, seed: int, window, chars, timer_secs: int,
               reveal_secs: float) -> tuple[list[Step], list[float]]:
    opts, style = data["options"], data["style"]
    n = len(opts)
    steps, durs = [], []

    # ---- cover: the grid, one giant digit counting down
    base = page(seed, 0)
    top_chrome(base, TOP, 1, n + 2)
    title = text(data["cover_title"], TOP + 140, HEAD, 104, 60, 360, ls=0.96)
    g_top = title.top + title.height + 60
    g_bot = min(LOW - 190, g_top + (700 if n == 4 else 460))
    cells = grid_cells(n, g_top, g_bot)
    prompt_y = LOW - 10
    big = font(NUM, 210)
    w = window(chars(title), 1.0, 2.0)
    t_cells = 0.15 + w + 0.15
    stagger = 0.18
    t_timer = t_cells + n * stagger + 0.3
    plain = base.copy()

    def cover_overlay(img, t, cells=cells):
        shown = sum(1 for k in range(n) if t >= t_cells + k * stagger)
        img = draw_grid(img, cells, style, opts, shown)
        if t >= t_cells + n * stagger:
            d = ImageDraw.Draw(img)
            d.text((X, prompt_y), "PICK ONE.", font=font(STRONG, 48), fill=INK, anchor="ls")
            d.text((X, prompt_y - 62), "Remember it.", font=font(TEXT, 40), fill=SOFT, anchor="ls")
            secs = timer_secs if t < t_timer else max(1, math.ceil(timer_secs - (t - t_timer)))
            d.text((R + 6, prompt_y + 6), str(secs), font=big, fill=ACC, anchor="rs")
        return img

    steps.append(Step(plain, [title], overlay=cover_overlay,
                      sfx=[(t_cells + k * stagger, "tick") for k in range(n)] +
                          [(t_timer + i, "tick") for i in range(timer_secs)],
                      type_start=0.15, type_window=w))
    durs.append(t_timer + timer_secs + 0.2)

    # ---- each reveal: the page turns to the colour, the letter huge
    for k, o in enumerate(opts):
        base = page(seed, k + 1, dark=True)
        top_chrome(base, TOP, k + 2, n + 2, ink=ON, bar=ON)
        d = ImageDraw.Draw(base)
        d.text((X - 20, TOP + 640), LETTERS[k], font=font(NUM, 620), fill=ON, anchor="ls")
        base = symbol(base, style, k, o, R - 170, TOP + 380, 260, ink=ON, bg=ACC)
        lab = text(o["label"], TOP + 700, HEAD, 96, 56, 130, inverted=True)
        y = lab.top + lab.height + 50
        trait = text(o["trait"], y, TEXT, 54, 38, LOW - y, inverted=True, ls=1.22)
        base = lab.draw(base)
        w = window(chars(trait), 1.2, 2.8)
        steps.append(Step(base, [trait], sfx=[(0.0, "whoosh")], type_start=0.3, type_window=w))
        durs.append(0.3 + w + reveal_secs)

    # ---- ending
    base = page(seed, n + 1)
    top_chrome(base, TOP, n + 2, n + 2)
    letters = ", ".join(LETTERS[:n - 1]) + f" or {LETTERS[n - 1]}"
    q = text(f"{letters}?", TOP + 140, HEAD, 120, 70, 300, ls=0.96)
    g_top = q.top + q.height + 60
    end_cells = grid_cells(n, g_top, min(LOW - 160, g_top + (640 if n == 4 else 420)))
    base = draw_grid(base, end_cells, style, opts)
    cta_y = LOW - 76
    w = window(chars(q), 0.6, 1.4)
    t_cta = 0.2 + w + 0.3

    def end_overlay(img, t):
        if t < t_cta:
            return img
        d = ImageDraw.Draw(img)
        f = font(STRONG, 40)
        s = "TELL ME IN THE COMMENTS"
        tw = f.getlength(s)
        p = _ease((t - t_cta) / 0.25)
        d.rectangle([X, cta_y, X + (tw + 100) * p, cta_y + 76], fill=ACC)
        if p >= 1:
            d.text((X + 26, cta_y + 52), s, font=f, fill=ON, anchor="ls")
            ax = X + tw + 62
            d.line([(ax, cta_y + 18), (ax, cta_y + 56)], fill=ON, width=4)
            d.line([(ax - 12, cta_y + 44), (ax, cta_y + 58), (ax + 12, cta_y + 44)], fill=ON, width=4)
        return img

    steps.append(Step(base, [q], overlay=end_overlay, sfx=[(t_cta, "pop")], type_start=0.2, type_window=w))
    durs.append(t_cta + 2.2)
    return steps, durs
