"""How each theme signs its slides: the brand name and the page marker.

`[layout] chrome` picks it. "footer" (the Synergia theme) is the logo + name bottom-left and
"02 / 06" bottom-right, drawn by synergia.brand.paper.footer. Every other theme has its own:
- "notebook"  a handwritten signature in the bottom corner, "Synergia · p. 3"
- "name"      (Cobalt) only the name, small letter-spaced caps centred at the bottom
- "roman"     (Midnight) only the page, in gold roman numerals between two rules: "—  II  —"
- "none"      (Minimal) nothing at the bottom: its layouts carry the name and page at the top
- "dots"      (Sunset) carousel dots bottom-left, the current one a longer magenta pill: ━ ● ● ●
- "masthead"  (Gazette) nothing at the bottom: the masthead up top carries the name and page
- "tmux"      (Terminal) a tmux status bar along the bottom: "[name] 0:bash*" and "2/6"

Each stays where no layout puts content: the footer row at the bottom of the safe zone, or the
margin left of it.
"""
from __future__ import annotations

from PIL import Image, ImageDraw

from synergia.brand import paper as P
from synergia.brand.canvas import safe_for
from synergia.brand.elements import footer_name
from synergia.brand.typography import font
from synergia.config import CFG, hex_to_rgb

KIND = getattr(CFG.layout, "chrome", "footer")


def custom() -> bool:  # noqa: D103
    """True when the theme signs its slides its own way (not the Synergia footer)."""
    return KIND != "footer"


def _c(key: str, default: str):
    return hex_to_rgb(getattr(CFG.layout, key, default))


