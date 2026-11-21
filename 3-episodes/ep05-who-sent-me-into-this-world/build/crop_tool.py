# -*- coding: utf-8 -*-
"""Crop and enlarge part of a picture for a close look (QA only, writes one PNG).

Usage (workspace root): py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\crop_tool.py SRC DST X0 Y0 X1 Y1 [SCALE]
"""
import sys

from PIL import Image

src, dst = sys.argv[1], sys.argv[2]
x0, y0, x1, y1 = (int(v) for v in sys.argv[3:7])
scale = float(sys.argv[7]) if len(sys.argv) > 7 else 1.0
img = Image.open(src).convert("RGB").crop((x0, y0, x1, y1))
if scale != 1.0:
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.Resampling.LANCZOS)
img.save(dst)
print(dst, img.size)
