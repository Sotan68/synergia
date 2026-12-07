"""Engine E in the Terminal look: a quiz run as a shell session.

Signs quiz: `$ ./signs --check` prints the signs one by one as `[x]` lines, an ASCII progress
bar fills under them, and `--score` prints the key as command output. Pick-one: a select menu
whose highlighted row runs down the options while `sleep 3` counts; each reveal is the output of
`--reveal A`, ending in `exit 0`. A block cursor blinks wherever the session waits for you.

Used by synergia/engines/identity.py when the theme's [quiz] style is "terminal".
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

from synergia.brand import paper as P
from synergia.brand.animate import Step
from synergia.brand.canvas import SAFE, Box
from synergia.brand.layouts import Terminal
from synergia.brand.typography import TextLayout, font, layout_text
from synergia.config import CFG
from synergia.engines.identity_swiss import symbol as flat_symbol

W, H = CFG.brand.width, CFG.brand.height
INK, SOFT, AMBER, BG = P.INK, P.SOFT, P.ACCENT, P.PAPER
HEAD, TEXT, STRONG = P.SERIF, P.TEXT_W, P.STRONG_W
WIN = Terminal.WIN
X, R = Terminal.X, Terminal.X + Terminal.WCOL
TOP = WIN.y + 140                            # the first prompt line
LOW = P.footer_baseline(Image.new("RGB", (W, H))) - 90   # above the tmux status bar
SPIN = "|/-\\"


def page(seed: int, variant: int, title: str, num: int, total: int) -> Image.Image:
    img = P.background(seed, W, H, variant)
    Terminal().window(img, title)
    P.footer(img, num, total)
    return img


def text(s: str, y: int, weight: str, size: int, min_size: int, maxh: int, x: int = X, w: int = R - X,
         color=None, ls: float = 1.2) -> TextLayout:
    kw = P.highlight("text")
    if color is not None:
        kw["color"] = color
    lay = layout_text(s, Box(x, y, w, maxh), weight=weight, max_size=size, min_size=min_size,
                      align="left", valign="top", line_spacing=ls, **kw)
    return lay.moved(dy=y - lay.top)


def say(d: ImageDraw.ImageDraw, s: str, y: int, color=SOFT, size: int = 38, x: int = X, weight: str = TEXT) -> float:
    """One line of plain terminal text; returns its right end."""
    f = font(weight, size)
    d.text((x, y), s, font=f, fill=tuple(color), anchor="ls")
    return x + f.getlength(s)


def cursor(img: Image.Image, x: float, y: int, t: float, size: int = 40) -> Image.Image:
    """A blinking block cursor whose baseline is y."""
    if int(t * 2.4) % 2 == 0:
        ImageDraw.Draw(img).rectangle([x + 6, y - size * 0.8, x + 6 + size * 0.55, y + size * 0.12], fill=INK)
    return img


def after(lay: TextLayout) -> int:
    return lay.top + lay.height


def bar(done: float, total: int, width: int = 20) -> str:
    k = round(width * done / max(1, total))
    return "[" + "#" * k + "-" * (width - k) + f"] {math.floor(done)}/{total}"


# ================================================================ checklist
def checklist_steps(data: dict, seed: int, window, chars) -> tuple[list[Step], list[float]]:
    signs = data["signs"]
    n = len(signs)
    steps, durs = [], []

    # ---- cover
    base = page(seed, 0, "signs.sh", 1, n + 2)
    d = ImageDraw.Draw(base)
    say(d, "$ ./signs --check", TOP)
    title = text(data["cover_title"], TOP + 50, HEAD, 92, 52, 560, ls=1.1)
    hint = text("**# answer honestly. count every one that's you.**", after(title) + 60, TEXT, 40, 32, 140, ls=1.3)
    cy = after(hint) + 90
    w = window(chars(title, hint), 1.0, 2.4)

    def cover_overlay(img, t, cy=cy):
        d = ImageDraw.Draw(img)
        x = say(d, "$ ", cy, INK, 44, weight=STRONG)
        return cursor(img, x, cy, t, 44)

    steps.append(Step(base, [title, hint], overlay=cover_overlay, type_start=0.2, type_window=w))
    durs.append(0.2 + w + 1.3)

    # ---- the signs, printed line by line
    pre = font(STRONG, 40).getlength("[x] ")
    first = TOP + 40
    for size in range(46, 29, -2):
        rows, y = [], first
        for sg in signs:
            lay = text(sg, y, TEXT, size, size, 400, x=int(X + pre * size / 40), w=int(R - X - pre * size / 40), ls=1.18)
            rows.append(lay)
            y = after(lay) + int(size * 0.75)
        if y <= LOW - 80:
            break
    bar_y = max(after(rows[-1]) + 90, LOW - 20)
    bar_y = min(bar_y, LOW)
    for i in range(n):
        base = page(seed, 1, "signs.sh", i + 2, n + 2)
        d = ImageDraw.Draw(base)
        say(d, "$ ./signs --check", TOP - 10, SOFT, 34)
        for k in range(i):
            say(d, "[x]", rows[k].top + rows[k].size, AMBER, rows[k].size, weight=STRONG)
            base = rows[k].draw(base)
            d = ImageDraw.Draw(base)
        w = window(chars(rows[i]), 0.8, 1.8)
        t_x = 0.15 + w + 0.1
        ry, rs = rows[i].top + rows[i].size, rows[i].size

        def overlay(img, t, i=i, t_x=t_x, ry=ry, rs=rs):
            d = ImageDraw.Draw(img)
            say(d, "[x]" if t >= t_x else "[ ]", ry, AMBER if t >= t_x else SOFT, rs, weight=STRONG)
            done = i + (1 if t >= t_x else 0)
            say(d, bar(done, n), bar_y, INK, 40, weight=STRONG)
            return img

        steps.append(Step(base, [rows[i]], overlay=overlay, sfx=[(t_x, "tick")], type_start=0.15, type_window=w))
        durs.append(t_x + 0.4 + (1.5 if i == n - 1 else 0.5))

    # ---- score: command output
    base = page(seed, n + 1, "signs.sh", n + 2, n + 2)
    d = ImageDraw.Draw(base)
    say(d, "$ ./signs --score", TOP)
    q = text("How many **[x]** did you get?", TOP + 50, HEAD, 88, 52, 330, ls=1.1)
    a, b = max(1, round(n * 0.3)), max(2, round(n * 0.7))
    band = lambda lo, hi: f"{lo}" if lo == hi else f"{lo}-{hi}"    # noqa: E731
    bands = [(band(0, a), "not you. yet."), (band(a + 1, b), "kinda you."), (band(b + 1, n), "literally you.")]
    y0 = after(q) + 110
    gap = 84
    cta_y = y0 + 3 * gap + 70
    w = window(chars(q), 0.8, 1.6)
    t_rows = 0.2 + w + 0.1
    t_cta = t_rows + 3 * 0.3 + 0.3

    def score_overlay(img, t):
        d = ImageDraw.Draw(img)
        for k, (rng, lab) in enumerate(bands):
            if t >= t_rows + k * 0.3:
                y = y0 + k * gap
                say(d, rng.ljust(5), y, AMBER, 52, weight=STRONG)
                say(d, lab, y, INK, 46, x=X + 230)
        if t >= t_cta:
            x = say(d, "> comment your number", cta_y, INK, 44, weight=STRONG)
            img = cursor(img, x, cta_y, t, 44)
        return img

    steps.append(Step(base, [q], overlay=score_overlay,
                      sfx=[(t_rows + k * 0.3, "tick") for k in range(3)] + [(t_cta, "ding")],
                      type_start=0.2, type_window=w))
    durs.append(t_cta + 2.2)
    return steps, durs


# ================================================================ pick one
def menu(img: Image.Image, style: str, opts: list[dict], y0: int, row: int, selected: int | None,
         shown: int | None = None) -> Image.Image:
    """A select menu: a symbol, the letter and the label per row; the selected row is inverted."""
    d = ImageDraw.Draw(img)
    f, fb = font(TEXT, 46), font(STRONG, 46)
    for k, o in enumerate(opts[:shown if shown is not None else len(opts)]):
        y = y0 + k * row
        sel = k == selected
        if sel:
            d.rectangle([X - 16, y, R + 16, y + row - 16], fill=INK)
        mid = y + (row - 16) // 2
        d.text((X, mid + 16), ">" if sel else " ", font=fb, fill=BG if sel else INK, anchor="ls")
        img = flat_symbol(img, style, k, o, X + 90, mid, (row - 16) * 0.62,
                          ink=BG if sel else INK, bg=INK if sel else BG)
        d = ImageDraw.Draw(img)
        d.text((X + 160, mid + 16), f"{'ABCD'[k]}  {o['label']}", font=fb if sel else f,
               fill=BG if sel else INK, anchor="ls")
    return img


def pick_steps(data: dict, seed: int, window, chars, timer_secs: int,
               reveal_secs: float) -> tuple[list[Step], list[float]]:
    opts, style = data["options"], data["style"]
    n = len(opts)
    steps, durs = [], []

    # ---- cover: the menu, a sleep countdown with a spinner
    base = page(seed, 0, "pick.sh", 1, n + 2)
    d = ImageDraw.Draw(base)
    say(d, "$ ./pick --door", TOP)
    title = text(data["cover_title"], TOP + 50, HEAD, 84, 50, 330, ls=1.1)
    m_y = after(title) + 60
    row = min(128 if n == 4 else 150, (LOW - 150 - m_y) // n)     # menu + the sleep lines fit
    t_y = m_y + n * row + 50
    w = window(chars(title), 1.0, 2.0)
    t_menu = 0.15 + w + 0.1
    stagger = 0.18
    t_timer = t_menu + n * stagger + 0.3

    def cover_overlay(img, t, m_y=m_y, t_y=t_y):
        shown = sum(1 for k in range(n) if t >= t_menu + k * stagger)
        if not shown:
            return img
        sel = None
        if t >= t_timer:                                       # the highlight runs down the menu
            sel = int((t - t_timer) / (timer_secs / (n * 2))) % n
        img = menu(img, style, opts, m_y, row, sel, shown)
        if t >= t_menu + n * stagger:
            d = ImageDraw.Draw(img)
            secs = timer_secs if t < t_timer else max(1, math.ceil(timer_secs - (t - t_timer)))
            spin = SPIN[int(t * 8) % 4]
            x = say(d, f"$ sleep {secs}  ", t_y, SOFT, 40)
            say(d, spin, t_y, AMBER, 40, x=int(x), weight=STRONG)
            say(d, "# pick one. remember it.", t_y + 64, AMBER, 38)
        return img

    steps.append(Step(base, [title], overlay=cover_overlay,
                      sfx=[(t_menu + k * stagger, "tick") for k in range(n)] +
                          [(t_timer + i, "tick") for i in range(timer_secs)],
                      type_start=0.15, type_window=w))
    durs.append(t_timer + timer_secs + 0.2)

    # ---- each reveal: the command's output
    for k, o in enumerate(opts):
        letter = "ABCD"[k]
        base = page(seed, k + 1, "pick.sh", k + 2, n + 2)
        d = ImageDraw.Draw(base)
        say(d, f"$ ./pick --reveal {letter}", TOP)
        pic = 220
        cx, cy = R - pic // 2, TOP + 60 + pic // 2
        d.rectangle([R - pic, TOP + 60, R, TOP + 60 + pic], outline=SOFT, width=2)
        base = flat_symbol(base, style, k, o, cx, cy, pic * 0.6)
        d = ImageDraw.Draw(base)
        say(d, f"{letter}:", TOP + 140, AMBER, 64, weight=STRONG)
        lab = text(o["label"], TOP + 170, HEAD, 92, 52, 200, w=R - X - pic - 30, ls=1.05)
        y = max(TOP + 60 + pic, after(lab)) + 70
        trait = text(o["trait"], y, TEXT, 50, 36, LOW - y - 140, ls=1.36)
        e_y = after(trait) + 90
        w = window(chars(lab, trait), 1.2, 2.8)
        t_end = 0.3 + w + 0.3

        def overlay(img, t, e_y=e_y, t_end=t_end):
            if t >= t_end:
                d = ImageDraw.Draw(img)
                say(d, "exit 0", e_y, SOFT, 38)
                x = say(d, "$ ", e_y + 66, INK, 44, weight=STRONG)
                img = cursor(img, x, e_y + 66, t, 44)
            return img

        steps.append(Step(base, [lab, trait], overlay=overlay, sfx=[(0.0, "whoosh")], type_start=0.3, type_window=w))
        durs.append(0.3 + w + reveal_secs)

    # ---- ending
    base = page(seed, n + 1, "pick.sh", n + 2, n + 2)
    d = ImageDraw.Draw(base)
    say(d, "$ ./pick --ask", TOP)
    q = text("Which one did you **pick**?", TOP + 50, HEAD, 88, 52, 300, ls=1.1)
    m_y = after(q) + 70
    base = menu(base, style, opts, m_y, row, None)
    c_y = m_y + n * row + 70
    w = window(chars(q), 0.8, 1.6)

    def end_overlay(img, t, c_y=c_y):
        d = ImageDraw.Draw(img)
        x = say(d, "> reply in the comments", c_y, INK, 44, weight=STRONG)
        return cursor(img, x, c_y, t, 44)

    steps.append(Step(base, [q], overlay=end_overlay, type_start=0.2, type_window=w))
    durs.append(0.2 + w + 2.0)
    return steps, durs
