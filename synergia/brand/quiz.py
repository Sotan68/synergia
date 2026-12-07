"""The look of Engines D and E ("test sheet" slides), framed differently by every theme.

`[quiz] style` picks the frame: the background plus the header and footer around the content.
The content itself (games, checklists, pick-one cards) always sits in the same column (INNER),
so every frame works with every game. Each theme has its own frame, echoing its Engine A/B design:
- "editorial" (Synergia)  textured paper, a big serif italic round number and a serif label
- "notebook"  (Notebook)  graph paper with a red margin, the label in highlighter, a circled number
- "poster"    (Cobalt)    blue blocks top and bottom (header and footer on them), light sheet between
- "cinematic" (Midnight)  a thin gold frame and a gold kicker, like film titles
- "cards"     (Sunset)    a warm floating card with a coral sticker on its top edge
- "swiss"     (Minimal)   a red bar, a bold label over a black rule and a big round number
- "gazette"   (Gazette)   a newspaper masthead with the brand name and a red kicker
- "terminal"  (Terminal)  scanlines, a `$ command --round 02` prompt and a dashed rule
- "pop"       (Pop)       halftone dots, the label on a tilted black sticker and a pink number badge
Older names still work: "sheet" (white card on the theme's paper), "grid", "cobalt", "plain".

Text is always navy on a light surface, one font family per slide ([fonts] quiz_*), and
**highlighted** words only change colour. The header ("02  Odd one out" over a hairline) and the
footer page count ("02 / 04") follow Engine A.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from synergia.brand import paper
from synergia.brand.canvas import BODY, CENTRE, Box, safe_for
from synergia.brand.elements import footer_name, logo
from synergia.brand.typography import font
from synergia.config import CFG, hex_to_rgb

K = CFG.quiz
STYLE = getattr(K, "style", "sheet")
FRAMES = ("editorial", "notebook", "poster", "cinematic", "cards", "swiss", "gazette", "terminal", "pop")
BG = hex_to_rgb(K.surface)            # the card / sheet colour (also the tick inside checkboxes)
TEXT = hex_to_rgb(K.text)
MUTED = hex_to_rgb(K.muted)
ACCENT = hex_to_rgb(K.accent)
ACCENT2 = hex_to_rgb(K.accent2)
LINE = TEXT + (36,)
SURFACE_DARK = sum(BG) < 3 * 110          # a dark card (e.g. the Midnight theme)                   # hairlines

# Font roles (keys of [fonts] in config.toml): one family, four weights.
HEAVY, BOLD, SEMI, MED = "quiz_heavy", "quiz_bold", "quiz_semibold", "quiz_medium"

# The white card ("sheet" / "cobalt"): symmetric on screen and entirely inside the safe zone, so
# the app's buttons on the right (like, comment, share) never sit on it. INNER is the content
# column inside the card.
CARD = Box(CENTRE.x, BODY.y - 30, CENTRE.w, BODY.h + 50)
INNER = Box(CARD.x + 40, BODY.y, CARD.w - 80, BODY.h)
HEADER_Y = BODY.y + 52                # baseline of the header row
CONTENT_TOP = HEADER_Y + 60           # first free y under the header rule
AREA = Box(INNER.x, CONTENT_TOP, INNER.w, INNER.bottom - CONTENT_TOP)   # content under the header


def _lc(key: str, default: str) -> tuple[int, int, int]:
    """A colour from the theme's [layout] section."""
    return hex_to_rgb(getattr(CFG.layout, key, default))


POSTER_TOP = HEADER_Y + 16            # the poster frame's blue block ends here (header sits on it)
POSTER_BOTTOM = INNER.bottom + 30     # ... and the bottom block starts here (footer sits on it)
FRAME = (60, 190, CFG.brand.width - 60, BODY.bottom + 130)   # cinematic: the thin gold frame


