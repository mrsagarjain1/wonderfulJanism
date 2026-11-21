# -*- coding: utf-8 -*-
"""Remove the "Gemini Notebook" logo from every exported ep05 slide (rebuild the corner it sits on).

The logo is a translucent pill at x 1761-1916, y 1037-1072 on the 1920x1080 export. Unlike the ep04 deck, the
ep05 slides are torn paper on a white page, and the pill straddles the paper's bottom-right corner: painting
only the dark letters (the ep04 method) leaves a beige box with ghost letters on the white margin, and pasting
paper from elsewhere leaves a visible seam because the paper darkens towards its corner.

So the corner is rebuilt per slide with Poisson cloning:
1. measure where the paper ends: its right edge (rows 1004-1030, above the pill) and its bottom edge
   (columns 1690-1750, left of the pill);
2. inside the pill's box, the part that is paper gets the grain of the clean paper 170 px further left (same
   rows), while the tone is solved from the real pixels above and to the left of the box, so no seam shows
   (Dirichlet on the top and left sides, free on the right and bottom, which are the torn edges);
3. the rest of the box (the white page) is painted white, and the paper/white boundary is feathered by under
   one pixel.

Writes build\\slides-clean\\slide-NN.png and a report build\\slides-clean\\_check.txt.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "build" / "slides"
DST = ROOT / "build" / "slides-clean"
DST.mkdir(parents=True, exist_ok=True)

BOX_X0, BOX_X1 = 1752, 1920        # region that is rebuilt (the pill is x 1761-1916)
BOX_Y0, BOX_Y1 = 1032, 1080        # (the pill is y 1037-1072)
DONOR_SHIFT = 170
PAPER_BELOW = 236                  # a pixel whose darkest channel is below this is paper or ink; the page is white
ITERATIONS = 4000


def poisson_fill(arr, region, x0, y0, shift):
    """Tone from the ring above and left of the box, grain from the donor `shift` px to the left."""
    h, w = region.shape
    tgt = np.zeros((h + 2, w + 2, 3), np.float32)
    gui = np.zeros((h + 2, w + 2, 3), np.float32)
    tgt[0:h + 1, 0:w + 1] = arr[y0 - 1:y0 + h, x0 - 1:x0 + w]
    gui[0:h + 1, 0:w + 1] = arr[y0 - 1:y0 + h, x0 - 1 - shift:x0 + w - shift]
    valid = np.zeros((h + 2, w + 2), bool)
    valid[0, 0:w + 1] = True                     # ring above the box
    valid[0:h + 1, 0] = True                     # ring left of the box
    valid[1:h + 1, 1:w + 1] = region
    ring = valid.copy()
    ring[1:h + 1, 1:w + 1] = False
    offset = (tgt[ring] - gui[ring]).mean(axis=0)
    inner = (slice(1, h + 1), slice(1, w + 1))
    f = tgt.copy()
    f[inner] = np.where(region[..., None], gui[inner] + offset, f[inner])

    steps = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    gp = gui[inner]
    valids, guides = [], []
    for dy, dx in steps:
        sl = (slice(1 + dy, h + 1 + dy), slice(1 + dx, w + 1 + dx))
        valids.append(valid[sl][..., None].astype(np.float32))
        guides.append(gp - gui[sl])
    count = np.maximum(sum(valids), 1.0)
    guide = sum(v * g for v, g in zip(valids, guides))
    for _ in range(ITERATIONS):
        acc = guide.copy()
        for (dy, dx), v in zip(steps, valids):
            acc += v * f[1 + dy:h + 1 + dy, 1 + dx:w + 1 + dx]
        f[inner] = np.where(region[..., None], acc / count, f[inner])
    return f[inner]


def clean_one(path: Path) -> str:
    img = Image.open(path).convert("RGB")
    arr = np.asarray(img).astype(np.float32)
    paper = arr.min(axis=2) < PAPER_BELOW

    edge_x = []
    for y in range(1004, 1031):
        hit = np.where(paper[y, 1700:1920])[0]
        if hit.size:
            edge_x.append(1700 + int(hit.max()))
    x_edge = int(np.median(edge_x)) if edge_x else 1919

    edge_y = []
    for x in range(1690, 1751):
        hit = np.where(paper[1040:1080, x])[0]
        if hit.size:
            edge_y.append(1040 + int(hit.max()))
    y_bottom = int(np.median(edge_y)) if edge_y else 1079

    yy, xx = np.mgrid[BOX_Y0:BOX_Y1, BOX_X0:BOX_X1]
    region = (xx <= x_edge - 1) & (yy <= y_bottom)
    solved = poisson_fill(arr, region, BOX_X0, BOX_Y0, DONOR_SHIFT)
    alpha = np.asarray(Image.fromarray((region * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))).astype(np.float32) / 255.0
    white = np.median(arr[1076:1080, 1760:1900, :].reshape(-1, 3), axis=0)
    box = alpha[..., None] * solved + (1.0 - alpha[..., None]) * white[None, None, :]
    arr[BOX_Y0:BOX_Y1, BOX_X0:BOX_X1, :] = box

    Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8)).save(DST / path.name)
    return f"{path.name}: paper right edge x={x_edge}, bottom edge y={y_bottom}"


def main():
    lines = [clean_one(p) for p in sorted(SRC.glob("slide-*.png"))]
    (DST / "_check.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
