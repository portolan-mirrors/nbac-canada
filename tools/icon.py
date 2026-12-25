#!/usr/bin/env python3
"""Draw the catalog icon as a 64 px PNG: overlapping burn scars in the
fire-year style's colours on a dark forest green, oldest palest.

No NRCan logo or Government of Canada symbol (the licence grants no right to
use them). stac-js rejects SVG icons, hence PNG.

    python3 tools/icon.py
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nbac  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "catalog" / "_assets" / "icon.png"
S = 256  # drawn at 4x, saved at 64 px
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=48, fill=255)
img.paste(Image.new("RGBA", (S, S), "#1f3b2c"), (0, 0), mask)
d = ImageDraw.Draw(img)
# One irregular scar per decade, drifting north-east, newest on top.
for i, (_lo, colour) in enumerate(nbac.YEAR_STEPS):
    cx, cy = 70 + i * 24, 180 - i * 22
    r = 62 - i * 4
    pts = [(cx - r, cy), (cx - r // 2, cy - r), (cx + r // 3, cy - r + 10), (cx + r, cy - r // 3),
           (cx + r - 8, cy + r // 2), (cx + r // 4, cy + r), (cx - r // 2, cy + r - 12)]
    d.polygon(pts, fill=colour, outline="#3a1500")
img.resize((64, 64), Image.LANCZOS).save(OUT)
print(OUT)
