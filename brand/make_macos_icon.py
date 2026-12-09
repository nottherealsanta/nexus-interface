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
MARK_WIDTH = 0.54  # of the squircle's width
MARK_WEIGHT = 0.06  # of the icon's width
SERIF = True  # a single horizontal baseline serif on the left stem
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


def stroke_polygon(points: list[tuple[float, float]], half: float) -> list[tuple[float, float]]:
    """The outline of a thick polyline with mitered joins."""
    segments = []
    for a, b in zip(points, points[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        u = (dx / length, dy / length)
        segments.append((a, b, u, (-u[1], u[0])))

    def edge(segment, side):
        a, _, u, n = segment
        return ((a[0] + side * half * n[0], a[1] + side * half * n[1]), u)

    def meet(first, second):
        (a, d1), (b, d2) = first, second
        cross = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(cross) < 1e-9:
            return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        t = ((b[0] - a[0]) * d2[1] - (b[1] - a[1]) * d2[0]) / cross
        return (a[0] + d1[0] * t, a[1] + d1[1] * t)

    def side(sign):
        out = [edge(segments[0], sign)[0]]
        out += [meet(edge(segments[i - 1], sign), edge(segments[i], sign)) for i in range(1, len(segments))]
        a, b, u, n = segments[-1]
        out.append((b[0] + sign * half * n[0], b[1] + sign * half * n[1]))
        return out

    return side(1) + list(reversed(side(-1)))


def clip_y(poly: list[tuple[float, float]], y: float, above: bool) -> list[tuple[float, float]]:
    """Sutherland-Hodgman against one horizontal half-plane."""
    out = []
    for prev, cur in zip(poly, poly[1:] + poly[:1]):
        prev_in = prev[1] >= y if above else prev[1] <= y
        cur_in = cur[1] >= y if above else cur[1] <= y
        if prev_in:
            out.append(prev)
        if prev_in != cur_in:
            t = (y - prev[1]) / (cur[1] - prev[1])
            out.append((prev[0] + t * (cur[0] - prev[0]), y))
    return out


def mark(width: float, weight: float, serif: bool, scale: int = 1) -> Image.Image:
    """The brand mark as one geometric italic N. A mitered stroke is clipped to
    the top and baseline, so the diagonal joins the stems in crisp miters; an
    optional single horizontal serif sits flush on the left stem's baseline."""
    w, wt = width * scale, weight * scale
    height, slant = w * 0.88, w * 0.22
    half = wt / 2
    margin = wt * 2
    left = margin
    top, bottom = margin, margin + height
    left_top = left + slant
    right_bottom = left + w - slant
    polygon = stroke_polygon(
        [(left, bottom), (left_top, top), (right_bottom, bottom), (left + w, top)], half
    )
    polygon = clip_y(clip_y(polygon, top, above=True), bottom, above=False)

    serif_rect = None
    if serif:
        serif_rect = (left - wt * 0.95, bottom - wt, left + half, bottom)

    xs = [x for x, _ in polygon] + ([serif_rect[0], serif_rect[2]] if serif_rect else [])
    ys = [y for _, y in polygon] + ([serif_rect[1], serif_rect[3]] if serif_rect else [])
    min_x, max_x, min_y, max_y = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
    im = Image.new("RGBA", (math.ceil(max_x - min_x), math.ceil(max_y - min_y)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(x - min_x, y - min_y) for x, y in polygon], fill=INK)
    if serif_rect:
        d.rectangle(
            [serif_rect[0] - min_x, serif_rect[1] - min_y, serif_rect[2] - min_x, serif_rect[3] - min_y],
            fill=INK,
        )
    bbox = im.getbbox()
    im = im.crop(bbox) if bbox else im
    return im.resize((round(width), round(im.height * width / im.width)), Image.Resampling.BOX)


def optical_centre(im: Image.Image) -> tuple[float, float]:
    """Alpha-weighted centre, so the italic slant is balanced rather than the
    bounding box."""
    alpha = im.getchannel("A").resize((64, 64), Image.Resampling.BOX)
    px = alpha.load()
    total = sx = sy = 0
    for y in range(64):
        for x in range(64):
            v = px[x, y]
            sx += x * v
            sy += y * v
            total += v
    if not total:
        return im.width / 2, im.height / 2
    return (sx / total + 0.5) * im.width / 64, (sy / total + 0.5) * im.height / 64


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

    out = out.resize((size, size), Image.Resampling.BOX)
    logo = mark(size * BODY_FRAC * MARK_WIDTH, size * MARK_WEIGHT, SERIF, SS)
    cx, cy = optical_centre(logo)
    out.alpha_composite(logo, (round(size / 2 - cx), round(size / 2 - cy)))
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