def _rotated_text(img: Image.Image, s: str, f, fill, anchor_xy: tuple[int, int], angle: float,
                  align: str = "right") -> None:
    """Text tilted by `angle` degrees; anchor_xy is its baseline's right (or left) end."""
    w = int(f.getlength(s)) + 20
    asc, desc = f.getmetrics()
    tile = Image.new("RGBA", (w, asc + desc + 20), (0, 0, 0, 0))
    ImageDraw.Draw(tile).text((10, 10 + asc), s, font=f, fill=tuple(fill) + (255,), anchor="ls")
    tile = tile.rotate(angle, resample=Image.BICUBIC, expand=True)
    x, y = anchor_xy
    x = x - tile.width if align == "right" else x
    img.paste(tile, (x, y - tile.height // 2 - asc // 3), tile)


# ---------------------------------------------------------------- notebook
def _notebook(img: Image.Image, page, total) -> None:
    box = safe_for(img.height)
    base = P.footer_baseline(img)
    s = footer_name() + (f"  ·  p. {page}" if page else "")
    _rotated_text(img, s, font("hand", 50), P.SOFT, (box.right, base), 2.0)


def _notebook_swipe(img: Image.Image) -> None:
    from synergia.brand import pen
    box = safe_for(img.height)
    base = P.footer_baseline(img)
    f = font("hand", 50)
    s = "turn the page"
    ImageDraw.Draw(img).text((box.x, base), s, font=f, fill=P.ACCENT, anchor="ls")
    x = box.x + int(f.getlength(s)) + 18
    out = img.convert("RGBA")
    pen.stroke(ImageDraw.Draw(out), [(x, base - 16), (x + 60, base - 20)], 5, P.ACCENT + (255,))
    pen.stroke(ImageDraw.Draw(out), [(x + 44, base - 34), (x + 62, base - 20), (x + 42, base - 6)], 5,
               P.ACCENT + (255,))
    img.paste(out.convert("RGB"))


# ---------------------------------------------------------------- name only (Cobalt)
def _tracked(d: ImageDraw.ImageDraw, x: float, y: float, s: str, f, fill, spacing: int) -> float:
    for ch in s:
        d.text((x, y), ch, font=f, fill=fill, anchor="ls")
        x += f.getlength(ch) + spacing
    return x


def _name(img: Image.Image, page, total) -> None:
    """Just the name, small letter-spaced caps centred at the bottom. No logo, no page number."""
    base = P.footer_baseline(img)
    f, sp = font(P.STRONG_W, 28), 7
    s = footer_name().upper()
    w = sum(f.getlength(ch) + sp for ch in s) - sp
    _tracked(ImageDraw.Draw(img), (img.width - w) / 2, base, s, f, P.INK, sp)


def _name_swipe(img: Image.Image) -> None:
    box = safe_for(img.height)
    base = P.footer_baseline(img)
    f = font(P.STRONG_W, 28)
    s = "SWIPE"
    w = sum(f.getlength(ch) + 5 for ch in s) + 56
    d = ImageDraw.Draw(img)
    end = _tracked(d, box.right - w, base, s, f, P.ACCENT, 5)
    d.line([(end + 8, base - 10), (end + 46, base - 10)], fill=P.ACCENT, width=4)
    d.polygon([(end + 34, base - 20), (end + 50, base - 10), (end + 34, base)], fill=P.ACCENT)


# ---------------------------------------------------------------- roman page (Midnight)
def _roman(img: Image.Image, page, total) -> None:
    from synergia.brand import deco
    base = P.footer_baseline(img)
    cx = img.width // 2
    d = ImageDraw.Draw(img)
    if not page:                                       # no page: a lone sparkle
        d.polygon(deco.star_points(cx, base - 12, 12), fill=P.ACCENT)
        return
    f = font(P.NUM_W, 40)
    s = deco.roman(page)
    w = f.getlength(s)
    d.text((cx, base), s, font=f, fill=P.ACCENT, anchor="ms")
    for side in (-1, 1):
        x = cx + side * (w / 2 + 22)
        d.line([(x, base - 13), (x + side * 70, base - 13)], fill=P.ACCENT, width=2)


def _roman_swipe(img: Image.Image) -> None:
    """A thin gold ring with an arrow, bottom right."""
    from synergia.brand.elements import _patch
    box = safe_for(img.height)
    base = P.footer_baseline(img)
    r = 30
    cx, cy = box.right - r - 4, base - 12
    col = P.ACCENT + (255,)

    def draw(d, s):
        c = (r + 6) * s
        d.ellipse([c - r * s, c - r * s, c + r * s, c + r * s], outline=col, width=int(2 * s))
        d.line([(c - 12 * s, c), (c + 12 * s, c)], fill=col, width=int(2.4 * s))
        d.line([(c + 3 * s, c - 9 * s), (c + 12 * s, c), (c + 3 * s, c + 9 * s)], fill=col, width=int(2.4 * s))

    img.paste(_patch(img, cx - r - 6, cy - r - 6, 2 * r + 12, 2 * r + 12, draw))


# ---------------------------------------------------------------- dots (Sunset)
def _dots(img: Image.Image, page, total) -> None:
    from synergia.brand.elements import _patch
    if not page or not total:
        return
    box = safe_for(img.height)
    cy = P.footer_baseline(img) - 12
    r, gap, long = 8, 14, 40
    on, off = P.ACCENT + (255,), P.INK + (60,)
    width = (total - 1) * (2 * r + gap) + long

    def draw(d, s):
        x = 4
        for k in range(1, total + 1):
            w = long if k == page else 2 * r
            d.rounded_rectangle([x * s, 4 * s, (x + w) * s, (4 + 2 * r) * s], radius=r * s, fill=on if k == page else off)
            x += w + gap

    img.paste(_patch(img, box.x - 4, cy - r - 4, width + 8, 2 * r + 8, draw))


def _dots_swipe(img: Image.Image) -> None:
    """A magenta round button with a white arrow, bottom right."""
    from synergia.brand.elements import _patch
    box = safe_for(img.height)
    base = P.footer_baseline(img)
    r = 34
    cx, cy = box.right - r, base - 14

    def draw(d, s):
        c = (r + 4) * s
        d.ellipse([c - r * s, c - r * s, c + r * s, c + r * s], fill=P.ACCENT + (255,))
        w = (255, 255, 255, 255)
        d.line([(c - 13 * s, c), (c + 12 * s, c)], fill=w, width=int(4 * s))
        d.line([(c + 1 * s, c - 11 * s), (c + 13 * s, c), (c + 1 * s, c + 11 * s)], fill=w, width=int(4 * s),
               joint="curve")

    img.paste(_patch(img, cx - r - 4, cy - r - 4, 2 * r + 8, 2 * r + 8, draw))


# ---------------------------------------------------------------- Minimal's swipe cue
def _minimal_swipe(img: Image.Image) -> None:
    """A block in the theme's colour, bottom right: SWIPE and a long thin arrow."""
    box = safe_for(img.height)
    base = P.footer_baseline(img)
    f = font(P.STRONG_W, 30)
    w = int(f.getlength("SWIPE")) + 110
    d = ImageDraw.Draw(img)
    d.rectangle([box.right - w, base - 44, box.right, base + 14], fill=P.ACCENT)
    ink = P.on(P.ACCENT)
    d.text((box.right - w + 20, base - 5), "SWIPE", font=f, fill=ink, anchor="ls")
    x = box.right - 66
    d.line([(x, base - 15), (x + 44, base - 15)], fill=ink, width=3)
    d.line([(x + 32, base - 25), (x + 44, base - 15), (x + 32, base - 5)], fill=ink, width=3)


def _gazette_swipe(img: Image.Image) -> None:
    """A newspaper jump line, bottom right: "Continued on page 2" in italic, a small red triangle."""
    box = safe_for(img.height)
    base = P.footer_baseline(img)
    f = font(P.SERIF_I, 40)
    d = ImageDraw.Draw(img)
    s = "Continued on page 2"
    x1 = box.right - 34
    d.text((x1, base), s, font=f, fill=P.INK, anchor="rs")
    d.polygon([(box.right - 20, base - 26), (box.right, base - 15), (box.right - 20, base - 4)], fill=P.ACCENT)
    d.line([(x1 - f.getlength(s), base + 14), (box.right, base + 14)], fill=P.INK, width=2)


def _tmux(img: Image.Image, page, total) -> None:
    """A tmux status bar: a green strip with the session name, the window list, the page."""
    box = safe_for(img.height)
    base = P.footer_baseline(img)
    bar = _c("status", "#5FD35A")
    on = P.on(bar)
    d = ImageDraw.Draw(img)
    y0, y1 = base - 40, base + 12
    d.rectangle([box.x, y0, box.right, y1], fill=bar)
    f, fb = font(P.TEXT_W, 30), font(P.STRONG_W, 30)
    y = base - 4
    name = f"[{'_'.join(footer_name().lower().split())}]"
    d.text((box.x + 14, y), name, font=fb, fill=on, anchor="ls")
    d.text((box.x + 34 + fb.getlength(name), y), "0:bash*", font=f, fill=on, anchor="ls")
    if page and total:
        d.text((box.right - 14, y), f"{page}/{total}", font=fb, fill=on, anchor="rs")


def _tmux_swipe(img: Image.Image) -> None:
    """The pager's "--More--" prompt, inverted, just above the status bar on the right."""
    box = safe_for(img.height)
    base = P.footer_baseline(img) - 70
    f = font(P.STRONG_W, 34)
    s = "--More-- (swipe)"
    w = int(f.getlength(s)) + 28
    d = ImageDraw.Draw(img)
    d.rectangle([box.right - w, base - 38, box.right, base + 12], fill=P.INK)
    d.text((box.right - 14, base - 2), s, font=f, fill=P.PAPER, anchor="rs")


# ---------------------------------------------------------------- dispatch
_MARKS = {"notebook": _notebook, "name": _name, "roman": _roman, "dots": _dots,
          "none": lambda img, page, total: None,
          "masthead": lambda img, page, total: None,           # Gazette: the masthead up top signs it
          "tmux": _tmux}
_SWIPES = {"notebook": _notebook_swipe, "name": _name_swipe, "roman": _roman_swipe, "dots": _dots_swipe,
           "none": lambda img: _minimal_swipe(img), "masthead": _gazette_swipe, "tmux": _tmux_swipe}


def mark(img: Image.Image, page: int | None = None, total: int | None = None) -> None:
    """The theme's brand name + page marker (themes other than "footer")."""
    fn = _MARKS.get(KIND)
    if fn:
        fn(img, page, total)


def swipe(img: Image.Image) -> None:
    """The theme's "swipe for more" cue on a carousel cover."""
    fn = _SWIPES.get(KIND)
    if fn:
        fn(img)
