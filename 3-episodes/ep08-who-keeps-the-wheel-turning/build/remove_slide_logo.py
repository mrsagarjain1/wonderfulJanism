# -*- coding: utf-8 -*-
"""Remove the "Gemini Notebook" logo from every exported ep08 slide (rebuild what it hides).

The logo sits at the same spot on the 1920x1080 export as in the ep05 to ep07 decks (glyphs x 1772-1905, y 1049-1060,
a pill x 1761-1916, y 1037-1072). Every export also has white padding: rows 0-4 (row 5 is half white) and rows 1076-1079,
because the picture is 1920 x 1070.7. The fills work on rows 0-1075 only, so the padding is never taken as real pixels.
This deck (12 slides) has five cases, checked by eye on a corner sheet:
  slide 3                  the logo sits in a translucent, blurred rounded pill over the bottom-right corner of the border
  slide 7                  the same pill, but it hides the lower third of the ring-and-crescent ornament in that corner
  slides 1, 4-6, 8-11      bare dark text on the parchment or the grey stone (fill_text: donor from further left)
  slide 2                  bare WHITE text on the dark grey stone (same fill_text, a wider box for the glow)
  slide 12                 bare dark text on the flat white of the torn paper (fill_white: the white of the ring around it)

Pill, slide 3: the border is left/right symmetric, so what the pill hides is rebuilt from donors:
  corner block (x >= XC)   the MIRRORED bottom-left corner (the X block and the two outer lines are mirror images)
  scroll band  (x <  XC)   whichever fits the real pixels around the hole best: the mirrored corner or the same band
                           further left (a search over offsets scores the ring of real pixels around the hole)
Pill, slide 7: the four corners of that slide are four different drawings, so mirroring the bottom-left one does not fit.
The ring ornament is symmetric top to bottom (the real rows above the pill match their mirror rows best about the axis
y = 1021.5), so its hidden lower part is the reflection of its upper part; the rules left of it come from the band
further left (rows aligned); the plain parchment right of it is a flat guide.
Bare text: the rules of the border run straight through the logo row, so the donor is the same row further left with
the rows aligned to within 2 px (a looser vertical search let the rules slip and left a visible step).

Each part is then solved with a Poisson fill: it keeps the donor's detail and takes its tone from the real ring around
the hole (Dirichlet on every side that has real pixels, the image edge is free), so no seam shows. The filled values
are clipped to the range of the real ring so a donor highlight cannot show up as a bright patch.

Writes build\\slides-clean\\slide-NN.png and a report build\\slides-clean\\_check.txt.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "build" / "slides"
DST = ROOT / "build" / "slides-clean"
DST.mkdir(parents=True, exist_ok=True)

CONTENT_H = 1076                        # rows 1076-1079 of the export are white padding
PILL_BOX = (1757, 1033, 1920, 1075)     # the pill is x 1761-1916, y 1037-1072; grown by 3-4 px for its soft edge
PILL_RADIUS = 14
TEXT_BOX = (1767, 1047, 1911, 1063)     # the logo text is x 1772-1905, y 1049-1060
TEXT_BOX_WHITE = (1762, 1043, 1914, 1067)   # white glyphs glow wider than dark ones
TEXT_RADIUS = 6
XC = 1848                               # left vertical line of the corner block
MARGIN = 6                              # real pixels kept in the working window around the hole
RING = 5                                # width of the ring of real pixels that a donor is scored against
TEXT_SHIFTS = range(170, 301)           # the donor must end left of the logo (shift >= 160); a near one has the same tone and rules
TEXT_DY = range(-1, 2)                  # the rules are at the same rows all along (1044-1045 and 1054-1055)
TEXT_CONTEXT = 30                       # width of the extra band of real pixels left of the window that a donor is scored on
MIRROR_DX = range(0, 15)
MIRROR_DY = range(-6, 7)
SHIFT_S = range(170, 701)
SHIFT_DY = range(-3, 4)
ITERATIONS = 6000
CLIP_MARGIN = 6
CIRCLE = (1860.5, 1021.5, 39.0)         # slide 7: centre x, centre y and outer radius of the ring ornament
CIRCLE_SHIFTS = range(170, 421)
CIRCLE_DY = range(-2, 3)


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


def best_shift_points(arr, ys, xs, shifts, dys):
    """The (cost, shift, dy) of the donor taken `shift` px to the left, rows moved by dy, that fits the real pixels at the
    points (ys[i], xs[i]) best (squared difference after removing each side's mean colour)."""
    real = arr[ys, xs]
    a = real - real.mean(axis=0)
    best = None
    for s in shifts:
        for dy in dys:
            d = donor_points(arr, ys, xs, "shift", 0, dy, s)
            cost = float(((a - (d - d.mean(axis=0))) ** 2).mean())
            if best is None or cost < best[0]:
                best = (cost, s, dy)
    return best


def best_shift(arr, target, sel, wx0, wy0, shifts, dys):
    """best_shift_points() for the window pixels in `sel`."""
    sy, sx = np.nonzero(sel)
    return best_shift_points(arr, sy + wy0, sx + wx0, shifts, dys)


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
        cost, s, dy = best_shift(arr, target, sel, wx0, wy0, SHIFT_S, SHIFT_DY)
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


def fill_text(arr, text_box=TEXT_BOX):
    """Bare logo text on parchment or stone; donor = the same rows 170-520 px to the left (best fit to the ring wins)."""
    box, (wx0, wy0, wx1, wy1) = window_of(arr, text_box)
    xs, ys = np.arange(wx0, wx1), np.arange(wy0, wy1)
    mask = hole_mask(wx1 - wx0, wy1 - wy0, box, wx0, wy0, TEXT_RADIUS)
    ring = ring_of(mask)
    target = arr[np.ix_(ys, xs)].copy()
    # score the donor on the ring AND on a wider band of real pixels left of the window, so the rules and their dashes
    # carry on in step (the ring alone is only 5 px wide on that side)
    ry, rx = np.nonzero(ring)
    band_y, band_x = np.meshgrid(np.arange(box[1] - RING, box[3] + RING), np.arange(wx0 - TEXT_CONTEXT, wx0), indexing="ij")
    pts_y = np.concatenate([ry + wy0, band_y.ravel()])
    pts_x = np.concatenate([rx + wx0, band_x.ravel()])
    cost, shift, dy = best_shift_points(arr, pts_y, pts_x, TEXT_SHIFTS, TEXT_DY)
    guide = donor_at(arr, ys, xs, "shift", 0, dy, shift).astype(np.float32)
    solved = poisson_fill(target, guide, mask)
    clip_to_ring(solved, mask, target[ring])
    arr[wy0:wy1, wx0:wx1][mask] = solved[mask]
    return f"text, donor {shift} px left (dy={dy}), ring mismatch {cost:.0f}"


def fill_white(arr):
    """Slide 12: dark text on flat white paper (the white is 253-255 everywhere around it): fill with the ring's median."""
    box, (wx0, wy0, wx1, wy1) = window_of(arr, TEXT_BOX_WHITE)
    xs, ys = np.arange(wx0, wx1), np.arange(wy0, wy1)
    mask = hole_mask(wx1 - wx0, wy1 - wy0, box, wx0, wy0, TEXT_RADIUS)
    ring = ring_of(mask)
    target = arr[np.ix_(ys, xs)].copy()
    white = np.median(target[ring], axis=0)
    spread = float(target[ring].std())
    arr[wy0:wy1, wx0:wx1][mask] = white
    return f"flat white {white.round(1).tolist()}, ring std {spread:.2f}"


def fill_pill(arr):
    """Slide 3: the pill over the corner. Band part and corner part get their own donor."""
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


def soft(mask, sigma):
    """A 0..1 float mask with a feathered edge."""
    img = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(sigma))
    return np.asarray(img).astype(np.float32) / 255.0