# ---------------------------------------------------------------- backgrounds
def _card(img: Image.Image) -> Image.Image:
    """White rounded card with a soft shadow and a thin navy edge."""
    w, h = img.size
    c = CARD
    shadow = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shadow).rounded_rectangle([c.x, c.y + 18, c.right, c.bottom + 18], radius=46,
                                             fill=70 if STYLE == "cobalt" else 38)
    shadow = shadow.filter(ImageFilter.GaussianBlur(28))
    out = img.convert("RGBA")
    out.alpha_composite(Image.merge("RGBA", (*[Image.new("L", (w, h), v) for v in (10, 12, 50)],
                                             shadow)))
    d = ImageDraw.Draw(out, "RGBA")
    edge = TEXT + ((60,) if SURFACE_DARK else (255,))     # crisp navy edge; soft on dark cards
    d.rounded_rectangle([c.x, c.y, c.right, c.bottom], radius=46, fill=BG + (255,),
                        outline=edge, width=2)
    return out.convert("RGB")


def _cobalt(seed: int, w: int, h: int, variant: int) -> Image.Image:
    rng = np.random.default_rng(seed * 104729 + variant)
    top, bot = np.array(hex_to_rgb(K.cobalt), np.float32), np.array(hex_to_rgb(K.cobalt2), np.float32)
    k = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    img = np.broadcast_to(top + (bot - top) * k, (h, w, 3)).copy()
    img += rng.normal(0, 255 * 0.014, (h, w)).astype(np.float32)[..., None]
    return _card(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB"))


def _gradient_rows(d: ImageDraw.ImageDraw, w: int, y0: int, y1: int, a, b) -> None:
    for y in range(y0, y1):
        k = (y - y0) / max(1, y1 - y0)
        d.line([(0, y), (w, y)], fill=tuple(int(p + (q - p) * k) for p, q in zip(a, b)))


def _floating_card(img: Image.Image) -> Image.Image:
    """Sunset: a warm white card, rounder, with a soft peach shadow and no outline."""
    w, h = img.size
    c = CARD
    shadow = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shadow).rounded_rectangle([c.x, c.y + 24, c.right, c.bottom + 24], radius=60, fill=46)
    shadow = shadow.filter(ImageFilter.GaussianBlur(34))
    out = img.convert("RGBA")
    out.alpha_composite(Image.merge("RGBA", (*[Image.new("L", (w, h), v) for v in (120, 50, 20)], shadow)))
    ImageDraw.Draw(out).rounded_rectangle([c.x, c.y, c.right, c.bottom], radius=60, fill=BG + (255,))
    return out.convert("RGB")


def _frame_background(seed: int, w: int, h: int, variant: int) -> Image.Image | None:
    """The background of the per-theme frames (None for the older styles)."""
    if STYLE not in FRAMES:
        return None
    img = paper.background(seed, w, h, variant)          # the theme's own surface
    d = ImageDraw.Draw(img, "RGBA")
    if STYLE == "notebook":                 # graph paper with a red margin line
        img = paper.background(seed, w, h, variant, kind="grid")
        d = ImageDraw.Draw(img, "RGBA")
        x = INNER.x - 44
        d.line([(x, 0), (x, h)], fill=(226, 80, 80, 170), width=3)
    elif STYLE == "poster":                 # a riso-printed orange sun rising off the top corner
        from synergia.brand import riso
        img = riso.ink(img, lambda dd, s: riso.circle(dd, s, w - 40, INNER.y - 40, 230),
                       _lc("orange", "#E8622C"), seed + variant)
    elif STYLE == "cinematic":              # the gold Art Deco frame
        from synergia.brand import deco
        img = deco.frame(img, ACCENT)
    elif STYLE == "cards":
        img = _floating_card(img)
    return img


@lru_cache(maxsize=16)
def _background(seed: int, w: int, h: int, variant: int) -> Image.Image:
    framed = _frame_background(seed, w, h, variant)
    if framed is not None:
        return framed
    if STYLE == "grid":                     # graph paper, no card
        return paper.background(seed, w, h, variant, kind="grid")
    if STYLE == "cobalt":                   # coloured background + card
        return _cobalt(seed, w, h, variant)
    if STYLE == "plain":                    # the theme's background, no card
        return paper.background(seed, w, h, variant)
    return _card(paper.background(seed, w, h, variant))   # "sheet": card on the theme's background


