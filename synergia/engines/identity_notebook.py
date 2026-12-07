"""Engine E in the Notebook look: a quiz someone wrote in their exercise book.

Signs are written on the ruled lines, numbered in red pen in the margin, and each one gets a swipe of
yellow highlighter ("that's me"). The score key is a sticky note. Pick-one options are sticky notes
taped to the page; the countdown is "3 2 1" crossed out in red pen.

Used by synergia/engines/identity.py when the theme's [quiz] style is "notebook".
"""
from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw

from synergia.brand import paper as P, pen
from synergia.brand.animate import Step
from synergia.brand.canvas import SAFE, Box
from synergia.brand.typography import TextLayout, font, layout_text
from synergia.config import CFG, hex_to_rgb
from synergia.engines.identity_editorial import paste_card

W, H = CFG.brand.width, CFG.brand.height
INK, SOFT, RED = P.INK, P.SOFT, P.ACCENT
MARKER = hex_to_rgb(getattr(CFG.layout, "marker", "#FFE45C"))
HAND, TEXT, TEXT_B = "hand", P.TEXT_W, P.STRONG_W
NOTES = [(255, 228, 92), (255, 168, 205), (160, 232, 196), (163, 205, 255)]   # sticky-note colours

RULE = 80                                  # the ruling of the A/B slides
LIST_RULE = 60                             # narrower ruling for the list of signs (more lines fit)
TOP = P.NB_TOP
X = P.NB_MARGIN + 36
COLW = SAFE.right - X
BOTTOM = SAFE.bottom - 120                 # last usable baseline (footer row below)


def ruled_background(seed: int, variant: int, rule: int = RULE) -> Image.Image:
    """Cream paper with blue rules every `rule` px and the red margin line."""
    img = P.background(seed, W, H, variant, kind="paper").convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for y in range(TOP, H - 120, rule):
        d.line([(0, y), (W, y)], fill=(120, 165, 225, 70), width=2)
    d.line([(P.NB_MARGIN, 0), (P.NB_MARGIN, H)], fill=(232, 96, 96, 120), width=3)
    for cy in (H * 0.22, H * 0.5, H * 0.78):              # punched holes
        d.ellipse([38, cy - 22, 82, cy + 22], fill=(0, 0, 0, 0), outline=(0, 0, 0, 40), width=2)
        d.ellipse([40, cy - 20, 80, cy + 20], fill=(222, 224, 232, 255))
    img.alpha_composite(layer)
    return img.convert("RGB")


def rule_y(k: int, rule: int = RULE) -> int:
    return TOP + k * rule


# ---------------------------------------------------------------- text on the rules
def ruled(text: str, weight: str, size: int, min_size: int, where: str = "text", width: int = COLW,
          rules_per_line: int = 1, x: int = X, color=None, maxh: int = 1200, rule: int = RULE) -> TextLayout:
    """Text whose lines are a whole number of rules apart (move it with on_rule)."""
    kw = P.highlight(where)
    if color is not None:
        kw["color"] = color
    lay = None
    for s in range(size, min_size - 1, -2):
        lay = layout_text(text, Box(x, 0, width, maxh), weight=weight, max_size=s, min_size=s,
                          valign="top", line_spacing=rule * rules_per_line / s, **kw)
        if lay.height <= maxh:
            break
    return lay


def on_rule(lay: TextLayout, k: int, rule: int = RULE) -> TextLayout:
    """Move a block so its first baseline sits on rule k (a few px above it, like handwriting)."""
    first = min(w.y for w in lay.words) if lay.words else lay.top
    return lay.moved(dy=rule_y(k, rule) - 6 - first)


def n_lines(lay: TextLayout) -> int:
    return max((w.line for w in lay.words), default=0) + 1


def line_spans(lay: TextLayout) -> list[tuple[int, int, int]]:
    """(x0, x1, baseline) of each line of a layout."""
    out = []
    for ln in range(n_lines(lay)):
        ws = [w for w in lay.words if w.line == ln]
        x0 = min(w.x for w in ws)
        x1 = max(w.x + lay._word_len(w) for w in ws)
        out.append((int(x0), int(x1), ws[0].y))
    return out


def highlight_lines(img: Image.Image, lay: TextLayout, progress: float, seed: int) -> Image.Image:
    """Highlighter over each line of lay, one after the other as progress goes 0 -> 1, text on top."""
    spans = line_spans(lay)
    total = sum(x1 - x0 for x0, x1, _ in spans) or 1
    done = 0
    for k, (x0, x1, base) in enumerate(spans):
        share = (x1 - x0) / total
        p = (progress - done) / share if share else 1
        done += share
        if p <= 0:
            break
        img = pen.swipe(img, x0 - 10, x1 + 12, base - int(lay.size * 0.78), base + int(lay.size * 0.2),
                        min(1.0, p), seed + k, MARKER, alpha=200)
    return lay.draw(img)


