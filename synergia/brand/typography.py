"""Text layout: word wrapping, auto-fit sizing, **accent** markup, per-word sprites for animation."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from synergia.brand.canvas import Box
from synergia.config import CFG, hex_to_rgb

TEXT = hex_to_rgb(CFG.brand.text)
ACCENT = hex_to_rgb(CFG.brand.accent)
ACCENT2 = hex_to_rgb(CFG.brand.accent2)
MUTED = hex_to_rgb(CFG.brand.muted)


@lru_cache(maxsize=256)
def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    """Font by role name from [fonts] in config.toml.

    A variable font takes its axis settings after a "|", e.g.
    "assets/fonts/Newsreader.ttf|Weight=500,Optical Size=36"; unnamed axes keep their default.
    "Scale=1.35" is not an axis: it enlarges a font that draws small for its size (handwriting),
    so every layout can ask for the same sizes whatever the theme's font."""
    path, _, axes = getattr(CFG.fonts, weight).partition("|")
    want = {k.strip().lower(): float(v) for k, v in
            (a.split("=") for a in axes.split(",") if a.strip())}
    scale = want.pop("scale", 1.0)
    f = ImageFont.truetype(path, max(1, round(size * scale)))
    if want:
        f.set_variation_by_axes([want.get(a["name"].decode().lower(), a["default"])
                                 for a in f.get_variation_axes()])
    return f


Run = tuple[str, bool]  # (text, is_accent)


def smart_quotes(text: str) -> str:
    text = re.sub(r"(\w)'(\w)", "\\1\u2019\\2", text)
    text = re.sub(r"(^|\s)'", "\\1\u2018", text)
    text = text.replace("'", "\u2019")
    text = re.sub(r'(^|\s)"', "\\1\u201c", text)
    return text.replace('"', "\u201d")


def parse_markup(text: str) -> list[list[Run]]:
    """'You **overthink** it.' -> words as runs: [[('You',F)], [('overthink',T)], [('it.',F)]].

    Text glued to an accent span (e.g. '**you**.') stays in the same word as a separate run.
    """
    words: list[list[Run]] = []
    glue = False  # previous part ended without whitespace -> next part's first word glues on
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", smart_quotes(text.strip()))):
        if not part:
            continue
        accent = i % 2 == 1
        pieces = part.split()
        if glue and words and part[0].strip() and pieces:
            words[-1].append((pieces.pop(0), accent))
        words += [[(w, accent)] for w in pieces]
        glue = bool(part[-1].strip())
    return words


def strip_markup(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"\1", text)


@dataclass
class PlacedWord:
    runs: list[Run]
    x: int          # left
    y: int          # baseline
    line: int

    @property
    def text(self) -> str:
        return "".join(t for t, _ in self.runs)


