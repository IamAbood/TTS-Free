# -*- coding: utf-8 -*-
"""Draw the rounded widget backgrounds Polyvox uses for its buttons.

Build-time only, like make_icon.py — Pillow is not a runtime dependency. The
app loads the resulting PNGs with tk.PhotoImage, which needs no Pillow.

    pip install pillow
    python assets/make_widgets.py

Why images at all: ttk has no border-radius. The only way to get a genuinely
rounded control is to hand ttk a picture of one and let it nine-slice the
thing — the corners stay fixed while the middle stretches to fit the label.
That is what `border=RADIUS` means in the element definition on the app side.

Writes assets/widgets/<theme>-<role>-<state>.png.
"""

import os

from PIL import Image, ImageDraw

# Big enough that the fixed corners never overlap once ttk stretches it.
TILE = 48
RADIUS = 10

# Kept in step with THEMES in tts_gui.py by test_theme.py, which fails if a
# colour named here drifts from the palette.
ROLES = {
    "dark": {
        "btn":      {"normal": "#293650", "active": "#374766",
                     "pressed": "#4338ca", "disabled": "#161f33"},
        "accent":   {"normal": "#5850ec", "active": "#4338ca",
                     "pressed": "#4338ca", "disabled": "#293650"},
        "cancel":   {"normal": "#fbbf24", "active": "#f59e0b",
                     "pressed": "#d97706", "disabled": "#293650"},
    },
    "light": {
        "btn":      {"normal": "#e2e8f2", "active": "#cfd8e8",
                     "pressed": "#c7d2fe", "disabled": "#eef1f8"},
        "accent":   {"normal": "#4f46e5", "active": "#4338ca",
                     "pressed": "#3730a3", "disabled": "#cfd8e8"},
        "cancel":   {"normal": "#b45309", "active": "#92400e",
                     "pressed": "#78350f", "disabled": "#cfd8e8"},
    },
}


def rounded_tile(fill, radius=RADIUS, size=TILE):
    """One rounded rectangle on a transparent ground."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    # Drawn at 4x and downsampled: PIL has no anti-aliased rounded_rectangle,
    # and jagged corners defeat the point of rounding them at all.
    scale = 4
    big = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    ImageDraw.Draw(big).rounded_rectangle(
        [0, 0, size * scale - 1, size * scale - 1],
        radius=radius * scale, fill=fill)
    return Image.alpha_composite(img, big.resize((size, size), Image.LANCZOS))


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(here, "widgets")
    os.makedirs(out_dir, exist_ok=True)

    written = 0
    for theme, roles in ROLES.items():
        for role, states in roles.items():
            for state, colour in states.items():
                path = os.path.join(out_dir, f"{theme}-{role}-{state}.png")
                rounded_tile(colour).save(path)
                written += 1
    print(f"Wrote {written} tiles to {out_dir}")


if __name__ == "__main__":
    main()