def fill_pill_ring(arr):
    """Slide 7: the pill hides the lower third of a ring-and-crescent ornament, the rules that run into it, and plain
    parchment right of it. Guide = reflection of the ornament's upper half inside the circle, the rules from further
    left (rows aligned) left of the circle, a flat colour right of it; one Poisson solve joins them to the real ring."""
    box, (wx0, wy0, wx1, wy1) = window_of(arr, PILL_BOX)
    xs, ys = np.arange(wx0, wx1), np.arange(wy0, wy1)
    mask = hole_mask(wx1 - wx0, wy1 - wy0, box, wx0, wy0, PILL_RADIUS)
    real_ring = ring_of(mask)
    target = arr[np.ix_(ys, xs)].copy()
    cx, cy, rad = CIRCLE
    yy, xx = np.mgrid[wy0:wy1, wx0:wx1]
    inside = (xx - cx) ** 2 + (yy - cy) ** 2 <= rad ** 2
    left_zone = (~inside) & (xx < cx)

    cost, shift, dy = best_shift(arr, target, real_ring & (xx < cx - rad), wx0, wy0, CIRCLE_SHIFTS, CIRCLE_DY)
    rules = donor_at(arr, ys, xs, "shift", 0, dy, shift).astype(np.float32)
    flip_rows = np.clip(np.rint(2 * cy - yy).astype(int), 0, arr.shape[0] - 1)
    flipped = arr[flip_rows, xx].astype(np.float32)
    far_right = real_ring & (xx > cx + rad - 4)
    flat = np.broadcast_to(np.median(target[far_right], axis=0), target.shape).astype(np.float32)

    w_circle = soft(inside, 1.2)
    w_left = soft(left_zone, 1.2) * (1.0 - w_circle)
    w_flat = np.clip(1.0 - w_circle - w_left, 0.0, 1.0)
    guide = w_circle[..., None] * flipped + w_left[..., None] * rules + w_flat[..., None] * flat

    solved = poisson_fill(target, guide, mask)
    clip_to_ring(solved, mask, target[real_ring])
    arr[wy0:wy1, wx0:wx1][mask] = solved[mask]
    return f"pill+ring, rules donor {shift} px left (dy={dy}) cost {cost:.0f}, ring reflected about y={cy}"


# what each slide of this deck needs (see the docstring); the corner sheet 4-tools\_logs\ep08-corners-all.png shows them
CASES = {1: "text", 2: "text-white", 3: "pill", 4: "text", 5: "text", 6: "text", 7: "pill-ring", 8: "text", 9: "text",
         10: "text", 11: "text", 12: "white"}


def clean_one(path: Path) -> str:
    full = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    arr = full[:CONTENT_H]              # a view: the fills write into `full`; the white padding rows are never read
    case = CASES[int(path.stem[-2:])]
    if case == "pill":
        how = fill_pill(arr)
    elif case == "pill-ring":
        how = fill_pill_ring(arr)
    elif case == "text-white":
        how = fill_text(arr, TEXT_BOX_WHITE)
    elif case == "white":
        how = fill_white(arr)
    else:
        how = fill_text(arr)
    Image.fromarray(np.clip(full + 0.5, 0, 255).astype(np.uint8)).save(DST / path.name)
    return f"{path.name} [{case}]: {how}"


def main():
    lines = [clean_one(p) for p in sorted(SRC.glob("slide-*.png"))]
    (DST / "_check.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
