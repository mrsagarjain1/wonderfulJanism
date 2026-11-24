# -*- coding: utf-8 -*-
"""Build the 1920x1080 podcast base frame from the ep06 studio picture (1672x941, 16:9): Muniraj on the left behind the
carved desk, Harry on the right in the armchair, the lotus wall and the round side table between them."""
from pathlib import Path

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "Spiritual Podcast Conversation in Warm Studio.png"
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
