"""Engine E in the Gazette look: the quiz page of a newspaper.

Signs quiz: the signs are printed as a ballot down the column, each with an empty box that gets an
ink X. The score key is a sidebar with dotted leaders. Pick-one: the options are classified ads in
ruled boxes, the countdown is a STOP PRESS box, and each reveal is a short article with a drop cap.

Used by synergia/engines/identity.py when the theme's [quiz] style is "gazette".
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

from synergia.brand import paper as P, pen
from synergia.brand.animate import Step
from synergia.brand.canvas import SAFE, Box
from synergia.brand.layouts import Gazette
from synergia.brand.typography import TextLayout, font, layout_text
from synergia.config import CFG
from synergia.engines.identity_swiss import symbol as flat_symbol

W, H = CFG.brand.width, CFG.brand.height
INK, SOFT, RED = P.INK, P.SOFT, P.ACCENT
HEAD, HEAD_I, TEXT, STRONG, BODY = P.SERIF, P.SERIF_I, P.TEXT_W, P.STRONG_W, P.PARA_W
X, R = SAFE.x, SAFE.right
LOW = SAFE.bottom - 10          # no footer: the masthead signs the page
MOTTO = "The quiz page"


def page(seed: int, variant: int, num: int, total: int) -> tuple[Image.Image, int]:
    img = P.background(seed, W, H, variant)
    top = Gazette().masthead(img, num, total, MOTTO)
    return img, top


def text(s: str, y: int, weight: str, size: int, min_size: int, maxh: int, x: int = X, w: int = SAFE.w,
         color=None, ls: float = 1.1, align: str = "left") -> TextLayout:
    kw = P.highlight("text")
    if color is not None:
        kw["color"] = color
    lay = layout_text(s, Box(x, y, w, maxh), weight=weight, max_size=size, min_size=min_size,
                      align=align, valign="top", line_spacing=ls, **kw)
    return lay.moved(dy=y - lay.top)


def kicker(d: ImageDraw.ImageDraw, s: str, x: int, y: int, anchor: str = "ls") -> None:
    d.text((x, y), s.upper(), font=font(STRONG, 30), fill=RED, anchor=anchor)


def rule(d: ImageDraw.ImageDraw, y: int, x0: int = X, x1: int = R, width: int = 2) -> None:
    d.line([(x0, y), (x1, y)], fill=INK, width=width)


def double_box(d: ImageDraw.ImageDraw, box: tuple[int, int, int, int], gap: int = 8) -> None:
    x0, y0, x1, y1 = box
    d.rectangle(box, outline=INK, width=3)
    d.rectangle([x0 + gap, y0 + gap, x1 - gap, y1 - gap], outline=INK, width=1)


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def markup(words) -> str:
    """Words of a layout back to text, **accents** kept."""
    return " ".join("".join(f"**{t}**" if acc else t for t, acc in w.runs) for w in words)


def cap_size(size: int, lines: int = 3) -> int:
    return int(size * 1.25 * (lines - 1) + size * 0.95)


def drop_cap(s: str, y: int, size: int = 58, lines: int = 3) -> tuple[str, list[TextLayout]]:
    """An article paragraph opening with a big initial: (the initial, [text beside it, text below])."""
    import re
    plain = s.lstrip()
    m = re.match(r"(\*\*)?(\w)", plain)
    cap = m.group(2) if m else plain[:1]
    rest = plain[m.end():] if m else plain[1:]
    if m and m.group(1):
        rest = "**" + rest
    l, _, r, _ = font(HEAD, cap_size(size, lines)).getbbox(cap)
    cap_w = r + 18
    beside = text(rest, y, BODY, size, size, 2000, x=X + cap_w, w=SAFE.w - cap_w, ls=1.25)
    first = [w for w in beside.words if w.line < lines]
    after = [w for w in beside.words if w.line >= lines]
    beside = text(markup(first), y, BODY, size, size, 2000, x=X + cap_w, w=SAFE.w - cap_w, ls=1.25)
    out = [beside]
    if after:
        below_y = y + int(size * 1.25 * lines)
        out.append(text(markup(after), below_y, BODY, size, size, 2000, ls=1.25))
    return cap, out


# ================================================================ checklist
def checklist_steps(data: dict, seed: int, window, chars) -> tuple[list[Step], list[float]]:
    signs = data["signs"]
    n = len(signs)
    steps, durs = [], []

    # ---- cover: the front page of the quiz
    base, top = page(seed, 0, 1, n + 2)
    d = ImageDraw.Draw(base)
    kicker(d, "Quiz", W // 2, top + 110, "ms")
    title = text(data["cover_title"], top + 150, HEAD, 140, 72, 560, ls=1.0, align="center")
    deck = text("Mark an X by every one that's **you**. Be honest.", title.top + title.height + 60, HEAD_I,
                52, 38, 160, x=X + 40, w=SAFE.w - 80, color=SOFT, align="center", ls=1.2)
    by = deck.top + deck.height + 60
    d.line([(W // 2 - 70, by), (W // 2 + 70, by)], fill=INK, width=3)
    w = window(chars(title, deck), 1.0, 2.4)
    steps.append(Step(base, [title, deck], type_start=0.2, type_window=w))
    durs.append(0.2 + w + 1.3)

    # ---- the ballot, one line at a time
    _, top = page(seed, 1, 2, n + 2)
    head = text(data["cover_title"], top + 112, HEAD, 50, 36, 120, ls=1.02)
    first = head.top + head.height + 32
    box_s, tx = 54, X + 90
    for size in range(60, 33, -2):
        rows, y = [], first + 34
        for sg in signs:
            lay = text(sg, y, BODY, size, size, 400, x=tx, w=R - tx, ls=1.15)
            rows.append(lay)
            y = lay.top + lay.height + 36
        if y <= LOW:
            break
    for i in range(n):
        base, top = page(seed, 1, i + 2, n + 2)
        d = ImageDraw.Draw(base)
        kicker(d, "The quiz", X, top + 90)
        base = head.draw(base)
        d = ImageDraw.Draw(base)
        rule(d, first, width=3)
        for k in range(i + 1):
            by = rows[k].top + 4
            d.rectangle([X, by, X + box_s, by + box_s], outline=INK, width=3)
            if k < n - 1:
                rule(d, rows[k].top + rows[k].height + 20, tx, R, 1)
        for k in range(i):
            base = rows[k].draw(base)
            base = pen.cross(base, X, rows[k].top + 4, box_s, 1.0, seed + k, INK, 0.13)
        w = window(chars(rows[i]), 0.8, 1.8)
        t_x = 0.15 + w + 0.15

        def overlay(img, t, i=i, t_x=t_x, rows=rows):
            return pen.cross(img, X, rows[i].top + 4, box_s, (t - t_x) / 0.3, seed + i, INK, 0.13)

        steps.append(Step(base, [rows[i]], overlay=overlay, sfx=[(t_x, "tick")], type_start=0.15, type_window=w))
        durs.append(t_x + 0.4 + (1.5 if i == n - 1 else 0.5))

    # ---- score: a sidebar box with dotted leaders
    base, top = page(seed, n + 1, n + 2, n + 2)
    d = ImageDraw.Draw(base)
    kicker(d, "Results", X, top + 90)
    q = text("How many X's did you **mark**?", top + 120, HEAD, 104, 60, 330, ls=1.0)
    a, b = max(1, round(n * 0.3)), max(2, round(n * 0.7))
    band = lambda lo, hi: f"{lo}" if lo == hi else f"{lo}–{hi}"    # noqa: E731
    bands = [(band(0, a), "Not you. Yet."), (band(a + 1, b), "Kinda you."), (band(b + 1, n), "Literally you.")]
    bx0, by0 = X, q.top + q.height + 70
    bx1, by1 = R, by0 + 120 + 3 * 110
    double_box(d, (bx0, by0, bx1, by1))
    d.text((W // 2, by0 + 72), "HOW DID YOU SCORE?", font=font(STRONG, 32), fill=INK, anchor="ms")
    rf, lf = font(HEAD, 64), font(HEAD_I, 46)
    cta = text("Write your number in the comments.", by1 + 70, HEAD_I, 56, 40, 140, color=RED, align="center")
    w = window(chars(q), 0.8, 1.6)
    t_rows = 0.2 + w + 0.1
    t_cta = t_rows + 3 * 0.35 + 0.3

    def score_overlay(img, t):
        d = ImageDraw.Draw(img)
        for k, (rng, lab) in enumerate(bands):
            if t < t_rows + k * 0.35:
                continue
            y = by0 + 120 + k * 110 + 60
            d.text((bx0 + 40, y), rng, font=rf, fill=RED, anchor="ls")
            lw = lf.getlength(lab)
            d.text((bx1 - 40, y), lab, font=lf, fill=INK, anchor="rs")
            x = bx0 + 60 + rf.getlength(rng)
            while x < bx1 - 60 - lw:                      # dotted leader
                d.ellipse([x - 2.5, y - 10, x + 2.5, y - 5], fill=INK)
                x += 16
        if t >= t_cta:
            img = cta.draw(img, [min(1.0, (t - t_cta) / 0.4)] * len(cta.words))
        return img

    steps.append(Step(base, [q], overlay=score_overlay,
                      sfx=[(t_rows + k * 0.35, "tick") for k in range(3)] + [(t_cta, "ding")],
                      type_start=0.2, type_window=w))
    durs.append(t_cta + 2.2)
    return steps, durs


# ================================================================ pick one
def classified(img: Image.Image, style: str, k: int, o: dict, box: tuple[int, int, int, int]) -> Image.Image:
    """A classified ad: a ruled box, the symbol small, the name in heavy caps, a reply line."""
    x0, y0, x1, y1 = box
    d = ImageDraw.Draw(img)
    d.rectangle(box, outline=INK, width=2)
    w, h = x1 - x0, y1 - y0
    reply = f"Reply to box {k + 1}"
    if w > h * 1.25:                                   # wide and short: symbol left, words right
        sym = int(min(h * 0.62, w * 0.3))
        img = flat_symbol(img, style, k, o, x0 + 24 + sym // 2, (y0 + y1) // 2, sym)
        tx = x0 + 48 + sym
        lab = layout_text(o["label"].upper(), Box(tx, y0 + 14, x1 - tx - 16, int(h * 0.55)), weight=HEAD,
                          max_size=46, min_size=24, align="left", valign="bottom", color=INK)
        img = lab.draw(img)
        ImageDraw.Draw(img).text((tx, y0 + int(h * 0.55) + 52), reply, font=font(HEAD_I, 30), fill=SOFT, anchor="ls")
        return img
    img = flat_symbol(img, style, k, o, x0 + w // 2, y0 + int(h * 0.34), int(min(w * 0.4, h * 0.4)))
    lab = layout_text(o["label"].upper(), Box(x0 + 16, y0 + int(h * 0.6), w - 32, int(h * 0.2)), weight=HEAD,
                      max_size=48, min_size=24, align="center", valign="center", color=INK)
    img = lab.draw(img)
    ImageDraw.Draw(img).text((x0 + w // 2, y1 - 24), reply, font=font(HEAD_I, 30), fill=SOFT, anchor="ms")
    return img


def ad_grid(n: int, top: int, bottom: int):
    gap = 22
    if n == 4:
        cw, ch = (SAFE.w - gap) // 2, (bottom - top - gap) // 2
        return [(X + (k % 2) * (cw + gap), top + (k // 2) * (ch + gap), X + (k % 2) * (cw + gap) + cw,
                 top + (k // 2) * (ch + gap) + ch) for k in range(4)]
    cw = (SAFE.w - gap * (n - 1)) // n
    return [(X + k * (cw + gap), top, X + k * (cw + gap) + cw, bottom) for k in range(n)]


def pick_steps(data: dict, seed: int, window, chars, timer_secs: int,
               reveal_secs: float) -> tuple[list[Step], list[float]]:
    opts, style = data["options"], data["style"]
    n = len(opts)
    steps, durs = [], []

    # ---- cover: the classifieds, a STOP PRESS countdown
    base, top = page(seed, 0, 1, n + 2)
    d = ImageDraw.Draw(base)
    kicker(d, "Classifieds", X, top + 90)
    title = text(data["cover_title"], top + 120, HEAD, 96, 56, 330, ls=1.0)
    stop_h = 120
    ads = ad_grid(n, title.top + title.height + 50, LOW - stop_h - 40)
    sx0, sy0, sx1, sy1 = X, LOW - stop_h, R, LOW
    w = window(chars(title), 1.0, 2.0)
    t_ads = 0.15 + w + 0.15
    stagger = 0.2
    t_timer = t_ads + n * stagger + 0.3

    def cover_overlay(img, t):
        for k, (box, o) in enumerate(zip(ads, opts)):
            if t >= t_ads + k * stagger:
                img = classified(img, style, k, o, box)
        if t >= t_ads + n * stagger:
            d = ImageDraw.Draw(img)
            double_box(d, (sx0, sy0, sx1, sy1), 7)
            d.text((sx0 + 34, sy0 + stop_h // 2 + 12), "STOP PRESS", font=font(STRONG, 34), fill=RED, anchor="ls")
            d.text((sx0 + 280, sy0 + stop_h // 2 + 12), "Pick one. Remember it.", font=font(HEAD_I, 40),
                   fill=INK, anchor="ls")
            secs = timer_secs if t < t_timer else max(1, math.ceil(timer_secs - (t - t_timer)))
            d.rectangle([sx1 - 110, sy0 + 18, sx1 - 18, sy1 - 18], fill=RED)
            d.text((sx1 - 64, sy0 + stop_h // 2 + 4), str(secs), font=font(HEAD, 70), fill=P.PAPER, anchor="mm")
        return img

    steps.append(Step(base, [title], overlay=cover_overlay,
                      sfx=[(t_ads + k * stagger, "tick") for k in range(n)] +
                          [(t_timer + i, "tick") for i in range(timer_secs)],
                      type_start=0.15, type_window=w))
    durs.append(t_timer + timer_secs + 0.2)

    # ---- each reveal: a short article with a drop cap
    for k, o in enumerate(opts):
        base, top = page(seed, k + 1, k + 2, n + 2)
        d = ImageDraw.Draw(base)
        kicker(d, "If you picked", X, top + 90)
        pic = 250
        box = (R - pic, top + 120, R, top + 120 + pic)
        double_box(d, box, 7)
        base = flat_symbol(base, style, k, o, (box[0] + box[2]) // 2, (box[1] + box[3]) // 2, int(pic * 0.55))
        lab = text(o["label"], top + 130, HEAD_I, 150, 80, pic, w=SAFE.w - pic - 30, ls=0.95)
        base = lab.draw(base)
        d = ImageDraw.Draw(base)
        y = max(box[3], lab.top + lab.height) + 50
        rule(d, y, width=3)
        cap, parts = drop_cap(o["trait"], y + 70)
        sz = parts[0].size
        d.text((X, y + 70 + int(sz * 1.25 * 2) + int(sz * 0.95)), cap, font=font(HEAD, cap_size(sz)),
               fill=RED, anchor="ls")
        w = window(chars(*parts), 1.2, 2.8)
        steps.append(Step(base, parts, sfx=[(0.0, "whoosh")], type_start=0.3, type_window=w))
        durs.append(0.3 + w + reveal_secs)

    # ---- ending
    base, top = page(seed, n + 1, n + 2, n + 2)
    d = ImageDraw.Draw(base)
    kicker(d, "Letters to the editor", X, top + 90)
    q = text("Which one did you **pick**?", top + 120, HEAD, 104, 60, 300, ls=1.0)
    cta = text("Reply in the comments.", LOW - 70, HEAD_I, 60, 44, 80, color=RED, align="center")
    for k, (box, o) in enumerate(zip(ad_grid(n, q.top + q.height + 50, cta.top - 50), opts)):
        base = classified(base, style, k, o, box)
    w = window(chars(q, cta), 0.8, 2.0)
    steps.append(Step(base, [q, cta], type_start=0.2, type_window=w))
    durs.append(0.2 + w + 2.0)
    return steps, durs
