#!/usr/bin/env python3
"""Generates assets/icon.png (1024) and assets/AppIcon.icns.

Visual language follows OpenCode brand guidelines:
- dark page/background #0C0C0C, no gradients or glows;
- ink #EEEEEE, ink 72% #AEAEAE, ink 28% #4B4B4B;
- border/decoration #2E2E2E, strong ink #FAFAFA;
- OpenCode mark kept at its 4:5 proportions with a quarter-width stroke.
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

import objc  # ruff: ignore[unused-import]
from AppKit import (
    NSBezierPath,
    NSBitmapImageFileTypePNG,
    NSBitmapImageRep,
    NSColor,
    NSDeviceRGBColorSpace,
    NSGraphicsContext,
    NSMakePoint,
    NSMakeRect,
    NSMakeSize,
)

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ICON_PNG = ASSETS / "icon.png"
ICONSET = ASSETS / "AppIcon.iconset"
ICNS = ASSETS / "AppIcon.icns"

# OpenCode "Making it look like OpenCode" palette (dark theme).
PAGE = (12, 12, 12)  # #0C0C0C
BORDER = (46, 46, 46)  # #2E2E2E
STRONG = (250, 250, 250)  # #FAFAFA
INK = (238, 238, 238)  # #EEEEEE (logo ink)
INK_28 = (75, 75, 75)  # #4B4B4B (logo inner shade)


def make_png() -> None:
    """Render the 1024px icon PNG following the OpenCode brand palette."""
    size = 1024
    rep = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, size, size, 8, 4, True, False, NSDeviceRGBColorSpace, 0, 0
    )
    rep.setSize_(NSMakeSize(size, size))
    ctx = NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.setCurrentContext_(ctx)

    def color(rgb: tuple[int, int, int], alpha: float = 1.0) -> Any:
        return NSColor.colorWithSRGBRed_green_blue_alpha_(
            rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0, alpha
        )

    # --- flat rounded-square container (macOS icon shape) ---
    inset, side, radius = 100.0, 824.0, 186.0
    bg = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
        NSMakeRect(inset, inset, side, side), radius, radius
    )
    color(PAGE).setFill()
    bg.fill()

    border = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
        NSMakeRect(inset + 2, inset + 2, side - 4, side - 4), radius - 2, radius - 2
    )
    border.setLineWidth_(4.0)
    color(BORDER).setStroke()
    border.stroke()

    # --- segmented usage gauge (pixel-block feel, butt caps, flat colors) ---
    center_x = center_y = 512.0
    gauge_radius = 300.0
    stroke = 62.0
    segment_count = 24
    used_segments = 15  # ~62.5% (5-hour window preview)
    start_angle = 210.0
    end_angle = -30.0
    step = (start_angle - end_angle) / segment_count
    # leave a crisp gap between segments (degrees)
    arc_len = gauge_radius * math.radians(abs(step))
    gap_deg = math.degrees(20.0 / gauge_radius)
    block_deg = abs(step) - gap_deg

    for i in range(segment_count):
        seg_start = start_angle - i * step
        seg_end = seg_start - block_deg if step > 0 else seg_start + block_deg
        path = NSBezierPath.bezierPath()
        path.appendBezierPathWithArcWithCenter_radius_startAngle_endAngle_clockwise_(
            NSMakePoint(center_x, center_y), gauge_radius, seg_start, seg_end, step > 0
        )
        path.setLineWidth_(stroke)
        path.setLineCapStyle_(0)  # butt: sharp block edges
        color(STRONG if i < used_segments else BORDER).setStroke()
        path.stroke()
    _ = arc_len

    # --- OpenCode mark: 4:5, stroke = 1/4 width, #EEEEEE frame + 28% inner shade ---
    mark_w, mark_h = 176.0, 220.0
    left = center_x - mark_w / 2.0
    bottom = center_y - mark_h / 2.0
    stroke_w = mark_w / 4.0  # 44
    hole_w = mark_w / 2.0  # 88
    hole_h = mark_h * 0.6  # 132
    hole_x = left + stroke_w
    hole_y = bottom + stroke_w

    frame = NSBezierPath.bezierPath()
    frame.setWindingRule_(1)  # even-odd
    frame.appendBezierPathWithRect_(NSMakeRect(left, bottom, mark_w, mark_h))
    frame.appendBezierPathWithRect_(NSMakeRect(hole_x, hole_y, hole_w, hole_h))
    color(INK).setFill()
    frame.fill()

    # inner shade: lower 2/3 of the inner rectangle
    inner_shade = NSBezierPath.bezierPathWithRect_(
        NSMakeRect(hole_x, hole_y, hole_w, hole_h * (2.0 / 3.0))
    )
    color(INK_28).setFill()
    inner_shade.fill()

    NSGraphicsContext.restoreGraphicsState()
    data = rep.representationUsingType_properties_(NSBitmapImageFileTypePNG, {})
    ASSETS.mkdir(parents=True, exist_ok=True)
    data.writeToFile_atomically_(str(ICON_PNG), True)


def make_icns() -> None:
    """Build assets/AppIcon.icns from assets/icon.png with sips and iconutil."""
    if ICONSET.exists():
        subprocess.run(["rm", "-rf", str(ICONSET)], check=True)
    ICONSET.mkdir(parents=True)
    sizes = {
        "icon_16x16.png": 16,
        "icon_16x16@2x.png": 32,
        "icon_32x32.png": 32,
        "icon_32x32@2x.png": 64,
        "icon_128x128.png": 128,
        "icon_128x128@2x.png": 256,
        "icon_256x256.png": 256,
        "icon_256x256@2x.png": 512,
        "icon_512x512.png": 512,
        "icon_512x512@2x.png": 1024,
    }
    for name, px in sizes.items():
        subprocess.run(
            [
                "sips",
                "-z",
                str(px),
                str(px),
                str(ICON_PNG),
                "--out",
                str(ICONSET / name),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    subprocess.run(
        ["iconutil", "-c", "icns", str(ICONSET), "-o", str(ICNS)], check=True
    )
    subprocess.run(["rm", "-rf", str(ICONSET)], check=True)


if __name__ == "__main__":
    make_png()
    make_icns()
    print(f"wrote {ICON_PNG}")
    print(f"wrote {ICNS}")