# ---------------------------------------------------------------- sticky notes
def note_tile(w: int, h: int, color, inside, tape: bool = True) -> Image.Image:
    """A sticky note (RGBA, slight shadow, curled bottom edge, a strip of tape on top)."""
    m = 40
    tile = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.polygon([(m + 6, m + 10), (m + w + 6, m + 10), (m + w + 4, m + h + 12), (m + 10, m + h + 8)],
              fill=(60, 50, 20, 45))                                     # shadow
    d.rectangle([m, m, m + w, m + h], fill=tuple(color) + (255,))
    d.polygon([(m, m + h - 26), (m + w, m + h - 18), (m + w, m + h), (m, m + h)],
              fill=tuple(int(c * 0.93) for c in color) + (255,))          # curled bottom edge
    if tape:
        tw = min(150, w // 2)
        d.polygon([(m + w // 2 - tw // 2, m - 18), (m + w // 2 + tw // 2, m - 24),
                   (m + w // 2 + tw // 2 + 4, m + 20), (m + w // 2 - tw // 2 + 2, m + 26)],
                  fill=(255, 255, 255, 140))
    return inside(tile, m, m, w, h)


def option_note(style: str, i: int, opt: dict, w: int, h: int, label_size: int = 46) -> Image.Image:
    color = NOTES[i % len(NOTES)]

    def inside(tile, x, y, cw, ch):
        lab_h = int(ch * 0.28)
        sym = int(min(cw * 0.55, (ch - lab_h - 40) * 0.78))
        cy = y + 20 + (ch - lab_h - 20) // 2
        if style == "numbers":
            ImageDraw.Draw(tile).text((x + cw // 2, cy + 6), str(i + 1), font=font(HAND, int(sym * 1.05)),
                                      fill=INK, anchor="mm")
        else:
            from synergia.engines.identity import draw_symbol
            tile = draw_symbol(tile, style, i, opt, x + cw // 2, cy, sym)
        lab = layout_text(opt["label"], Box(x + 14, y + ch - lab_h - 10, cw - 28, lab_h), weight=HAND,
                          max_size=label_size, min_size=24, align="center", valign="center", color=INK)
        for k in range(len(lab.words)):
            spr, wx, wy = lab.sprite(k)
            tile.alpha_composite(spr, (wx, wy))
        return tile

    return note_tile(w, h, color, inside)


def key_note(lines: list[str], w: int) -> Image.Image:
    """The score key on a yellow note, in handwriting."""
    f = font(HAND, 50)
    h = 90 + 78 * len(lines)

    def inside(tile, x, y, cw, ch):
        d = ImageDraw.Draw(tile)
        for k, s in enumerate(lines):
            d.text((x + 40, y + 96 + 78 * k), s, font=f, fill=INK, anchor="ls")
        return tile

    return note_tile(w, h, NOTES[0], inside)


# ================================================================ checklist
def checklist_steps(data: dict, seed: int, window, chars) -> tuple[list[Step], list[float]]:
    signs = data["signs"]
    n = len(signs)
    steps, durs = [], []
    rng = random.Random(seed)

    # ---- cover: the title written on the page, a note to the reader
    base = ruled_background(seed, 0)
    P.footer(base, 1, n + 2)
    title = on_rule(ruled(data["cover_title"], HAND, 104, 64, "headline", rules_per_line=2), 3)
    k = 3 + 2 * n_lines(title)
    sub = on_rule(ruled("Grab a highlighter. Mark every one that sounds like **you**.", TEXT, 50, 40), k)
    note = on_rule(ruled("be honest :)", HAND, 70, 50, color=RED), k + n_lines(sub) + 1)
    w = window(chars(title, sub, note), 1.2, 2.6)
    steps.append(Step(base, [title, sub, note], type_start=0.2, type_window=w))
    durs.append(0.2 + w + 1.4)

    # ---- the list
    LR = LIST_RULE
    head = on_rule(ruled(data["cover_title"], HAND, 52, 40, "headline", rule=LR), 0, LR)
    first = n_lines(head) + 1
    avail = (BOTTOM - rule_y(first, LR)) // LR + 1
    for size in range(46, 31, -2):
        rows = [ruled(sg, TEXT, size, size, rule=LR) for sg in signs]
        if sum(n_lines(r) for r in rows) <= avail:
            break
    placed, k = [], first
    for r in rows:
        placed.append(on_rule(r, k, LR))
        k += n_lines(r)
    rows = placed

    sheet = ruled_background(seed, 1, LR)
    sheet = head.draw(sheet)
    num_f = font(HAND, 56)

    def number(img, i):
        ImageDraw.Draw(img).text((P.NB_MARGIN - 22, line_spans(rows[i])[0][2]), f"{i + 1}.", font=num_f,
                                 fill=RED, anchor="rs")
        return img

    for i in range(n):
        base = sheet.copy()
        P.footer(base, i + 2, n + 2)
        for j in range(i):
            base = highlight_lines(base, rows[j], 1.0, seed + j)
            base = number(base, j)
        base = number(base, i)
        w = window(chars(rows[i]), 0.8, 1.7)
        start = 0.15
        hl = start + w + 0.15

        def overlay(img, t, i=i, hl=hl):
            if t < hl:
                return img
            return highlight_lines(img, rows[i], min(1.0, (t - hl) / 0.35), seed + i)

        steps.append(Step(base, [rows[i]], overlay=overlay, sfx=[(hl, "whoosh")],
                          type_start=start, type_window=w))
        durs.append(hl + 0.4 + (1.6 if i == n - 1 else 0.5))

    # ---- score: a sticky note with the key
    base = ruled_background(seed, 2)
    P.footer(base, n + 2, n + 2)
    q = on_rule(ruled("How many did you **highlight**?", HAND, 104, 64, "headline", rules_per_line=2), 2)
    a, b = max(1, round(n * 0.3)), max(2, round(n * 0.7))
    band = lambda lo, hi: f"{lo}" if lo == hi else f"{lo}-{hi}"    # noqa: E731
    lines = [f"{band(0, a)} :  nope, not you", f"{band(a + 1, b)} :  kinda you",
             f"{band(b + 1, n)} :  literally you"]
    note = key_note(lines, 640)
    note_y = rule_y(2 + 2 * n_lines(q))
    rgba = base.convert("RGBA")
    paste_card(rgba, note, X + 330, note_y + note.height // 2 - 40, -2.5)
    base = rgba.convert("RGB")
    cta_k = (note_y + note.height - 40 - TOP) // RULE + 2
    cta = on_rule(ruled("comment your number", HAND, 64, 48, color=RED), cta_k)
    w = window(chars(q, cta), 1.0, 2.2)
    arrow_t = 0.2 + w + 0.2
    cx = X + cta.width + 20

    def score_overlay(img, t):
        if t < arrow_t:
            return img
        return pen.arrow(img, cx, cta.top + 10, 70, min(1.0, (t - arrow_t) / 0.4), seed, RED)

    steps.append(Step(base, [q, cta], overlay=score_overlay, type_start=0.2, type_window=w))
    durs.append(arrow_t + 0.4 + 1.8)
    return steps, durs


# ================================================================ pick one
def _note_grid(n: int, top: int, bottom: int):
    """Centres, width and height of n sticky notes between y=top and y=bottom."""
    room = bottom - top
    if n == 4:
        gap = 56
        cw = (SAFE.right - X - gap) // 2
        ch = min(330, (room - gap) // 2)
        xs = [X + cw // 2, X + cw + gap + cw // 2]
        return [(xs[k % 2], top + ch // 2 + (k // 2) * (ch + gap)) for k in range(4)], cw, ch
    gap = 34
    cw = (SAFE.right - X - 2 * gap) // 3
    ch = min(400, room - 30)
    return [(X + cw // 2 + k * (cw + gap), top + ch // 2 + (30 if k == 1 else 0)) for k in range(3)], cw, ch


ANGLES = (-4.0, 3.0, 2.0, -3.0)


def pick_steps(data: dict, seed: int, window, chars, timer_secs: int,
               reveal_secs: float) -> tuple[list[Step], list[float]]:
    opts, style = data["options"], data["style"]
    n = len(opts)
    steps, durs = [], []

    # ---- cover
    base = ruled_background(seed, 0)
    P.footer(base, 1, n + 2)
    title = on_rule(ruled(data["cover_title"], HAND, 84, 60, "headline", rules_per_line=1), 1)
    prompt_k = (BOTTOM - TOP) // RULE - 1
    prompt = on_rule(ruled("pick one & remember it", HAND, 64, 48, color=RED), prompt_k)
    top = title.top + title.height + 70
    cells, cw, ch = _note_grid(n, top, prompt.top - 40)
    notes = [option_note(style, k, o, cw, ch, 48 if n == 4 else 40) for k, o in enumerate(opts)]
    w = window(chars(title), 1.0, 2.0)
    t_notes = 0.15 + w + 0.3
    stagger = 0.24
    t_prompt = t_notes + n * stagger + 0.2
    t_timer = t_prompt + 0.4
    digits = [str(s) for s in range(timer_secs, 0, -1)]
    dig_f = font(HAND, 72)
    dig_base = rule_y(prompt_k + 1) - 6
    dig_x = [X + 4 + 76 * k for k in range(len(digits))]

    def cover_overlay(img, t):
        im = img.convert("RGBA")
        for k, ((cx, cy), tile) in enumerate(zip(cells, notes)):
            a = max(0.0, min(1.0, (t - t_notes - k * stagger) / 0.16))
            if a > 0:
                paste_card(im, tile, cx, cy - int((1 - a) * 24), ANGLES[k], a)
        if t >= t_prompt:
            im = prompt.draw(im, [min(1.0, (t - t_prompt) / 0.25)] * len(prompt.words)).convert("RGBA")
        if t >= t_timer:
            d = ImageDraw.Draw(im)
            for k, s in enumerate(digits):
                d.text((dig_x[k], dig_base), s, font=dig_f, fill=INK, anchor="ls")
            for k in range(len(digits)):
                p = (t - t_timer - k - 0.6) / 0.25            # each digit is struck as its second ends
                if p > 0:
                    im = pen.strike(im, dig_x[k] - 8, dig_x[k] + 42, dig_base - 26, min(1.0, p),
                                    seed + k, RED, 6)
        return im.convert("RGB")

    steps.append(Step(base, [title], overlay=cover_overlay,
                      sfx=[(t_notes + k * stagger, "pop") for k in range(n)] +
                          [(t_timer + i, "tick") for i in range(timer_secs)],
                      type_start=0.15, type_window=w))
    durs.append(t_timer + timer_secs + 0.2)

    # ---- one reveal per option: its note, its name circled in red, the trait on the lines
    for k, o in enumerate(opts):
        base = ruled_background(seed, k + 1)
        P.footer(base, k + 2, n + 2)
        tile = option_note(style, k, o, 330, 330, 46)
        rgba = base.convert("RGBA")
        paste_card(rgba, tile, X + 180, rule_y(0) + 170, ANGLES[k % 4] * 1.2)
        base = rgba.convert("RGB")
        lab = on_rule(ruled(o["label"], HAND, 110, 64, rules_per_line=2), 7)
        trait_k = 7 + 2 * n_lines(lab)
        trait = on_rule(ruled(o["trait"], TEXT, 56, 40, "text"), trait_k)
        base = lab.draw(base)
        x0, x1, bl = line_spans(lab)[0]
        loop_t = 0.15
        w = window(chars(trait), 1.2, 2.8)

        def reveal_overlay(img, t, x0=x0, x1=x1, bl=bl, size=lab.size, k=k):
            if t < loop_t:
                return img
            return pen.loop(img, (x0 + x1) // 2, bl - int(size * 0.32), (x1 - x0) // 2 + 34,
                            int(size * 0.5), min(1.0, (t - loop_t) / 0.4), seed + k, RED, 5)

        steps.append(Step(base, [trait], overlay=reveal_overlay, sfx=[(0.0, "whoosh")],
                          type_start=0.55, type_window=w))
        durs.append(0.55 + w + reveal_secs)

    # ---- ending
    base = ruled_background(seed, n + 1)
    P.footer(base, n + 2, n + 2)
    q = on_rule(ruled("Which one did you **pick**?", HAND, 88, 60, "headline"), 1)
    cta = on_rule(ruled("tell me in the comments", HAND, 64, 48, color=RED), (BOTTOM - TOP) // RULE)
    top = rule_y(1 + n_lines(q)) + 40
    room = cta.top - 60 - top
    # the notes stuck on the page in a loose, overlapping cluster
    if n == 4:
        side = min(250, int(room / 2.2))
        spots = [(0.25, 0.0), (0.72, 0.1), (0.3, 1.12), (0.76, 1.2)]
    else:
        side = min(230, int(room * 0.9))
        spots = [(0.17, 0.05), (0.5, -0.06), (0.83, 0.08)]
    rgba = base.convert("RGBA")
    for k, ((u, v), o) in enumerate(zip(spots, opts)):
        paste_card(rgba, option_note(style, k, o, side, side, 40), X + int(u * COLW), top + side // 2 + int(v * side),
                   ANGLES[k % 4])
    base = rgba.convert("RGB")
    w = window(chars(q, cta), 1.0, 2.2)
    arrow_t = 0.2 + w + 0.2
    cx = X + cta.width + 20

    def end_overlay(img, t):
        if t < arrow_t:
            return img
        return pen.arrow(img, cx, cta.top + 10, 70, min(1.0, (t - arrow_t) / 0.4), seed, RED)

    steps.append(Step(base, [q, cta], overlay=end_overlay, type_start=0.2, type_window=w))
    durs.append(arrow_t + 0.4 + 1.8)
    return steps, durs
