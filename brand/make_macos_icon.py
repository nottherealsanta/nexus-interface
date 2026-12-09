#!/usr/bin/env python3
"""Render the Nexus macOS app icon: `nexus-macos-1024.png` and `nexus.icns`.

Run from Prime: `cd nexus-core && uv run python ../interface/brand/make_macos_icon.py`
(or with any Python that has Pillow). Needs macOS's `iconutil` for the .icns.

The design follows Apple's macOS Big Sur+ icon grid: a transparent 1024 canvas, an
824x824 continuous-corner squircle centered in it, a near-black gradient with a
faint warm accent glow, a hairline inner rim, a soft drop shadow, and the brand
slash-N mark as a bold geometric italic N with `_` baseline feet.
"""
import math
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
SIZE = 1024
BODY = 824
RADIUS = 185.4  # 22.5% of the body, Apple's macOS icon radius
SMOOTHING = 0.6  # Figma's continuous-corner smoothing (Apple-like squircle)
BODY_FRAC = BODY / SIZE
SS = 4  # supersampling of the master render
TOP = (45, 45, 51, 255)  # #2d2d33
BOTTOM = (10, 10, 12, 255)  # #0a0a0c
ACCENT = (232, 164, 110)  # interface/theme.toml interactive.accent
GLOW = 30  # peak alpha of the warm accent glow (0-255)
MARK_WIDTH = 0.58  # of the squircle's width
MARK_WEIGHT = 0.07  # of the icon's width
SMALL_MARK_WIDTH = 0.70  # small icons give the mark more room so it stays legible
SMALL_MARK_WEIGHT = 0.07
INK = (244, 244, 245, 255)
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


def figma_corner(radius: float, smoothing: float, budget: float) -> dict[str, float]:
    """The cubic/arc constants behind Figma's corner-smoothing path: a continuous
    rounded rectangle with a straight edge, two cubic blends and a shallow arc."""
    p = (1 + smoothing) * radius
    smoothing = min(smoothing, budget / radius - 1)
    p = min(p, budget)
    arc_measure = 90 * (1 - smoothing)
    arc_length = math.sin(math.radians(arc_measure / 2)) * radius * math.sqrt(2)
    p3_to_p4 = radius * math.tan(math.radians((90 - arc_measure) / 4))
    beta = 45 * smoothing
    c = p3_to_p4 * math.cos(math.radians(beta))
    d = c * math.tan(math.radians(beta))
    b = (p - arc_length - c - d) / 3
    return {
        "a": 2 * b,
        "b": b,
        "c": c,
        "d": d,
        "p": p,
        "arc": arc_length,
        "radius": radius,
        "beta": beta,
        "arc_measure": arc_measure,
    }


def cubic(p0, p1, p2, p3, steps=32):
    out = []
    for i in range(1, steps + 1):
        t = i / steps
        u = 1 - t
        out.append(
            (
                u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0],
                u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1],
            )
        )
    return out


def arc(cx, cy, radius, start, end, steps=24):
    return [
        (cx + radius * math.cos(start + (end - start) * i / steps), cy + radius * math.sin(start + (end - start) * i / steps))
        for i in range(1, steps + 1)
    ]


def body_points(canvas: float) -> list[tuple[float, float]]:
    """A square continuous-corner squircle, scaled to a `canvas`-pixel render."""
    scale = canvas / SIZE
    body = BODY * scale
    margin = (canvas - body) / 2
    r = RADIUS * scale
    q = figma_corner(r, SMOOTHING, body / 2)
    a, b, c, d, p, ar, beta, am = (q[k] for k in ("a", "b", "c", "d", "p", "arc", "beta", "arc_measure"))
    S = body
    points = [(S - p, 0.0)]
    cur = points[-1]

    def add_rel(pts):
        nonlocal cur
        points.extend((cur[0] + x, cur[1] + y) for x, y in pts)
        cur = points[-1]

    def add_abs(pts):
        nonlocal cur
        points.extend(pts)
        cur = points[-1]

    def add_line(pt):
        nonlocal cur
        points.append(pt)
        cur = pt

    # top-right
    add_rel(cubic((0, 0), (a, 0), (a + b, 0), (a + b + c, d)))
    add_abs(arc(S - r, r, r, math.radians(-(beta + am)), math.radians(-beta)))
    add_rel(cubic((0, 0), (d, c), (d, b + c), (d, a + b + c)))
    add_line((S, S - p))
    # bottom-right
    add_rel(cubic((0, 0), (0, a), (0, a + b), (-d, a + b + c)))
    add_abs(arc(S - r, S - r, r, math.radians(beta), math.radians(beta + am)))
    add_rel(cubic((0, 0), (-c, d), (-(b + c), d), (-(a + b + c), d)))
    add_line((p, S))
    # bottom-left
    add_rel(cubic((0, 0), (-a, 0), (-(a + b), 0), (-(a + b + c), -d)))
    add_abs(arc(r, S - r, r, math.radians(180 - beta - am), math.radians(180 - beta)))
    add_rel(cubic((0, 0), (-d, -c), (-d, -(b + c)), (-d, -(a + b + c))))
    add_line((0, p))
    # top-left
    add_rel(cubic((0, 0), (0, -a), (0, -(a + b)), (d, -(a + b + c))))
    add_abs(arc(r, r, r, math.radians(180 + beta), math.radians(180 + beta + am)))
    add_rel(cubic((0, 0), (c, -d), (b + c, -d), (a + b + c, -d)))
    return [(x + margin, y + margin) for x, y in points]


