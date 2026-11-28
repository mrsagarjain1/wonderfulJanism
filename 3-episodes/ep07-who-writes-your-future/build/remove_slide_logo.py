# -*- coding: utf-8 -*-
"""Remove the "Gemini Notebook" logo from every exported ep07 slide (rebuild what it hides).

One case on the 1920x1080 export (same spot as the ep05 and ep06 decks, x 1761-1916, y 1037-1072):
  slides 1-13   the logo sits in a translucent, blurred rounded pill over the bottom-right corner of the border
                (ep06's slide 1 had bare text on the parchment instead; fill_text() below is kept but ep07 does not call it)

The border is left/right symmetric, so what the pill hides is rebuilt from donors:
  corner block (x >= XC)   the MIRRORED bottom-left corner (the X block and the two outer lines are mirror images)
  scroll band  (x <  XC)   whichever fits the real pixels around the hole best: the mirrored corner or the same band
                           further left (a search over offsets scores the ring of real pixels around the hole)
  slide 1                  the clean parchment 170 px further left
Each part is then solved with a Poisson fill: it keeps the donor's detail and takes its tone from the real ring around
the hole (Dirichlet on every side that has real pixels, the image edge is free), so no seam shows. The seam between the
two parts sits on the corner block's left vertical line. The filled values are clipped to the range of the real ring so a
donor highlight cannot show up as a bright patch.

Writes build\\slides-clean\\slide-NN.png and a report build\\slides-clean\\_check.txt.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "build" / "slides"
DST = ROOT / "build" / "slides-clean"
DST.mkdir(parents=True, exist_ok=True)

PILL_BOX = (1758, 1034, 1920, 1076)     # the pill is x 1761-1916, y 1037-1072; grown by about 3 px for its soft edge
PILL_RADIUS = 14
TEXT_BOX = (1762, 1042, 1916, 1068)     # slide 1: the logo text is x 1771-1906, y 1048-1062
TEXT_RADIUS = 8
XC = 1848                               # left vertical line of the corner block
MARGIN = 6                              # real pixels kept in the working window around the hole
RING = 5                                # width of the ring of real pixels that a donor is scored against
TEXT_DONOR_SHIFT = 170
MIRROR_DX = range(0, 15)
MIRROR_DY = range(-6, 7)
SHIFT_S = range(170, 701)
SHIFT_DY = range(-3, 4)
ITERATIONS = 6000
CLIP_MARGIN = 6


def hole_mask(win_w, win_h, box, win_x0, win_y0, radius):
    img = Image.new("L", (win_w, win_h), 0)
    x0, y0, x1, y1 = box
    ImageDraw.Draw(img).rounded_rectangle((x0 - win_x0, y0 - win_y0, x1 - win_x0 - 1, y1 - win_y0 - 1), radius, fill=255)
    return np.asarray(img) > 127


def ring_of(mask):
    grown = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * RING + 1))) > 127
    return grown & ~mask


def donor_at(arr, ys, xs, kind, dx, dy, shift=0):
    """Donor pixels for image rows ys and columns xs (1-D arrays), as a (len(ys), len(xs), 3) block."""
    height, width, _ = arr.shape
    yy = np.clip(ys + dy, 0, height - 1)
    if kind == "mirror":
        xx = np.clip((width - 1 - xs) + dx, 0, width - 1)
    else:
        xx = np.clip(xs - shift, 0, width - 1)
    return arr[np.ix_(yy, xx)]


def donor_points(arr, ys, xs, kind, dx, dy, shift=0):
    """Donor values at the point list (ys[i], xs[i])."""
    height, width, _ = arr.shape
    yy = np.clip(ys + dy, 0, height - 1)
    if kind == "mirror":
        xx = np.clip((width - 1 - xs) + dx, 0, width - 1)
    else:
        xx = np.clip(xs - shift, 0, width - 1)
    return arr[yy, xx]


def best_donor(arr, target, sel, wx0, wy0, kinds):
    """Search the donors in `kinds` ('mirror', 'shift') for the one that fits the real ring pixels in `sel` best."""
    sy, sx = np.nonzero(sel)
    ys, xs = sy + wy0, sx + wx0
    real = target[sel]
    a = real - real.mean(axis=0)
    best = None
    if "mirror" in kinds:
        for dx in MIRROR_DX:
            for dy in MIRROR_DY:
                d = donor_points(arr, ys, xs, "mirror", dx, dy)
                cost = float(((a - (d - d.mean(axis=0))) ** 2).mean())
                if best is None or cost < best[0]:
                    best = (cost, "mirror", dx, dy, 0)
    if "shift" in kinds:
        for s in SHIFT_S:
            for dy in SHIFT_DY:
                d = donor_points(arr, ys, xs, "shift", 0, dy, s)
                cost = float(((a - (d - d.mean(axis=0))) ** 2).mean())
                if best is None or cost < best[0]:
                    best = (cost, "shift", 0, dy, s)
    return best


def poisson_fill(target, guide, mask, blocked=None, iterations=ITERATIONS):
    """Solve for f inside `mask`: f has the donor's gradients and equals `target` just outside the hole.
    Pixels outside the window (image edge) and pixels in `blocked` are not neighbours, so those sides are free."""
    h, w, _ = target.shape
    ok = np.ones((h, w), np.float32)
    if blocked is not None:
        ok[blocked] = 0.0
    valid = np.pad(ok, 1)
    steps = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    ring = ring_of(mask)
    if blocked is not None:
        ring &= ~blocked
    f = np.where(mask[..., None], guide, target).astype(np.float32)
    f[mask] = guide[mask] + (target[ring].mean(axis=0) - guide[ring].mean(axis=0))
    gpad = np.pad(guide, ((1, 1), (1, 1), (0, 0)), mode="edge")
    fpad = np.pad(f, ((1, 1), (1, 1), (0, 0)), mode="edge")
    gq, vq = [], []
    for dy, dx in steps:
        gq.append(gpad[1 + dy:h + 1 + dy, 1 + dx:w + 1 + dx])
        vq.append(valid[1 + dy:h + 1 + dy, 1 + dx:w + 1 + dx][..., None])
    count = np.maximum(sum(vq), 1.0)
    base = sum(v * (guide - g) for v, g in zip(vq, gq))
    for _ in range(iterations):
        acc = base.copy()
        for (dy, dx), v in zip(steps, vq):
            acc += v * fpad[1 + dy:h + 1 + dy, 1 + dx:w + 1 + dx]
        f = np.where(mask[..., None], acc / count, f)
        fpad[1:h + 1, 1:w + 1] = f
    return f


def window_of(arr, box):
    height, width, _ = arr.shape
    x0, y0, x1, y1 = box
    x1, y1 = min(x1, width), min(y1, height)
    wx0, wy0 = x0 - MARGIN, y0 - MARGIN
    wx1, wy1 = min(width, x1 + MARGIN), min(height, y1 + MARGIN)
    return (x0, y0, x1, y1), (wx0, wy0, wx1, wy1)


def clip_to_ring(result, mask, ring_pixels):
    lo = np.percentile(ring_pixels, 1, axis=0) - CLIP_MARGIN
    hi = np.percentile(ring_pixels, 99, axis=0) + CLIP_MARGIN
    result[mask] = np.clip(result[mask], lo, hi)


def fill_text(arr):
    """Slide 1: dark text on plain parchment; donor = the parchment 170 px to the left."""
    box, (wx0, wy0, wx1, wy1) = window_of(arr, TEXT_BOX)
    xs, ys = np.arange(wx0, wx1), np.arange(wy0, wy1)
    mask = hole_mask(wx1 - wx0, wy1 - wy0, box, wx0, wy0, TEXT_RADIUS)
    ring = ring_of(mask)
    target = arr[np.ix_(ys, xs)].copy()
    best = None
    sy, sx = np.nonzero(ring)
    real = target[ring]
    a = real - real.mean(axis=0)
    for dx in range(0, 15):
        for dy in range(-6, 7):
            d = donor_points(arr, sy + wy0, sx + wx0, "shift", 0, dy, TEXT_DONOR_SHIFT + dx)
            cost = float(((a - (d - d.mean(axis=0))) ** 2).mean())
            if best is None or cost < best[0]:
                best = (cost, dx, dy)
    cost, dx, dy = best
    guide = donor_at(arr, ys, xs, "shift", 0, dy, TEXT_DONOR_SHIFT + dx).astype(np.float32)
    solved = poisson_fill(target, guide, mask)
    clip_to_ring(solved, mask, real)
    arr[wy0:wy1, wx0:wx1][mask] = solved[mask]
    return f"text, donor {TEXT_DONOR_SHIFT + dx} px left (dy={dy}), ring mismatch {cost:.0f}"


def fill_pill(arr):
    """Slides 2-10: the pill over the corner. Band part and corner part get their own donor."""
    box, (wx0, wy0, wx1, wy1) = window_of(arr, PILL_BOX)
    xs, ys = np.arange(wx0, wx1), np.arange(wy0, wy1)
    mask = hole_mask(wx1 - wx0, wy1 - wy0, box, wx0, wy0, PILL_RADIUS)
    colx = np.broadcast_to(xs[None, :], mask.shape)
    m_band, m_corner = mask & (colx < XC), mask & (colx >= XC)
    real_ring = ring_of(mask)
    target = arr[np.ix_(ys, xs)].copy()
    ring_pixels = target[real_ring]

    band_best = best_donor(arr, target, real_ring & (colx < XC + RING), wx0, wy0, ("mirror", "shift"))
    corner_best = best_donor(arr, target, real_ring & (colx >= XC - RING), wx0, wy0, ("mirror",))

    def guide_of(best):
        _c, kind, dx, dy, s = best
        return donor_at(arr, ys, xs, kind, dx, dy, s).astype(np.float32)

    band_fill = poisson_fill(target, guide_of(band_best), m_band, blocked=m_corner)
    stage = target.copy()
    stage[m_band] = band_fill[m_band]
    corner_fill = poisson_fill(stage, guide_of(corner_best), m_corner)
    result = stage.copy()
    result[m_corner] = corner_fill[m_corner]
    clip_to_ring(result, mask, ring_pixels)
    arr[wy0:wy1, wx0:wx1][mask] = result[mask]

    def tag(best):
        c, kind, dx, dy, s = best
        return f"{kind} {'dx=%d' % dx if kind == 'mirror' else 's=%d' % s} dy={dy} cost {c:.0f}"
    return f"pill, band: {tag(band_best)}; corner: {tag(corner_best)}"


def clean_one(path: Path) -> str:
    arr = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    # ep07's deck puts the translucent pill on every slide, the title slide included (ep06's slide 1 had bare text instead)
    how = fill_pill(arr)
    Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8)).save(DST / path.name)
    return f"{path.name}: {how}"


def main():
    lines = [clean_one(p) for p in sorted(SRC.glob("slide-*.png"))]
    (DST / "_check.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