@dataclass
class TextLayout:
    words: list[PlacedWord]
    size: int
    weight: str
    box: Box
    height: int     # total block height
    top: int        # y of block top
    color: tuple[int, int, int] = TEXT
    accent_color: tuple[int, int, int] = ACCENT
    # Accent runs can use their own font (e.g. a serif italic inside sans text), scaled so the
    # two match optically.
    accent_weight: str | None = None
    accent_scale: float = 1.0
    # Optional highlight drawn with accent runs: a highlighter bar behind them, or an underline.
    marker: tuple[int, int, int] | None = None
    underline: tuple[int, int, int] | None = None
    _sprites: dict = field(default_factory=dict, repr=False)
    _edges: dict = field(default_factory=dict, repr=False)

    @property
    def font(self) -> ImageFont.FreeTypeFont:
        return font(self.weight, self.size)

    def run_font(self, accent: bool) -> ImageFont.FreeTypeFont:
        return _run_font(self.weight, self.size, accent, self.accent_weight, self.accent_scale)

    def _metrics(self) -> tuple[int, int]:
        """(ascent, descent) covering both the normal and the accent font."""
        a, d = self.font.getmetrics()
        if self.accent_weight:
            a2, d2 = self.run_font(True).getmetrics()
            a, d = max(a, a2), max(d, d2)
        return a, d

    @property
    def _m(self) -> int:
        """Sprite margin: room for a highlighter bar's padding around the letters."""
        return 4 + (round(self.size * 0.14) if self.marker else 0)

    def _word_len(self, w: "PlacedWord") -> float:
        return sum(self.run_font(acc).getlength(t) for t, acc in w.runs)

    @property
    def width(self) -> int:
        """Width of the widest line (left edge of the block to the end of its longest line)."""
        if not self.words:
            return 0
        left = min(w.x for w in self.words)
        return int(max(w.x + self._word_len(w) for w in self.words) - left)

    def moved(self, dx: int = 0, dy: int = 0) -> "TextLayout":
        """The same layout shifted by (dx, dy): measure a block first, then put it in place."""
        b = self.box
        return TextLayout([PlacedWord(w.runs, w.x + dx, w.y + dy, w.line) for w in self.words],
                          self.size, self.weight, Box(b.x + dx, b.y + dy, b.w, b.h), self.height,
                          self.top + dy, self.color, self.accent_color, self.accent_weight,
                          self.accent_scale, self.marker, self.underline)

    def sprite(self, i: int) -> tuple[Image.Image, int, int]:
        """RGBA sprite of word i and its top-left paste position."""
        if i not in self._sprites:
            w = self.words[i]
            asc, desc = self._metrics()
            m = self._m
            # extra room on the right: italic overhang
            width = int(self._word_len(w)) + 2 * m + (self.size // 6 if self.accent_weight else 0)
            im = Image.new("RGBA", (width, asc + desc + 2 * m), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            base, x = m + asc, float(m)
            for text, acc in w.runs:          # highlights first, so the letters sit on top
                f = self.run_font(acc)
                ln = f.getlength(text)
                if acc and self.marker:
                    d.rounded_rectangle([x - m + 2, base - self.size * 0.80, x + ln + m - 2,
                                         base + self.size * 0.20], radius=self.size * 0.12,
                                        fill=tuple(self.marker) + (255,))
                if acc and self.underline:
                    t = max(3, round(self.size * 0.07))
                    y = base + round(self.size * 0.12)
                    d.rectangle([x, y, x + ln, y + t], fill=tuple(self.underline) + (255,))
                x += ln
            x = float(m)
            for text, acc in w.runs:
                col = self.accent_color if acc else self.color
                f = self.run_font(acc)
                d.text((x, base), text, font=f, fill=col + (255,), anchor="ls")
                x += f.getlength(text)
            self._sprites[i] = (im, w.x - m, w.y - asc - m)
        return self._sprites[i]

    def char_edges(self, i: int) -> list[int]:
        """x boundaries (sprite coords) of each character of word i: len(text) + 1 values."""
        if i not in self._edges:
            spr, _, _ = self.sprite(i)
            edges, x0 = [0], float(self._m)
            for text, acc in self.words[i].runs:
                f = self.run_font(acc)
                for k in range(1, len(text) + 1):
                    edges.append(max(edges[-1], int(round(x0 + f.getlength(text[:k])))))
                x0 += f.getlength(text)
            edges[-1] = spr.width
            self._edges[i] = edges
        return self._edges[i]

    def draw_typed(self, img: Image.Image, char_alphas: list[list[float]],
                   rise: float = 14.0) -> Image.Image:
        """Composite words letter by letter. char_alphas[i][c] is the eased 0..1 reveal of
        character c of word i; each letter fades in and settles up from `rise` px below.

        Letters are vertical slices of the word sprite, so a fully revealed word is
        pixel-identical to draw()."""
        base = img.convert("RGBA")
        for i, ca in enumerate(char_alphas):
            if not ca or ca[0] <= 0:
                continue
            spr, x, y = self.sprite(i)
            if ca[-1] >= 1:
                base.alpha_composite(spr, (x, y))
                continue
            edges = self.char_edges(i)
            done = 0                                   # leading fully-revealed letters
            while done < len(ca) and ca[done] >= 1:
                done += 1
            if done:
                base.alpha_composite(spr.crop((0, 0, edges[done], spr.height)), (x, y))
            for c in range(done, len(ca)):
                a = ca[c]
                if a <= 0:
                    break
                x0, x1 = edges[c], edges[c + 1]
                if x1 <= x0:
                    continue
                piece = spr.crop((x0, 0, x1, spr.height))
                piece.putalpha(piece.getchannel("A").point(lambda v, a=a: int(v * a)))
                base.alpha_composite(piece, (x + x0, y + int(round((1 - a) * rise))))
        return base.convert("RGB")

    def draw(self, img: Image.Image, alphas: list[float] | None = None,
             offsets: list[float] | None = None) -> Image.Image:
        """Composite words onto img (RGB or RGBA). alphas/offsets are per-word (0..1 / px)."""
        base = img.convert("RGBA")
        for i in range(len(self.words)):
            a = 1.0 if alphas is None else alphas[i]
            if a <= 0:
                continue
            spr, x, y = self.sprite(i)
            if a < 1:
                spr = spr.copy()
                spr.putalpha(spr.getchannel("A").point(lambda v, a=a: int(v * a)))
            dy = 0 if offsets is None else int(offsets[i])
            base.alpha_composite(spr, (x, y + dy))
        return base.convert("RGB")


@lru_cache(maxsize=512)
def _run_font(weight: str, size: int, accent: bool, accent_weight: str | None,
              accent_scale: float) -> ImageFont.FreeTypeFont:
    if accent and accent_weight:
        return font(accent_weight, round(size * accent_scale))
    return font(weight, size)


def layout_text(text: str, box: Box, weight: str = "bold", max_size: int = 96,
                min_size: int = 34, align: str = "left", valign: str = "center",
                line_spacing: float | None = None, color=TEXT, accent_color=ACCENT,
                all_accent: bool = False, accent_weight: str | None = None,
                accent_scale: float = 1.0, marker=None, underline=None) -> TextLayout:
    """Find the largest size in [min_size, max_size] at which the text fits the box.

    accent_weight / accent_scale: font (and size factor) for **accent** words, e.g. a serif
    italic inside sans text."""
    tokens = parse_markup(text)
    if all_accent:
        tokens = [[(t, True) for t, _ in runs] for runs in tokens]
    ls = line_spacing or CFG.fonts.line_spacing
    size = max_size
    while True:
        f = font(weight, size)
        space = f.getlength(" ")
        lines: list[list[tuple[list[Run], float]]] = [[]]
        cur = 0.0
        for runs in tokens:
            wl = sum(_run_font(weight, size, acc, accent_weight, accent_scale).getlength(t)
                     for t, acc in runs)
            add = wl if not lines[-1] else space + wl
            if lines[-1] and cur + add > box.w:
                lines.append([])
                cur, add = 0.0, wl
            lines[-1].append((runs, wl))
            cur += add
        line_h = int(size * ls)
        asc, _ = f.getmetrics()
        total_h = line_h * (len(lines) - 1) + int(size * 1.05)
        too_wide = any(wl > box.w for ln in lines for _, wl in ln)
        if (total_h <= box.h and not too_wide) or size <= min_size:
            break
        size -= 2

    if valign == "top":
        top = box.y
    elif valign == "bottom":
        top = box.bottom - total_h
    else:
        top = box.y + (box.h - total_h) // 2

    placed: list[PlacedWord] = []
    cap = int(size * 0.75)  # approx cap height; baseline offset from line top
    for li, ln in enumerate(lines):
        lw = sum(wl for _, wl in ln) + space * (len(ln) - 1)
        if align == "center":
            x = box.x + (box.w - lw) / 2
        elif align == "right":
            x = box.right - lw
        else:
            x = box.x
        baseline = top + li * line_h + cap
        for runs, wl in ln:
            placed.append(PlacedWord(runs, int(x), int(baseline), li))
            x += wl + space
    return TextLayout(placed, size, weight, box, total_h, top, color, accent_color,
                      accent_weight, accent_scale, marker, underline)
