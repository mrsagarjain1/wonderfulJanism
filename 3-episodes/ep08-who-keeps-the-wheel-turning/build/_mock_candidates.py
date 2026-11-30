# -*- coding: utf-8 -*-
"""Scratch: compose candidate waveform placements on the ep08 base frame, with the pills and a sample two-line caption,
so the layout can be judged by eye before any render. Writes 4-tools\\_logs\\ep08-mock-<name>.png (cropped to the lower
centre) for every candidate in CANDIDATES. Nothing here is used by the render.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_voice_bars as mvb  # noqa: E402

BUILD = Path(__file__).resolve().parent
OUT = BUILD.parent.parent.parent / "4-tools" / "_logs"

# name: (panel box x0,y0,x1,y1; bar count). The bar layer is derived from the bar count exactly as make_voice_bars lays it out:
# width = 2 * FIRST_BAR + BAR_PITCH * (count - 1) rounded up, height 56; the panel is 15 px wider each side and 8 px taller each side.
CANDIDATES = {
    "y852": (16, 852),       # (bar count, panel top y); centred between the poles (x 990) on the new "in the Studio" frame
    "y866": (16, 866),
    "y836": (16, 836),
    "y800": (16, 800),
}
CENTER_X = {"y852": 990, "y866": 990, "y836": 990, "y800": 990}

base = Image.open(BUILD / "base-frame.png").convert("RGBA")
tags = Image.open(BUILD / "video-assets" / "tags.png").convert("RGBA")
font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 58)


def band():
    canvas = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    grad = Image.new("L", (1, 210), 0)
    for i in range(210):
        grad.putpixel((0, i), int(120 * (i / 209) ** 1.4))
    b = Image.new("RGBA", (1920, 210), (4, 3, 10, 0))
    b.putalpha(grad.resize((1920, 210)))
    canvas.alpha_composite(b, (0, 870))
    return canvas


def compose(name):
    count, top = CANDIDATES[name]
    cx = CENTER_X[name]
    mvb.BAR_COUNT = count
    mvb.HALF = count // 2
    width = int(np.ceil(2 * mvb.FIRST_BAR + mvb.BAR_PITCH * (count - 1)))
    height = 56
    mvb.MASK_BOX = (0, 0, width, height)
    px0 = round(cx - (width + 30) / 2)
    panel = (px0, top, px0 + width + 30, top + height + 16)
    mask = (px0 + 15, top + 8, width, height)

    frame = base.copy()
    frame.alpha_composite(band())
    shadow = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((panel[0] + 4, panel[1] + 8, panel[2] + 4, panel[3] + 8), 30, fill=(0, 0, 0, 140))
    frame.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(12)))
    ImageDraw.Draw(frame).rounded_rectangle(panel, 30, fill=(20, 11, 34, 232), outline=(235, 193, 101, 235), width=3)
    frame.alpha_composite(tags)

    half = count // 2
    k = np.arange(half)
    profile = 0.38 + 0.62 * np.exp(-0.5 * (k / (0.5 * half)) ** 2)
    level = 0.75 * profile * mvb.BAR_MAX_HALF
    lengths = np.concatenate([level[::-1], level])[None, :]
    shape = mvb.draw_frames(lengths)[0]
    gold = Image.new("RGBA", (width, height), (0xEB, 0xC1, 0x65, 255))
    gold.putalpha(Image.fromarray(shape, "L"))
    frame.alpha_composite(gold, (mask[0], mask[1]))

    d = ImageDraw.Draw(frame)
    lines = ["That is why you can never lose anything", "that was truly yours, my friend."]
    y0 = 1005 - 70 * len(lines) / 2 + 35
    for i, text in enumerate(lines):
        w = font.getlength(text)
        d.text((960 - w / 2, y0 + i * 70), text, font=font, fill=(255, 255, 255, 255), anchor="lm", stroke_width=5, stroke_fill=(0, 0, 0, 255))
    crop = frame.convert("RGB").crop((540, 560, 1380, 1080))
    crop.save(OUT / f"ep08-bg-mock-{name}.png")
    return f"{name}: bars {count}, bar layer {width}x{height}, panel {panel}, mask {mask}"


report = [compose(n) for n in CANDIDATES]
# a contact sheet of all candidates side by side (each 840x520)
sheet = Image.new("RGB", (840 * 2, 520 * 2))
for i, n in enumerate(CANDIDATES):
    sheet.paste(Image.open(OUT / f"ep08-bg-mock-{n}.png"), ((i % 2) * 840, (i // 2) * 520))
sheet.save(OUT / "ep08-bg-mock-sheet.png")
(OUT / "ep08-bg-mock-report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
print("\n".join(report))
