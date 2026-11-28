# -*- coding: utf-8 -*-
"""Build the 1920x1080 podcast base frame from the ep07 studio picture "Jain Wisdom in the Studio" (1670x942, 16:9):
Muniraj on the left behind the carved desk, Harry on the right in the armchair, the golden Jain emblem plaque (swastika,
hand and wheel) on the wall between them above a plant in a gold pot, a mic stand in front of each man. There is no side
table in this picture. (The first ep07 build used "Jain Wisdom Podcast in Golden Light", 1670x941; its base frame is kept in
4-tools\\_logs\\ep07-base-frame-golden-light.png.)"""
from pathlib import Path

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "Jain Wisdom in the Studio.png"
DST = ROOT / "build" / "base-frame.png"

img = Image.open(SRC).convert("RGB")
w, h = img.size
scale = 1920 / w
new_h = round(h * scale)
img = img.resize((1920, new_h), Image.Resampling.LANCZOS)
top = max(0, (new_h - 1080) // 2)
img = img.crop((0, top, 1920, top + 1080))
img = ImageEnhance.Sharpness(img).enhance(1.05)
img.save(DST)
print(f"{DST} {img.size}")