def background(seed: int, width: int | None = None, height: int | None = None,
               variant: int = 0) -> Image.Image:
    return _background(seed, width or CFG.brand.width, height or CFG.brand.height, variant).copy()


# ---------------------------------------------------------------- chrome
def _sticker(img: Image.Image, s: str, x: int, cy: int, bg, fg, angle: float, size: int = 38) -> int:
    """Pop: a tilted pill with a thick black outline and a hard shadow, left edge at x. Returns its width."""
    f = font(BOLD, size)
    w, h = int(f.getlength(s)) + 64, int(size * 1.85)
    tile = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
    t = ImageDraw.Draw(tile)
    t.rounded_rectangle([10, 10, w + 10, h + 10], h // 2, fill=TEXT + (255,))
    t.rounded_rectangle([2, 2, w + 2, h + 2], h // 2, fill=tuple(bg) + (255,), outline=TEXT + (255,), width=5)
    t.text((w / 2 + 2, h / 2 + 4), s, font=f, fill=tuple(fg) + (255,), anchor="mm")
    tile = tile.rotate(angle, resample=Image.BICUBIC, expand=True)
    img.paste(tile, (x, cy - tile.height // 2), tile)
    return tile.width


def _frame_header(img: Image.Image, label: str, num: int | None, right: str | None) -> None:
    """The header of the per-theme frames."""
    d = ImageDraw.Draw(img, "RGBA")
    x0, x1, y = INNER.x, INNER.right, HEADER_Y
    note = font(MED, 30)

    if STYLE == "editorial":                # serif italic number, serif label, hairline
        x = x0
        if num is not None:
            f = font(paper.SERIF_I, 92)
            d.text((x, y + 6), f"{num:02d}", font=f, fill=ACCENT2, anchor="ls")
            x += f.getlength(f"{num:02d}") + 22
        d.text((x, y), label, font=font(paper.SERIF, 52), fill=TEXT, anchor="ls")
        if right:
            d.text((x1, y), right, font=note, fill=MUTED, anchor="rs")
        d.line([(x0, y + 28), (x1, y + 28)], fill=TEXT + (70,), width=1)

    elif STYLE == "notebook":               # highlighter behind the label, a circled number
        x = x0
        if num is not None:
            r, cx, cy = 30, x0 + 30, y - 12
            for k, dx in ((3, 0), (2, 3)):          # two slightly offset strokes: drawn by hand
                d.ellipse([cx - r - dx, cy - r + dx, cx + r + dx, cy + r - dx], outline=ACCENT + (230,), width=k)
            d.text((cx, cy + 2), str(num), font=font(BOLD, 34), fill=ACCENT, anchor="mm")
            x += 2 * r + 24
        f = font(SEMI, 38)
        tw = f.getlength(label)
        d.polygon([(x - 10, y - 30), (x + tw + 14, y - 34), (x + tw + 10, y + 10), (x - 12, y + 12)],
                  fill=(255, 226, 92, 190))
        d.text((x, y), label, font=f, fill=TEXT, anchor="ls")
        if right:
            d.text((x1, y), right, font=note, fill=MUTED, anchor="rs")

    elif STYLE == "poster":                 # a big orange number, the label in cobalt caps
        on, soft = TEXT, MUTED
        x = x0
        if num is not None:
            f = font(HEAVY, 88)
            d.text((x - 4, y + 10), f"{num:02d}", font=f, fill=ACCENT, anchor="ls")
            x += f.getlength(f"{num:02d}") + 22
        d.text((x, y), label, font=font(BOLD, 44), fill=on, anchor="ls")
        if right:
            d.text((x1, y), right, font=note, fill=soft, anchor="rs")

    elif STYLE == "cinematic":              # gold dash + kicker, the round number on the right
        d.line([(x0, y - 12), (x0 + 64, y - 12)], fill=ACCENT, width=3)
        d.text((x0 + 84, y), label.upper(), font=font(SEMI, 30), fill=ACCENT, anchor="ls")
        tail = f"{num:02d}" if num is not None else right
        if tail:
            d.text((x1, y), tail, font=font(SEMI, 30), fill=MUTED, anchor="rs")

    elif STYLE == "cards":                  # a coral sticker on the card's top edge
        s = f"{num:02d}  ·  {label}" if num is not None else label
        f = font(BOLD, 36)
        w = f.getlength(s)
        cx, cy = img.width // 2, CARD.y
        d.rounded_rectangle([cx - w / 2 - 38, cy - 36, cx + w / 2 + 38, cy + 36], radius=36,
                            fill=_lc("sticker", "#E4572E"))
        d.text((cx, cy + 2), s, font=f, fill=(255, 255, 255), anchor="mm")
        if right:
            d.text((cx, cy + 76), right, font=note, fill=MUTED, anchor="ms")

    elif STYLE == "swiss":                  # red bar, bold label over a black rule, big number
        d.rectangle([x0, y - 84, x0 + 150, y - 66], fill=ACCENT)
        d.text((x0, y), label, font=font(BOLD, 42), fill=TEXT, anchor="ls")
        if num is not None:
            d.text((x1, y + 4), f"{num:02d}", font=font(HEAVY, 92), fill=ACCENT, anchor="rs")
        elif right:
            d.text((x1, y), right, font=note, fill=MUTED, anchor="rs")
        d.rectangle([x0, y + 24, x1, y + 28], fill=TEXT)

    elif STYLE == "gazette":                # masthead: rules, the brand name, a red kicker
        name, size = footer_name(), 60
        while size > 36 and font(paper.SERIF, size).getlength(name) > INNER.w:
            size -= 4
        d.rectangle([x0, y - 112, x1, y - 106], fill=TEXT)
        d.text(((x0 + x1) // 2, y - 52), name, font=font(paper.SERIF, size), fill=TEXT, anchor="ms")
        d.line([(x0, y - 34), (x1, y - 34)], fill=TEXT, width=2)
        d.line([(x0, y - 27), (x1, y - 27)], fill=TEXT, width=1)
        d.text((x0, y + 8), label.upper(), font=font(BOLD, 28), fill=ACCENT, anchor="ls")
        tail = f"No. {num:02d}" if num is not None else (right or "")
        if tail:
            d.text((x1, y + 8), tail, font=font(MED, 28), fill=MUTED, anchor="rs")
        d.line([(x0, y + 24), (x1, y + 24)], fill=TEXT + (90,), width=1)

    elif STYLE == "terminal":               # a prompt line, a comment, a dashed rule
        slug = "_".join(label.lower().split())
        cmd = f"$ {slug}" + (f" --round {num:02d}" if num is not None else "")
        d.text((x0, y), cmd, font=font(SEMI, 32), fill=TEXT, anchor="ls")
        if right:
            d.text((x1, y), f"# {right.lower()}", font=font(MED, 28), fill=ACCENT, anchor="rs")
        for x in range(x0, x1, 22):
            d.line([(x, y + 26), (min(x + 12, x1), y + 26)], fill=MUTED + (200,), width=2)

    elif STYLE == "pop":                    # the label on a tilted black sticker, a pink badge
        x = x0
        if num is not None:
            x += _sticker(img, f"{num:02d}", x, y - 12, ACCENT, (255, 255, 255), 6) + 8
        _sticker(img, label, x, y - 12, TEXT, paper.PAPER, -3)
        if right:
            d.text((x1, y), right, font=note, fill=TEXT, anchor="rs")


def header(img: Image.Image, label: str, num: int | None = None, right: str | None = None) -> None:
    """'02  Odd one out' (or just a label) and an optional right-hand note, over a hairline."""
    if STYLE in FRAMES:
        _frame_header(img, label, num, right)
        return
    d = ImageDraw.Draw(img, "RGBA")
    x0, x1, y = INNER.x, INNER.right, HEADER_Y
    f = font(SEMI, 34)
    x = x0
    if num is not None:
        d.text((x, y), f"{num:02d}", font=f, fill=ACCENT2, anchor="ls")
        x += f.getlength("00") + 22
    d.text((x, y), label, font=f, fill=TEXT, anchor="ls")
    if right:
        d.text((x1, y), right, font=font(MED, 32), fill=MUTED, anchor="rs")
    d.line([(x0, y + 28), (x1, y + 28)], fill=LINE, width=2)


def footer(img: Image.Image, page: int | None = None, total: int | None = None) -> None:
    """Logo mark + "Synergia" on the left, "02 / 06" on the right, under the card."""
    from synergia.brand import chrome
    if chrome.custom():                     # the theme signs its slides its own way
        chrome.mark(img, page, total)
        return
    base = safe_for(img.height).bottom - 4
    if STYLE == "cobalt":                   # under the card, on the blue
        col, soft = (255, 255, 255), (214, 220, 255)
    elif STYLE == "poster":                 # on the bottom blue block
        col, soft = _lc("on_block", "#FFFFFF"), _lc("block_accent", "#CFC4FF")
    elif paper.DARK:                        # on a dark sheet
        col, soft = paper.INK, paper.SOFT
    else:
        col, soft = TEXT, MUTED
    d = ImageDraw.Draw(img)
    f = font(SEMI, 30)
    mark = logo(30)
    x = INNER.x
    if mark:
        img.paste(mark, (x, base - 11 - mark.height // 2), mark)
    d.text((x + (mark.width + 14 if mark else 0), base), footer_name(), font=f, fill=col, anchor="ls")
    if page is not None:
        d.text((INNER.right, base), f"{page:02d} / {total:02d}", font=font(MED, 28), fill=soft,
               anchor="rs")


def score_line(img: Image.Image, total: int, y: int, label: str = "Your score") -> int:
    """'Your score' over a blank to fill in and '/ 4', across the text column. Returns its height."""
    d = ImageDraw.Draw(img, "RGBA")
    d.text((INNER.x, y), label, font=font(SEMI, 34), fill=MUTED, anchor="ls")
    f = font(HEAVY, 96)
    tail = f"/ {total}"
    base = y + 120
    d.text((INNER.right, base), tail, font=f, fill=ACCENT2, anchor="rs")
    d.line([(INNER.x, base), (INNER.right - f.getlength(tail) - 28, base)], fill=TEXT + (200,), width=4)
    return 130


def title_sheet(img: Image.Image, head: str, big: str, small: str, total: int | None = None,
                right: str | None = None, page: int | None = None, pages: int | None = None,
                big_max: int = 112, big_min: int = 60):
    """Cover / ending: header, big left-aligned line, muted small line and, with `total`, a
    'Your score ___ / 4' line at the bottom. Draws the static parts onto img; returns the big and
    small layouts for typing."""
    from synergia.brand.typography import layout_text

    header(img, head, right=right)
    footer(img, page, pages)
    big_l = layout_text(big, Box(INNER.x, 0, INNER.w, 520), weight=HEAVY, max_size=big_max,
                        min_size=big_min, valign="top", line_spacing=1.06, color=TEXT,
                        accent_color=ACCENT)
    small_l = layout_text(small, Box(INNER.x, 0, INNER.w, 160), weight=MED, max_size=46,
                          min_size=34, valign="top", line_spacing=1.25, color=MUTED,
                          accent_color=ACCENT)
    bottom = INNER.bottom - (200 if total else 0)
    block = big_l.height + 44 + small_l.height
    top = CONTENT_TOP + max(0, (bottom - CONTENT_TOP - block) // 2 - 20)
    big_l = big_l.moved(dy=top)
    small_l = small_l.moved(dy=big_l.top + big_l.height + 44)
    if total:
        score_line(img, total, INNER.bottom - 150)
    return big_l, small_l


def label(img: Image.Image, text: str, y: int, cx: int | None = None, size: int = 34,
          color=None, weight: str = SEMI, alpha: float = 1.0) -> None:
    """A small sentence-case label centred on cx (default: the screen centre), baseline at y."""
    cx = img.width // 2 if cx is None else cx
    color = MUTED if color is None else color
    d = ImageDraw.Draw(img, "RGBA" if img.mode == "RGBA" else None)
    fill = tuple(color) + (int(255 * alpha),) if img.mode == "RGBA" else tuple(color)
    d.text((cx, y), text, font=font(weight, size), fill=fill, anchor="ms")
