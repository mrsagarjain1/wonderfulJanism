# -*- coding: utf-8 -*-
"""Build the 1920x1080 podcast base frame from the ep09 studio picture "Jain Wisdom Podcast in Golden Light" (1670x942):
bearded Muniraj on the left, Harry on the right, a tree and a lantern, a mic stand in front of each man and a bare wall
between them (no plant in the middle). It is not the same picture as the ep07 file of the same name; ep07's final frame
is built from "Jain Wisdom in the Studio" (its first frame is kept in 4-tools\\_logs\\ep07-base-frame-golden-light.png)."""
from pathlib import Path

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "Temple Corridor Podcast Conversation.png"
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
