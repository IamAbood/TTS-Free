# -*- coding: utf-8 -*-
"""Draw assets/icon.ico for the packaged app.

Build-time only — the app itself never imports this, and Pillow is not a
runtime dependency. Re-run it if you want to tweak the look:

    pip install pillow
    python assets/make_icon.py
"""

import os

from PIL import Image, ImageDraw

SIZE = 1024                # drawn big, downsampled into the .ico sizes
ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]

ACCENT = (37, 99, 235, 255)        # #2563eb, matches the app's accent
ACCENT_DARK = (29, 78, 216, 255)   # #1d4ed8
WHITE = (255, 255, 255, 255)

# Equalizer bars: a sound-wave glyph reads as "audio" at every size, and it
# stays legible at 16px where anything more detailed turns to mush.
BAR_HEIGHTS = [0.34, 0.60, 0.86, 0.60, 0.34]


def draw_icon():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Rounded-square background with a subtle top-to-bottom shade.
    radius = int(SIZE * 0.22)
    d.rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], radius=radius, fill=ACCENT)
    shade = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(shade).rounded_rectangle(
        [0, SIZE // 2, SIZE - 1, SIZE - 1], radius=radius, fill=ACCENT_DARK)
    img = Image.alpha_composite(img, _fade_out(shade))
    d = ImageDraw.Draw(img)

    # Bars.
    n = len(BAR_HEIGHTS)
    bar_w = SIZE * 0.088
    gap = SIZE * 0.055
    total = n * bar_w + (n - 1) * gap
    x = (SIZE - total) / 2
    cy = SIZE / 2
    for frac in BAR_HEIGHTS:
        h = SIZE * 0.62 * frac
        d.rounded_rectangle(
            [x, cy - h / 2, x + bar_w, cy + h / 2],
            radius=bar_w / 2, fill=WHITE)
        x += bar_w + gap
    return img


def _fade_out(layer):
    """Taper a layer's alpha to 0 towards its top, for a soft gradient."""
    alpha = layer.getchannel("A")
    px = alpha.load()
    w, h = alpha.size
    for y in range(h):
        # Fully transparent at the middle, ~45% opaque at the bottom.
        t = max(0.0, (y - h / 2) / (h / 2))
        scale = 0.45 * t
        for x in range(w):
            if px[x, y]:
                px[x, y] = int(px[x, y] * scale)
    layer.putalpha(alpha)
    return layer


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "icon.ico")
    icon = draw_icon()
    icon.save(out, format="ICO",
              sizes=[(s, s) for s in ICO_SIZES])
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