def mark(width: float, weight: float) -> Image.Image:
    """The brand mark as a geometric italic N with the slash's own slant. Three
    parallelograms (two parallel slanted bars and the diagonal) fill as one
    shape; short horizontal `_` feet sit at the bottom of each bar."""
    height = width * 0.88
    slant = width * 0.22
    foot = weight * 0.95
    margin = weight * 1.1
    left = margin + foot
    top, bottom = margin, margin + height
    left_top = left + slant
    right_bottom = left + width - slant
    # Horizontal cut widths keep the perpendicular stroke weight `weight`.
    stem = weight / math.cos(math.atan2(slant, height))
    # The diagonal cuts horizontally at the same width as the bars, so its
    # edges land exactly on theirs (no ledge at the joins).
    diagonal = stem
    im = Image.new("RGBA", (round(width + foot + 2 * margin), round(height + 2 * margin)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x in (left, right_bottom):
        d.polygon(
            [
                (x - stem / 2, bottom),
                (x + stem / 2, bottom),
                (x + slant + stem / 2, top),
                (x + slant - stem / 2, top),
            ],
            fill=INK,
        )
    d.polygon(
        [
            (left_top - diagonal / 2, top),
            (left_top + diagonal / 2, top),
            (right_bottom + diagonal / 2, bottom),
            (right_bottom - diagonal / 2, bottom),
        ],
        fill=INK,
    )
    for x in (left, right_bottom):
        d.rectangle([x - foot, bottom - weight / 2, x + stem / 2, bottom + weight / 2], fill=INK)
    bbox = im.getbbox()
    return im.crop(bbox) if bbox else im


def gradient(canvas: int) -> Image.Image:
    im = Image.new("RGBA", (canvas, canvas))
    d = ImageDraw.Draw(im)
    for y in range(canvas):
        t = y / (canvas - 1)
        d.line([(0, y), (canvas, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM)))
    alpha = Image.radial_gradient("L").resize((canvas, canvas), Image.Resampling.BICUBIC).point(
        lambda v: round((1 - v / 255) ** 1.7 * GLOW)
    )
    glow = Image.new("RGBA", (canvas, canvas), ACCENT + (0,))
    glow.putalpha(alpha)
    glow = glow.transform((canvas, canvas), Image.Transform.AFFINE, (1, 0, 0, 0, 1, canvas * 0.06))
    im.alpha_composite(glow)
    return im


def icon(size: int) -> Image.Image:
    # Fourteen one-pixel columns cannot fit a 16-pixel squircle: scale the 32-pixel
    # icon down so the mark stays a recognisable grey N instead of a white blob.
    if size == 16:
        return icon(32).resize((16, 16), Image.Resampling.BOX)
    canvas = size * SS
    points = body_points(canvas)
    mask = Image.new("L", (canvas, canvas), 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)

    layer = gradient(canvas)
    layer.putalpha(mask)

    rim_width = 2 if size >= 512 else 1
    rim = Image.new("L", (canvas, canvas), 0)
    ImageDraw.Draw(rim).line(points + points[:1], fill=70, width=rim_width * SS, joint="curve")
    rim = rim.filter(ImageFilter.GaussianBlur(rim_width * SS * 0.45))
    rim = ImageChops.multiply(rim, mask)
    rim_layer = Image.new("RGBA", (canvas, canvas), (255, 255, 255, 255))
    rim_layer.putalpha(rim)
    layer.alpha_composite(rim_layer)

    shadow_mask = Image.new("L", (canvas, canvas), 0)
    offset = max(1.0, 11 * size / SIZE) * SS
    ImageDraw.Draw(shadow_mask).polygon([(x, y + offset) for x, y in points], fill=255)
    shadow_mask = shadow_mask.filter(ImageFilter.GaussianBlur(max(1.0, 20 * size / SIZE) * SS))
    shadow_mask = shadow_mask.point(lambda v: round(v * 0.32))
    shadow = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 255))
    shadow.putalpha(shadow_mask)
    out = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    out.alpha_composite(shadow)
    out.alpha_composite(layer)

    if size >= 128:
        logo = mark(size * BODY_FRAC * MARK_WIDTH * SS, size * MARK_WEIGHT * SS)
        out.alpha_composite(logo, (round(canvas / 2 - logo.width / 2), round(canvas / 2 - logo.height / 2)))
        return out.resize((size, size), Image.Resampling.BOX)

    # Small icons draw the mark after downsampling so its edges stay crisp.
    out = out.resize((size, size), Image.Resampling.BOX)
    logo = mark(size * BODY_FRAC * SMALL_MARK_WIDTH, max(1, round(size * SMALL_MARK_WEIGHT)))
    out.alpha_composite(logo, (round((size - logo.width) / 2), round((size - logo.height) / 2)))
    return out


def main() -> None:
    images = {s: icon(s) for s in {s for s, _ in ICONSET}}
    images[1024].save(HERE / "nexus-macos-1024.png")
    with tempfile.TemporaryDirectory(prefix="nexus.", suffix=".iconset") as tmp:
        for size, name in ICONSET:
            images[size].save(Path(tmp) / name)
        subprocess.run(["iconutil", "-c", "icns", "-o", str(HERE / "nexus.icns"), tmp], check=True)
    print(f"wrote {HERE / 'nexus-macos-1024.png'} and {HERE / 'nexus.icns'}")


if __name__ == "__main__":
    main()
