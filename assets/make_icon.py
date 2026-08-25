# -*- coding: utf-8 -*-
"""Draw the Polyvox app mark.

Build-time only — the app itself never imports this, and Pillow is not a
runtime dependency. Re-run it if you want to tweak the look:

    pip install pillow
    python assets/make_icon.py

Writes:
    assets/icon.ico   the Windows app icon (all sizes)
    assets/logo.png   512px mark, for the README
    assets/logo48.png  48px mark, shown in the app header
    assets/wordmark.png  mark + "Polyvox", for the README header

The mark is an "S" (for Alsaou) built from two arcs, with sound rings
radiating off it so it reads as audio rather than as a lone letter. The S is
one unbroken stroke of even weight, which is what keeps it legible once it
is downsampled to 16px.
"""

import math
import os

from PIL import Image, ImageDraw, ImageFont

SIZE = 1024                # drawn big, downsampled into the .ico sizes
ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]

# Brand gradient: indigo -> violet. "Poly" is many, so the mark shifts hue
# across itself rather than sitting on one flat colour.
GRAD_TOP = (99, 102, 241)      # #6366f1 indigo-500
GRAD_BOTTOM = (168, 85, 247)   # #a855f7 purple-500
WHITE = (255, 255, 255, 255)


def _gradient(size, top, bottom):
    """A vertical gradient, drawn once and reused."""
    grad = Image.new("RGB", (1, size), 0)
    px = grad.load()
    for y in range(size):
        t = y / max(1, size - 1)
        px[0, y] = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return grad.resize((size, size), Image.BILINEAR).convert("RGBA")


def _rounded_mask(size, radius):
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, size - 1, size - 1], radius=radius, fill=255)
    return mask


def _arc_with_caps(draw, center, radius, start, end, width, fill, caps=True):
    """Stroke an arc whose centre line sits on `radius`, with round ends.

    PIL draws an arc's width *inwards* from the bounding box, so the box has
    to be grown by half the stroke for the centre line to land where we want
    it — otherwise the end caps, which are placed on the centre line, bulge
    outside the stroke.
    """
    cx, cy = center
    outer = radius + width / 2
    draw.arc([cx - outer, cy - outer, cx + outer, cy + outer],
             start, end, fill=fill, width=int(round(width)))
    if not caps:
        return
    for angle in (start, end):
        ax = cx + radius * math.cos(math.radians(angle))
        ay = cy + radius * math.sin(math.radians(angle))
        r = width / 2
        draw.ellipse([ax - r, ay - r, ax + r, ay + r], fill=fill)


def draw_mark(size=SIZE, with_plate=True):
    """The S mark, optionally on its rounded gradient plate."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    if with_plate:
        plate = _gradient(size, GRAD_TOP, GRAD_BOTTOM)
        plate.putalpha(_rounded_mask(size, int(size * 0.22)))
        img = Image.alpha_composite(img, plate)

    d = ImageDraw.Draw(img)
    # The S sits left of centre to leave room for the sound rings.
    cx, cy = size * 0.415, size / 2
    radius = size * 0.142          # radius of each bowl of the S
    stroke = size * 0.098

    # Sound rings to the right, thinner and translucent so they stay clearly
    # secondary to the letter. No caps: they should read as arcs, not dashes.
    for scale in (1.0, 1.42):
        _arc_with_caps(d, (cx, cy), radius * 2.05 * scale, -40, 40,
                       stroke * 0.34, (255, 255, 255, 120), caps=False)

    # The S: an upper bowl swept counter-clockwise, then a lower bowl swept
    # clockwise. They meet exactly at the centre, so the join is invisible.
    _arc_with_caps(d, (cx, cy - radius), radius, 88, 320, stroke, WHITE)
    _arc_with_caps(d, (cx, cy + radius), radius, 268, 140, stroke, WHITE)
    return img


def _load_font(size):
    for name in ("segoeuib.ttf", "seguisb.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_wordmark(height=320):
    """The mark beside the product name, for the README header."""
    mark_size = height
    gap = int(height * 0.28)
    font = _load_font(int(height * 0.52))

    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    box = probe.textbbox((0, 0), "Polyvox", font=font)
    text_w, text_h = box[2] - box[0], box[3] - box[1]

    img = Image.new("RGBA", (mark_size + gap + text_w + 8, height), (0, 0, 0, 0))
    img.alpha_composite(draw_mark(mark_size), (0, 0))

    # Brand indigo rather than a near-white: the wordmark has to stay legible
    # on a light README and a dark one, and this reads on both.
    d = ImageDraw.Draw(img)
    d.text((mark_size + gap - box[0], (height - text_h) / 2 - box[1]),
           "Polyvox", font=font, fill=(99, 102, 241, 255))
    return img


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    mark = draw_mark()

    ico = os.path.join(here, "icon.ico")
    mark.save(ico, format="ICO", sizes=[(s, s) for s in ICO_SIZES])
    print(f"Wrote {ico}")

    png = os.path.join(here, "logo.png")
    mark.resize((512, 512), Image.LANCZOS).save(png)
    print(f"Wrote {png}")

    # Tk can only scale a PhotoImage by whole-number factors, so the header
    # image is resampled properly here instead.
    small = os.path.join(here, "logo48.png")
    mark.resize((48, 48), Image.LANCZOS).save(small)
    print(f"Wrote {small}")

    word = os.path.join(here, "wordmark.png")
    draw_wordmark().save(word)
    print(f"Wrote {word}")


if __name__ == "__main__":
    main()
