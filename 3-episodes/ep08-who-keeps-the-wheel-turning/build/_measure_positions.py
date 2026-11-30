# -*- coding: utf-8 -*-
"""Scratch: draw a coordinate grid + trial boxes on the base frame to place overlays by eye.

Usage (workspace root): py -3.12 3-episodes\\ep08-who-keeps-the-wheel-turning\\build\\_measure_positions.py [crop x0 y0 x1 y1 scale]
Writes 4-tools\\_logs\\ep08-measure.png. Trial boxes: the pills (cyan), the caption zone (magenta) and the bar-panel
candidates in PANELS (gold); edit PANELS to try other places.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BUILD = Path(__file__).resolve().parent
img = Image.open(BUILD / "base-frame.png").convert("RGB")
d = ImageDraw.Draw(img, "RGBA")
f = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 18)

# grid every 100 px (every 50 px lightly)
for x in range(0, 1921, 50):
    d.line((x, 0, x, 1080), fill=(255, 255, 255, 95 if x % 100 == 0 else 38), width=1)
    if x % 100 == 0:
        d.text((x + 2, 2), str(x), font=f, fill=(255, 255, 0, 255))
for y in range(0, 1081, 50):
    d.line((0, y, 1920, y), fill=(255, 255, 255, 95 if y % 100 == 0 else 38), width=1)
    if y % 100 == 0:
        d.text((2, y + 2), str(y), font=f, fill=(255, 255, 0, 255))

# trial bar-panel positions (x0, y0, x1, y1, label)
PANELS = [
    (810, 880, 1110, 952, "A low 300x72"),
    (860, 440, 1060, 504, "B under emblem 200x64"),
]
for (x0, y0, x1, y1, lab) in PANELS:
    d.rectangle((x0, y0, x1, y1), outline=(235, 193, 101, 255), width=3)
    d.text((x0 + 4, y0 - 22), lab, font=f, fill=(235, 193, 101, 255))

# trial pills (cyan), bottom corners, 474x94 at y=980
for (x0, lab) in ((48, "Muni Shri Samatva Sagar Ji"), (1920 - 48 - 474, "Harry")):
    d.rectangle((x0, 980, x0 + 474, 980 + 94), outline=(0, 255, 255, 255), width=3)
    d.text((x0 + 8, 985), lab, font=f, fill=(0, 255, 255, 255))

# caption max extent (magenta): centred 960, 820 px wide, 2 lines around y1005
d.rectangle((960 - 410, 935, 960 + 410, 1075), outline=(255, 0, 255, 255), width=2)
d.ellipse((960 - 5, 1005 - 5, 960 + 5, 1005 + 5), fill=(255, 0, 255, 255))
d.text((960 - 400, 912), "caption max line 820 px @ (960,1005)", font=f, fill=(255, 0, 255, 255))

out = BUILD.parent.parent.parent / "4-tools" / "_logs" / "ep08-measure.png"
out.parent.mkdir(parents=True, exist_ok=True)
if len(sys.argv) >= 6 and sys.argv[1] == "crop":
    x0, y0, x1, y1 = (int(v) for v in sys.argv[2:6])
    scale = float(sys.argv[6]) if len(sys.argv) > 6 else 1.0
    img = img.crop((x0, y0, x1, y1))
    if scale != 1.0:
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.Resampling.LANCZOS)
img.save(out)
print(out, img.size)
