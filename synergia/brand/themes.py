"""Theme presets: the look a user picks in the setup wizard.

Each theme has its own fonts, colours and layout:
- [paper]  colours of the Engine A / B slides (background, ink, soft, accent, accent2, texture)
- [layout] Engine A / B layout: background kind, alignment, how **highlighted** words look,
           the section-header style
- [quiz]   Engine D / E card style and colours
- [fonts]  headline / text / paragraph / numeral fonts (A / B) and the quiz family (D / E)
- [brand]  logo-mark colours and the accents used for Engine C subtitles

A preset is applied between config.toml's defaults and the user's profile, so anything set
explicitly in the profile still wins. Pure data: synergia.config loads it.
"""
from __future__ import annotations


def _v(file: str, **axes) -> str:
    """Font path, with variable-font axes after "|"."""
    ax = ",".join(f"{k.replace('_', ' ')}={v}" for k, v in axes.items())
    return f"assets/fonts/{file}" + (f"|{ax}" if ax else "")


def _quiz_fonts(file: str, weights=(800, 700, 600, 500), **axes) -> dict:
    return {f"quiz_{r}": _v(file, Weight=w, **axes)
            for r, w in zip(("heavy", "bold", "semibold", "medium"), weights)}


THEMES: dict[str, dict] = {
    # ------------------------------------------------------------------ editorial paper
    "synergia": {
        "label": "Synergia", "blurb": "Editorial. Textured paper, elegant serif headlines, blue italic highlights.",
        "paper": {"background": "#E9E3FA", "ink": "#14143C", "soft": "#585C84", "accent": "#2F4BFF",
                  "accent2": "#7457F5", "grain": 0.048, "mottle": 0.024, "tint": 0.035},
        "layout": {"blueprint": "editorial", "bg": "paper", "align": "left", "highlight": "italic",
                   "header": "rule"},
        "quiz": {"style": "editorial", "surface": "#FFFFFF", "text": "#14143C", "muted": "#6A6E96",
                 "accent": "#2F4BFF", "accent2": "#7457F5", "cobalt": "#2A45F2", "cobalt2": "#4A2FD6"},
        "fonts": {"serif": _v("InstrumentSerif-Regular.ttf"), "serif_italic": _v("InstrumentSerif-Italic.ttf"),
                  "display_medium": _v("InterDisplay-Medium.ttf"),
                  "display_semibold": _v("InterDisplay-SemiBold.ttf"),
                  "paragraph": _v("Newsreader.ttf", Weight=480, Optical_Size=36),
                  "numeral": _v("InstrumentSerif-Italic.ttf"),
                  "quiz_heavy": _v("InterDisplay-Bold.ttf"), "quiz_bold": _v("InterDisplay-Bold.ttf"),
                  "quiz_semibold": _v("InterDisplay-SemiBold.ttf"),
                  "quiz_medium": _v("InterDisplay-Medium.ttf")},
        "brand": {"mark_colors": ["#5B9CFF", "#A78BFA"], "accent": "#6FA8FF", "accent2": "#A78BFA"},
    },
    # ------------------------------------------------------------------ graph-paper notes
    "notebook": {
        "label": "Notebook", "blurb": "Notebook page. Handwritten headlines on ruled paper, yellow highlighter, red pen.",
        "paper": {"background": "#FBFAF3", "ink": "#23273A", "soft": "#6B6F82", "accent": "#E0393E",
                  "accent2": "#E0393E", "grain": 0.018, "mottle": 0.008, "tint": 0.0},
        "layout": {"blueprint": "notebook", "bg": "notebook", "align": "left", "highlight": "marker",
                   "marker": "#FFE45C", "header": "pill", "chrome": "notebook"},
        "quiz": {"style": "notebook", "surface": "#FFFFFF", "text": "#23273A", "muted": "#6B6F82",
                 "accent": "#E0393E", "accent2": "#F0A202"},
        "fonts": {"serif": _v("Caveat.ttf", Weight=700, Scale=1.35), "serif_italic": _v("Caveat.ttf", Weight=700, Scale=1.35),
                  "display_medium": _v("SpaceGrotesk.ttf", Weight=500),
                  "display_semibold": _v("SpaceGrotesk.ttf", Weight=600),
                  "paragraph": _v("SpaceGrotesk.ttf", Weight=500), "numeral": _v("Caveat.ttf", Weight=700, Scale=1.35),
                  "hand": _v("Caveat.ttf", Weight=600, Scale=1.35),
                  "quiz_heavy": _v("Caveat.ttf", Weight=700, Scale=1.35), "quiz_bold": _v("SpaceGrotesk.ttf", Weight=700),
                  "quiz_semibold": _v("SpaceGrotesk.ttf", Weight=600),
                  "quiz_medium": _v("SpaceGrotesk.ttf", Weight=500)},
        "brand": {"mark_colors": ["#E0393E", "#F0A202"], "accent": "#FFE45C", "accent2": "#FF6B6B"},
    },
    # ------------------------------------------------------------------ bold colour block
    "cobalt": {
        "label": "Cobalt", "blurb": "Riso print. Cobalt and orange inks on cream, big printed shapes, bold grotesque.",
        "paper": {"background": "#F3EDE2", "ink": "#1F3A93", "soft": "#56639A", "accent": "#E8622C",
                  "accent2": "#E8622C", "grain": 0.035, "mottle": 0.016, "tint": 0.0},
        "layout": {"blueprint": "poster", "bg": "paper", "align": "left", "highlight": "color",
                   "header": "rule", "chrome": "name", "orange": "#E8622C", "cobalt": "#1F3A93"},
        "quiz": {"style": "poster", "surface": "#FBF7EF", "text": "#1F3A93", "muted": "#6670A3",
                 "accent": "#E8622C", "accent2": "#1F3A93", "cobalt": "#1F3A93", "cobalt2": "#1F3A93"},
        "fonts": {"serif": _v("BricolageGrotesque.ttf", Weight=800, Optical_Size=96),  # cobalt
                  "serif_italic": _v("BricolageGrotesque.ttf", Weight=800, Optical_Size=96),
                  "display_medium": _v("BricolageGrotesque.ttf", Weight=500, Optical_Size=36),
                  "display_semibold": _v("BricolageGrotesque.ttf", Weight=700, Optical_Size=36),
                  "paragraph": _v("BricolageGrotesque.ttf", Weight=600, Optical_Size=36),
                  "numeral": _v("BricolageGrotesque.ttf", Weight=800, Optical_Size=96),
                  **_quiz_fonts("BricolageGrotesque.ttf", Optical_Size=48)},
        "brand": {"mark_colors": ["#1F3A93", "#E8622C"], "accent": "#FF8A55", "accent2": "#8FA6FF"},
    },
    # ------------------------------------------------------------------ dark, warm serif
    "midnight": {
        "label": "Midnight", "blurb": "Night sky. Antique gold on deep blue, a starfield, an Art Deco frame, tarot cards.",
        "paper": {"background": "#0B1024", "ink": "#EFE6D2", "soft": "#9EA3BD", "accent": "#D8B36A",
                  "accent2": "#D8B36A", "grain": 0.010, "mottle": 0.0, "tint": 0.0},
        "layout": {"blueprint": "cinematic", "bg": "night", "align": "left", "highlight": "color",
                   "header": "plain", "chrome": "roman"},
        "quiz": {"style": "cinematic", "surface": "#131A38", "text": "#EFE6D2", "muted": "#9EA3BD",
                 "accent": "#D8B36A", "accent2": "#E8CF98"},
        "fonts": {"serif": _v("Fraunces.ttf", Weight=400, Optical_Size=144, Softness=100),
                  "serif_italic": _v("Fraunces.ttf", Weight=400, Optical_Size=144, Softness=100),
                  "display_medium": _v("Manrope.ttf", Weight=500),
                  "display_semibold": _v("Manrope.ttf", Weight=600),
                  "paragraph": _v("Fraunces.ttf", Weight=350, Optical_Size=36, Softness=50),
                  "numeral": _v("Fraunces.ttf", Weight=300, Optical_Size=144, Softness=100),
                  **_quiz_fonts("Manrope.ttf", (800, 700, 600, 500))},
        "brand": {"mark_colors": ["#D8B36A", "#9EA3BD"], "accent": "#D8B36A", "accent2": "#E8CF98"},
    },
    # ------------------------------------------------------------------ warm gradient
    "sunset": {
        "label": "Sunset", "blurb": "Golden hour. A peach-to-rose sky, cream cards, plum serif, a magenta stamp.",
        "paper": {"background": "#FFE2C6", "background2": "#F6B3C0", "ink": "#3B1530", "soft": "#7D4F66",
                  "accent": "#C8285E", "accent2": "#C8285E", "grain": 0.014, "mottle": 0.0, "tint": 0.0},
        "layout": {"blueprint": "cards", "bg": "gradient", "align": "center", "highlight": "italic",
                   "header": "rule", "card": "#FFF8F1", "sticker": "#C8285E", "chrome": "dots"},
        "quiz": {"style": "cards", "surface": "#FFF8F1", "text": "#3B1530", "muted": "#7D4F66",
                 "accent": "#C8285E", "accent2": "#F08A4B"},
        "fonts": {"serif": _v("DMSerifDisplay-Regular.ttf"), "serif_italic": _v("DMSerifDisplay-Italic.ttf"),
                  "display_medium": _v("DMSans.ttf", Weight=500, Optical_Size=24),
                  "display_semibold": _v("DMSans.ttf", Weight=600, Optical_Size=24),
                  "paragraph": _v("DMSans.ttf", Weight=500, Optical_Size=24),
                  "numeral": _v("DMSerifDisplay-Italic.ttf"),
                  **_quiz_fonts("DMSans.ttf", (800, 700, 600, 500), Optical_Size=32)},
        "brand": {"mark_colors": ["#C8285E", "#F08A4B"], "accent": "#FF7AA2", "accent2": "#FFB27A"},
    },
    # ------------------------------------------------------------------ stark minimal
    "minimal": {
        "label": "Minimal", "blurb": "Swiss. Black on grey-white with signal orange, wide heavy type, condensed giant numbers.",
        "paper": {"background": "#F1F1EE", "ink": "#0D0D0D", "soft": "#6A6A66", "accent": "#FF5A1F",
                  "accent2": "#FF5A1F", "grain": 0.0, "mottle": 0.0, "tint": 0.0},
        "layout": {"blueprint": "swiss", "bg": "flat", "align": "left", "highlight": "marker",
                   "marker": "#FF5A1F", "header": "plain", "chrome": "none"},
        "quiz": {"style": "swiss", "surface": "#F1F1EE", "text": "#0D0D0D", "muted": "#6A6A66",
                 "accent": "#FF5A1F", "accent2": "#FF5A1F"},
        "fonts": {"serif": _v("Archivo.ttf", Weight=800, Width=112), "serif_italic": _v("Archivo.ttf", Weight=800, Width=112),
                  "display_medium": _v("Archivo.ttf", Weight=450, Width=100),
                  "display_semibold": _v("Archivo.ttf", Weight=650, Width=100),
                  "paragraph": _v("Archivo.ttf", Weight=500, Width=100),
                  "numeral": _v("Archivo.ttf", Weight=800, Width=62),
                  "quiz_heavy": _v("Archivo.ttf", Weight=800, Width=110), "quiz_bold": _v("Archivo.ttf", Weight=700, Width=100),
                  "quiz_semibold": _v("Archivo.ttf", Weight=600, Width=100),
                  "quiz_medium": _v("Archivo.ttf", Weight=500, Width=100)},
        "brand": {"mark_colors": ["#0D0D0D", "#FF5A1F"], "accent": "#FF7A45", "accent2": "#FFFFFF"},
    },
    # ------------------------------------------------------------------ newspaper front page
    "gazette": {
        "label": "Gazette", "blurb": "A newspaper. Your name as the masthead, heavy Playfair headlines, "
                                     "Newsreader body text, red kickers, ballots and classified ads.",
        "paper": {"background": "#EDE8DC", "ink": "#151412", "soft": "#56504A", "accent": "#A51C1C",
                  "accent2": "#A51C1C", "grain": 0.026, "mottle": 0.016, "tint": 0.0},
        "layout": {"blueprint": "gazette", "bg": "paper", "align": "left", "highlight": "color",
                   "header": "rule", "chrome": "masthead"},
        "quiz": {"style": "gazette", "surface": "#EDE8DC", "text": "#151412", "muted": "#56504A",
                 "accent": "#A51C1C", "accent2": "#A51C1C"},
        "fonts": {"serif": _v("PlayfairDisplay.ttf", Weight=900),
                  "serif_italic": _v("PlayfairDisplay-Italic.ttf", Weight=700),
                  "display_medium": _v("LibreFranklin.ttf", Weight=500),
                  "display_semibold": _v("LibreFranklin.ttf", Weight=700),
                  "paragraph": _v("Newsreader.ttf", Weight=420, Optical_Size=16),
                  "numeral": _v("PlayfairDisplay.ttf", Weight=900),
                  **_quiz_fonts("LibreFranklin.ttf", (800, 700, 600, 500))},
        "brand": {"mark_colors": ["#151412", "#A51C1C"], "accent": "#E0574F", "accent2": "#E0574F"},
    },
    # ------------------------------------------------------------------ code window
    "terminal": {
        "label": "Terminal", "blurb": "Code window. Phosphor green monospace, commands and comments, amber highlights, a tmux bar.",
        "paper": {"background": "#070A08", "ink": "#C6F6C1", "soft": "#6FA86A", "accent": "#F2C45A",
                  "accent2": "#F2C45A", "grain": 0.010, "mottle": 0.0, "tint": 0.0},
        "layout": {"blueprint": "terminal", "bg": "scanlines", "align": "left", "highlight": "color",
                   "header": "plain", "window": "#0E1511", "window_bar": "#16211A",
                   "window_edge": "#27382D", "status": "#5FD35A", "chrome": "tmux"},
        "quiz": {"style": "terminal", "surface": "#0F1612", "text": "#C6F6C1", "muted": "#6FA86A",
                 "accent": "#F2C45A", "accent2": "#F2C45A"},
        "fonts": {"serif": _v("JetBrainsMono.ttf", Weight=800), "serif_italic": _v("JetBrainsMono.ttf", Weight=800),
                  "display_medium": _v("JetBrainsMono.ttf", Weight=500),
                  "display_semibold": _v("JetBrainsMono.ttf", Weight=700),
                  "paragraph": _v("JetBrainsMono.ttf", Weight=500), "numeral": _v("JetBrainsMono.ttf", Weight=800),
                  **_quiz_fonts("JetBrainsMono.ttf", (800, 700, 600, 500))},
        "brand": {"mark_colors": ["#C6F6C1", "#F2C45A"], "accent": "#5FD35A", "accent2": "#F2C45A"},
    },
    # ------------------------------------------------------------------ neo-brutalist stickers
    "pop": {
        "label": "Pop", "blurb": "Stickers. Bright yellow, thick black outlines, hard shadows, a speech bubble.",
        "paper": {"background": "#FFDD4A", "ink": "#111111", "soft": "#2E2A1E", "accent": "#FF4FA3",
                  "accent2": "#2D5BFF", "grain": 0.0, "mottle": 0.0, "tint": 0.0},
        "layout": {"blueprint": "pop", "bg": "halftone", "align": "left", "highlight": "marker",
                   "marker": "#FF4FA3", "marker_ink": "#111111", "header": "pill"},
        "quiz": {"style": "pop", "surface": "#FFFFFF", "text": "#111111", "muted": "#4A4535",
                 "accent": "#2D5BFF", "accent2": "#FF4FA3"},
        "fonts": {"serif": _v("Rubik.ttf", Weight=900), "serif_italic": _v("Rubik.ttf", Weight=900),
                  "display_medium": _v("Rubik.ttf", Weight=500), "display_semibold": _v("Rubik.ttf", Weight=700),
                  "paragraph": _v("Rubik.ttf", Weight=600), "numeral": _v("Rubik.ttf", Weight=900),
                  **_quiz_fonts("Rubik.ttf", (900, 800, 700, 500))},
        "brand": {"mark_colors": ["#2D5BFF", "#FF4FA3"], "accent": "#2D5BFF", "accent2": "#FF4FA3"},
    },
}
DEFAULT = "synergia"
ALIASES = {"grid": "notebook", "forest": "synergia", "rose": "sunset"}   # names used before


def expand(name: str) -> dict:
    """Config sections for a preset (unknown names fall back to the default)."""
    t = THEMES.get(ALIASES.get(name, name)) or THEMES[DEFAULT]
    return {k: v for k, v in t.items() if k not in ("label", "blurb")}
