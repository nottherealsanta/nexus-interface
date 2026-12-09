#!/usr/bin/env python3
"""Render the Nexus macOS app icon: `nexus-macos-1024.png` and `nexus.icns`.

Run from Prime: `cd nexus-core && uv run python ../interface/brand/make_macos_icon.py`
(or with any Python that has Pillow). Needs macOS's `iconutil` for the .icns.

The design follows Apple's macOS Big Sur+ icon grid: a transparent 1024 canvas, an
824x824 rounded squircle centered in it, a near-black vertical gradient, a faint
inner rim, a soft drop shadow, and the brand slash-N mark from make_icons.py.
Large sizes use the font's mark; small sizes use make_icons.grid, whose one-pixel
marks stay crisp where the font's strokes would fade away.
"""
import math
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from make_icons import ART, FONT, INK, grid

HERE = Path(__file__).resolve().parent
SIZE = 1024
BODY = 824
BODY_FRAC = BODY / SIZE
SQUIRCLE = 5.0  # continuous-corner superellipse: |x|^n + |y|^n = 1
SS = 4  # supersampling of the master render
TOP = (42, 42, 46, 255)  # #2a2a2e
BOTTOM = (12, 12, 14, 255)  # #0c0c0e
MARK_WIDTH = 0.6  # of the squircle's width
GRID_MAX = 128  # icons at or below this size draw the mark on the pixel grid
ICONSET = (
    (16, "icon_16x16.png"),
    (32, "icon_16x16@2x.png"),
    (32, "icon_32x32.png"),
    (64, "icon_32x32@2x.png"),
    (128, "icon_128x128.png"),
    (256, "icon_128x128@2x.png"),
    (256, "icon_256x256.png"),
    (512, "icon_256x256@2x.png"),
    (512, "icon_512x512.png"),
    (1024, "icon_512x512@2x.png"),
)


def squircle(cx: float, cy: float, half: float, steps: int = 2048) -> list[tuple[float, float]]:
    """Points on a superellipse; n=5 puts the 45-degree corner where a rounded
    rectangle of radius ~0.225 * width does, which is Apple's icon silhouette."""
    points = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        c, s = math.cos(t), math.sin(t)
        x = math.copysign(abs(c) ** (2 / SQUIRCLE), c)
        y = math.copysign(abs(s) ** (2 / SQUIRCLE), s)
        points.append((cx + half * x, cy + half * y))
    return points


def mark(width: float) -> Image.Image:
    """The slash-N mark from the font, cropped to its ink and scaled to `width`."""
    em = 450
    font = ImageFont.truetype(str(FONT), em)
    advance = font.getlength("_")
    line = em * 1.15
    cols = max(len(row) for row in ART)
    im = Image.new("RGBA", (int(cols * advance + em), int(len(ART) * line + em)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0 = (im.width - cols * advance) / 2
    y0 = (im.height - line * len(ART)) / 2
    for r, row in enumerate(ART):
        for c, ch in enumerate(row):
            if ch != " ":
                d.text((x0 + c * advance, y0 + r * line), ch, font=font, fill=INK)
    bbox = im.getbbox()
    if bbox is None:
        raise RuntimeError("the mark rendered empty; is the Monaspace font present?")
    im = im.crop(bbox)
    height = round(im.height * width / im.width)
    return im.resize((round(width), height), Image.Resampling.LANCZOS)


def body_layer(size: int, scale: int) -> tuple[Image.Image, Image.Image]:
    """The squircle with its gradient, rim and shadow, rendered at `size * scale`
    pixels, plus the squircle mask at the same resolution."""
    big = size * scale
    half = big * BODY_FRAC / 2
    points = squircle(big / 2, big / 2, half)

    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)

    gradient = Image.new("RGBA", (big, big))
    gd = ImageDraw.Draw(gradient)
    for y in range(big):
        t = y / (big - 1)
        gd.line([(0, y), (big, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM)))
    layer = gradient.copy()
    layer.putalpha(mask)

    if size >= 128:
        rim_width = 2 if size >= 512 else 1  # output pixels; keep it hairline when small
        rim = Image.new("L", (big, big), 0)
        ImageDraw.Draw(rim).line(points + points[:1], fill=70, width=rim_width * scale, joint="curve")
        rim = ImageChops.multiply(rim.filter(ImageFilter.GaussianBlur(rim_width * scale * 0.45)), mask)
        rim_layer = Image.new("RGBA", (big, big), (255, 255, 255, 255))
        rim_layer.putalpha(rim)
        layer.alpha_composite(rim_layer)

        shadow_mask = Image.new("L", (big, big), 0)
        offset = max(1.0, 11 * size / SIZE) * scale
        ImageDraw.Draw(shadow_mask).polygon([(x, y + offset) for x, y in points], fill=255)
        shadow_mask = shadow_mask.filter(ImageFilter.GaussianBlur(max(1.0, 20 * size / SIZE) * scale))
        shadow_mask = shadow_mask.point(lambda v: round(v * 0.32))
        shadow = Image.new("RGBA", (big, big), (0, 0, 0, 255))
        shadow.putalpha(shadow_mask)
        canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        canvas.alpha_composite(shadow)
        canvas.alpha_composite(layer)
    else:
        canvas = layer
    return canvas, mask


def font_icon() -> Image.Image:
    """The 1024 master with the font's mark."""
    canvas, _ = body_layer(SIZE, SS)
    logo = mark(BODY * MARK_WIDTH * SS)
    canvas.alpha_composite(logo, (round(canvas.width / 2 - logo.width / 2), round(canvas.height / 2 - logo.height / 2)))
    # A box filter is the right downsample for a hard-edged mask: LANCZOS ringing
    # leaves a transparent ring around the squircle at small sizes.
    return canvas.resize((SIZE, SIZE), Image.Resampling.BOX)


def small(size: int) -> Image.Image:
    """A pixel-grid icon at `size`: the mark is one-pixel lines, so it downsamples
    to a legible shape instead of fading out."""
    canvas, mask = body_layer(size, SS)
    canvas = canvas.resize((size, size), Image.Resampling.BOX)
    mask = mask.resize((size, size), Image.Resampling.BOX)
    cell = max(16, round(size * BODY_FRAC * MARK_WIDTH) + 2)
    logo = grid(cell, False)
    logo.putalpha(ImageChops.multiply(logo.getchannel("A"), mask))
    canvas.alpha_composite(logo, ((size - cell) // 2, (size - cell) // 2))
    return canvas


def icon(size: int, base: Image.Image) -> Image.Image:
    if size > GRID_MAX:
        return base.resize((size, size), Image.Resampling.BOX)
    # The grid mark cannot fit a 16-pixel body at one pixel per cell; the 32-pixel
    # icon scaled down keeps the proportions and still reads as the mark.
    if size == 16:
        return small(32).resize((size, size), Image.Resampling.BOX)
    return small(size)


def main() -> None:
    base = font_icon()
    sizes = {s for s, _ in ICONSET} | {SIZE}
    images = {s: icon(s, base) for s in sizes}
    base.save(HERE / "nexus-macos-1024.png")
    with tempfile.TemporaryDirectory(prefix="nexus.", suffix=".iconset") as tmp:
        for size, name in ICONSET:
            images[size].save(Path(tmp) / name)
        subprocess.run(["iconutil", "-c", "icns", "-o", str(HERE / "nexus.icns"), tmp], check=True)
    print(f"wrote {HERE / 'nexus-macos-1024.png'} and {HERE / 'nexus.icns'}")


if __name__ == "__main__":
    main()
