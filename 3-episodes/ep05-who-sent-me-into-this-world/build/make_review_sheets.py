# -*- coding: utf-8 -*-
"""Contact sheets of stills from a rendered ep05 video, to check slide timing against the captions by eye.

Usage (workspace root):
  py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\make_review_sheets.py VIDEO OUT_PREFIX T1 T2 T3 ...
Each sheet holds up to 6 stills (2 columns x 3 rows, 960x540 each), labelled with their time. Writes OUT_PREFIX-1.png, -2.png ...
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

video, prefix = sys.argv[1], sys.argv[2]
times = [float(t) for t in sys.argv[3:]]
font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 30)
tmp = Path(prefix).parent / "_review_tmp.png"
CELL_W, CELL_H = 960, 540


def mmss(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


for sheet_no, start in enumerate(range(0, len(times), 6), 1):
    batch = times[start:start + 6]
    rows = (len(batch) + 1) // 2
    canvas = Image.new("RGB", (CELL_W * 2, CELL_H * rows), (30, 30, 30))
    for i, t in enumerate(batch):
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", video,
                        "-frames:v", "1", str(tmp)], check=True)
        img = Image.open(tmp).convert("RGB").resize((CELL_W - 4, CELL_H - 4), Image.Resampling.LANCZOS)
        x, y = (i % 2) * CELL_W + 2, (i // 2) * CELL_H + 2
        canvas.paste(img, (x, y))
        d = ImageDraw.Draw(canvas)
        d.rectangle((x, y, x + 150, y + 40), fill=(200, 30, 30))
        d.text((x + 8, y + 3), mmss(t), font=font, fill=(255, 255, 255))
    out = f"{prefix}-{sheet_no}.png"
    canvas.save(out)
    print(out)
if tmp.exists():
    tmp.unlink()
