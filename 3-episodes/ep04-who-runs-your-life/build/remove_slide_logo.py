# -*- coding: utf-8 -*-
"""Remove the "Gemini Notebook" logo from every exported slide.

The logo sits in the bottom-right corner on plain paper. For each slide:
1. find dark ink pixels inside the logo region (they form the wordmark),
2. inpaint only those pixels with the surrounding paper colour and texture,
3. leave the rest of the slide untouched.

Writes build\\slides-clean\\slide-NN.png and a contact sheet build\\slides-clean\\_check.txt.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "build" / "slides"
DST = ROOT / "build" / "slides-clean"
DST.mkdir(parents=True, exist_ok=True)

# Logo region measured on the 1920x1080 exports (bottom-right corner).
X0, X1 = 1755, 1915
Y0, Y1 = 1040, 1072


def clean_one(path: Path) -> str:
    img = Image.open(path).convert("RGB")
    arr = np.asarray(img).astype(np.float32)

    # Paper reference: a clean strip just above the logo, same column range.
    ref = arr[Y0 - 26:Y0 - 6, X0:X1, :]
    base = np.median(ref, axis=(0, 1))

    region = arr[Y0:Y1, X0:X1, :].copy()
    # Ink pixels: much darker than the local paper colour.
    dist = np.linalg.norm(region - base, axis=2)
    mask = dist > 42.0
    if not mask.any():
        out = path.name + ": no logo pixels found"
        img.save(DST / path.name)
        return out

    # Fill logo pixels with the paper colour plus matched noise, then feather the edge.
    rng = np.random.default_rng(7)
    noise = rng.normal(0.0, 3.5, region.shape)
    fill = base[None, None, :] + noise
    region[mask] = fill[mask]
    arr[Y0:Y1, X0:X1, :] = region

    out_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    # Tiny blur only on the patched corner so the fill melts into the paper.
    corner = out_img.crop((X0 - 4, Y0 - 4, X1 + 4, Y1 + 4)).filter(ImageFilter.GaussianBlur(1.2))
    out_img.paste(corner, (X0 - 4, Y0 - 4))
    out_img.save(DST / path.name)
    return f"{path.name}: removed {int(mask.sum())} px"


def main():
    lines = []
    for p in sorted(SRC.glob("slide-*.png")):
        lines.append(clean_one(p))
    (DST / "_check.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
