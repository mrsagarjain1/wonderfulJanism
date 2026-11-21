# -*- coding: utf-8 -*-
"""Contact sheets of the exported ep05 slides (3 x 3 cells of 640x360), to choose slide anchors by eye.

Writes build\\slides-contact-1.png (slides 1-9) and build\\slides-contact-2.png (slides 10-14).
Run from the workspace root: py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\contact_sheet.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BUILD = Path(__file__).resolve().parent
SRC = BUILD / "slides"
FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 34)
CELL_W, CELL_H = 640, 360


def sheet(numbers, target):
    canvas = Image.new("RGB", (CELL_W * 3, CELL_H * 3), (30, 30, 30))
    for idx, num in enumerate(numbers):
        img = Image.open(SRC / f"slide-{num:02d}.png").convert("RGB").resize((CELL_W - 6, CELL_H - 6), Image.Resampling.LANCZOS)
        x, y = (idx % 3) * CELL_W + 3, (idx // 3) * CELL_H + 3
        canvas.paste(img, (x, y))
        d = ImageDraw.Draw(canvas)
        d.rectangle((x, y, x + 62, y + 44), fill=(200, 30, 30))
        d.text((x + 8, y + 3), f"{num}", font=FONT, fill=(255, 255, 255))
    canvas.save(target)
    print(target)


if __name__ == "__main__":
    sheet(range(1, 10), BUILD / "slides-contact-1.png")
    sheet(range(10, 15), BUILD / "slides-contact-2.png")
