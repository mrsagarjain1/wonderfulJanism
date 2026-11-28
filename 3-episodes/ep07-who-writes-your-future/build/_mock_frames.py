# -*- coding: utf-8 -*-
"""Scratch: compose what the render will show, from the real assets, to check placement before a long render.

Writes (in 4-tools\\_logs):
  ep07-bg-mock-podcast.png        base + panel + tags + a static bar frame + a two-line XL caption
  ep07-bg-mock-slide.png          the same podcast screen with slide-02 laid over it (the pills must not show through)
  ep07-bg-mock-slide-corner.png   bottom-left 700x260 of the slide mock, 2x (ghost-pill check)
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_voice_bars as mvb  # noqa: E402

BUILD = Path(__file__).resolve().parent
ASSETS = BUILD / "video-assets"
OUT = BUILD.parent.parent.parent / "4-tools" / "_logs"
OUT.mkdir(parents=True, exist_ok=True)

base = Image.open(BUILD / "base-frame.png").convert("RGBA")
panel = Image.open(ASSETS / "lower-overlay.png").convert("RGBA")
tags = Image.open(ASSETS / "tags.png").convert("RGBA")

frame = base.copy()
frame.alpha_composite(panel)
frame.alpha_composite(tags)

# a static bar frame: a hill, loud in the middle, as in speech
half = mvb.BAR_COUNT // 2
k = np.arange(half)
profile = 0.38 + 0.62 * np.exp(-0.5 * (k / (0.5 * half)) ** 2)
level = 0.75 * profile * mvb.BAR_MAX_HALF
lengths = np.concatenate([level[::-1], level])[None, :]
shape = mvb.draw_frames(lengths)[0]                         # (h, w) uint8
gold = Image.new("RGBA", (mvb.MASK_BOX[2], mvb.MASK_BOX[3]), (0xEB, 0xC1, 0x65, 255))
gold.putalpha(Image.fromarray(shape))
frame.alpha_composite(gold, (mvb.MASK_BOX[0], mvb.MASK_BOX[1]))

podcast = frame.copy()
# sample caption: PIL 58 px measures what libass draws at Arial Bold 64; outline 5 px black
font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 58)
d = ImageDraw.Draw(podcast)
lines = ["That is why you can never lose anything", "that was truly yours, my friend."]
line_h = 70
y0 = 1005 - line_h * len(lines) / 2 + line_h / 2
for i, text in enumerate(lines):
    w = font.getlength(text)
    d.text((960 - w / 2, y0 + i * line_h), text, font=font, fill=(255, 255, 255, 255), anchor="lm",
           stroke_width=5, stroke_fill=(0, 0, 0, 255))
podcast.convert("RGB").save(OUT / "ep07-bg-mock-podcast.png")

slide = Image.open(ASSETS / "slide-02-layout.png").convert("RGBA")
over = frame.copy()
over.alpha_composite(slide)
over.convert("RGB").save(OUT / "ep07-bg-mock-slide.png")
over.convert("RGB").crop((0, 880, 700, 1080)).resize((1400, 400), Image.Resampling.LANCZOS).save(OUT / "ep07-bg-mock-slide-corner.png")

# numeric ghost check, over EVERY slide layout: the slide screen must equal the slide layout exactly where the pills were
worst = 0
for n in range(1, 14):
    lay = Image.open(ASSETS / f"slide-{n:02d}-layout.png").convert("RGBA")
    scr = frame.copy()
    scr.alpha_composite(lay)
    diff = np.abs(np.asarray(scr.convert("RGB")).astype(int) - np.asarray(lay.convert("RGB")).astype(int))
    worst = max(worst, int(diff.max()))
    print(f"slide {n:2d}: max abs diff over the whole frame {int(diff.max())}  pill-left {int(diff[980:1074, 48:522].max())}  "
          f"pill-right {int(diff[980:1074, 1398:1872].max())}  panel {int(diff[mvb.PANEL_BOX[1]:mvb.PANEL_BOX[3], mvb.PANEL_BOX[0]:mvb.PANEL_BOX[2]].max())}")
print("WORST over 13 slides:", worst)
print("panel box", mvb.PANEL_BOX, "mask box", mvb.MASK_BOX, "bars", mvb.BAR_COUNT)
