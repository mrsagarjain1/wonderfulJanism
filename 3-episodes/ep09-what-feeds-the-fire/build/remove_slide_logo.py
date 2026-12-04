# -*- coding: utf-8 -*-
"""Clean the bottom-right corner of every exported ep09 slide: the "Gemini Notebook" logo, and the blank block.

The logo sits at the same spot on the 1920x1080 export as in the ep05 to ep08 decks (glyphs x 1772-1904, y 1050-1059, a pill
x 1761-1916, y 1037-1072). Every export also has white padding: rows 0-4 (row 5 is half white) and rows 1076-1079,
because the picture is 1920 x 1070.7. The fills work on rows 0-1075 only, so the padding is never taken as real pixels.

This deck (19 slides) has two kinds of damage in that corner, checked by eye on corner sheets:

1. THE LOGO
   slides 2-12, 14           bare dark text on the parchment                  -> fill_text (donor: the same rows further left)
   slide 1                   bare text on a stain edge, no donor matches      -> fill_text_smooth (harmonic fill + made-up grain)
   slides 13, 15-19          the logo sits in a translucent beige pill        -> fill_pill (donors: the MIRRORED bottom-left
                             corner, which is the same drawing, and the rules further left)

2. THE BLANK BLOCK (slides 14, 15, 16, 17 and 19)
   NotebookLM took "keep the lower right corner empty" literally and painted a flat white (slide 14: cream) rectangle of about
   330 x 230 px behind the border, so it cuts through the parchment. The border rules and the corner flourish are drawn ON TOP
   of it (slide 14: the rules and curls sit at its right and bottom edge, and a thin outline runs round it).
   recolor_block() turns the block back into paper and keeps the ink:
     - the block is its near-white pixels (box from every channel >= 244, then >= 228 inside the box, which takes the cream
       tint of the strips between the rules); the ink inside it is found by closing the mask (holes narrower than 15 px)
     - every pixel of the block, and of the 8 px round it, is a mix of white, ink and parchment. Its white share is the
       barycentric weight of the nearest point of the white / ink / parchment triangle (white_share) and is replaced by paper;
       the ink and the parchment in the pixel stay as they were, so the rules keep their own colour, weight and soft edge along
       their whole length. Pure white becomes plain paper.
     - the rim away from ink is plain paper too, fading out over its outer px: the edge left a halo there (white bleeding out,
       a soft darker shadow, a cool colour shift from the jpeg)
     - slide 14: a rectangle round the block is plain paper (the outline)
     - the paper is rebuilt as: the tone of the real parchment round the block (averaged at 8 px so no sample is an outlier),
       interpolated across it by an exact harmonic fill (conjugate gradient), plus made-up grain and mottling whose strength is
       read from the plainest 120 px stretch of parchment on the SAME slide. (Copying a patch of real parchment and tiling it
       showed mirrored diamonds; plain smoothing passes left blotches; both were tried and dropped.)
   It runs BEFORE the logo fill, so the fill sees parchment (not white) around the pill.

Bare text: the rules of the border run straight through the logo row, so the donor is the same row further left with
the rows aligned to within 1 px (a looser vertical search let the rules slip and left a visible step).
Pill: the border is left/right symmetric, so what the pill hides is rebuilt from donors:
  corner block (x >= XC)   the MIRRORED bottom-left corner (the flourish and the two outer lines are mirror images)
  scroll band  (x <  XC)   whichever fits the real pixels around the hole best: the mirrored corner or the same band
                           further left (a search over offsets scores the ring of real pixels around the hole)
Each part is then solved with a Poisson fill: it keeps the donor's detail and takes its tone from the real ring around
the hole (Dirichlet on every side that has real pixels, the image edge is free), so no seam shows. The filled values
are clipped to the range of the real ring so a donor highlight cannot show up as a bright patch.

What cannot be rebuilt: the artwork the white block hid (a torn-paper edge that runs into it ends at the block's edge).

Usage:  py -3.12 remove_slide_logo.py            all slides
        py -3.12 remove_slide_logo.py 13 15      only those slides
Writes build\\slides-clean\\slide-NN.png and a report build\\slides-clean\\_check.txt (the report is rewritten for the slides run).
"""
import sys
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
TEXT_BOX = (1767, 1047, 1911, 1063)     # the logo text is x 1772-1904, y 1050-1059
TEXT_RADIUS = 6
XC = 1790                               # the left end of the corner flourish: x < XC is the plain band of rules
MARGIN = 6                              # real pixels kept in the working window around the hole
RING = 5                                # width of the ring of real pixels that a donor is scored against
TEXT_SHIFTS = range(170, 301)           # the donor must end left of the logo (shift >= 160); a near one has the same tone and rules
TEXT_DY = range(-1, 2)                  # the rules are at the same rows all along
TEXT_CONTEXT = 30                       # width of the extra band of real pixels left of the window that a donor is scored on
MIRROR_DX = range(0, 15)
MIRROR_DY = range(-6, 7)
SHIFT_S = range(170, 701)
SHIFT_DY = range(-3, 4)
ITERATIONS = 6000
CLIP_MARGIN = 6

# --- the blank block ---------------------------------------------------------------------------------------------------
BLOCK_SLIDES = (14, 15, 16, 17, 19)
# slide -> (px to the left, px upward): slide 14 has a thin outline round the block, so a rectangle round it is plain paper
HARD_RECT = {14: (8, 10, 3)}                     # ... (px left, px up, px into the block: its edge pixels are outline too)
RIM = 8                                         # px outside the block where the edge left a halo (white, shadow, colour shift)
RIM_FULL = 5                                    # ... plain paper up to this distance, fading out to RIM
WHITE_DEAD = 0.04                               # white share below this is noise, not white
BLOCK_SEARCH = (1400, 700, 1920, CONTENT_H)     # where the block sits: x0, y0, x1, y1
WHITE_STRICT = 244                              # the block's own box is found with this (every channel)
WHITE_MIN = 228                                 # every channel at or above this is block paper (parchment's blue stays under 210)
CLOSE_SIZE = 15                                 # ink lines inside the block are thinner than this
TONE_PAD = 48                                   # real parchment kept around the block when its tone is interpolated
TONE_SIGMA = 8                                  # the parchment round the block is averaged at this scale before it is interpolated
CG_ITERS = 3000                                 # conjugate-gradient rounds for the paper tone (it stops early at CG_TOL)
CG_TOL = 0.02                                   # ... when the residual norm (sum of squares, all pixels) is below this
TEXTURE_WIN = 120                               # side of the plain parchment window the grain is taken from
TEXTURE_SIGMA = 12                              # the texture is the window minus its blur at this sigma (grain + mottling)
INK_FALLBACK = (62.0, 44.0, 32.0)
SOFT = 6.0                                      # gray levels below the white that are noise (jpeg grain), not ink
GRAIN_SIGMA = 2.5                               # the fine grain is the patch minus its blur at this sigma
MOTTLE_SIGMA = 7                                # the made-up mottling is noise blurred at this sigma
GRAIN_SYN = 0.9                                 # the made-up fine grain is noise blurred at this sigma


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
    """Bare logo text on parchment; donor = the same rows 170-300 px to the left (best fit to the ring wins)."""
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


def fill_text_smooth(arr, slide, text_box=TEXT_BOX):
    """Bare logo text that sits on a stain edge (slide 1). A donor from further left would drag its own, lighter tone in, so the
    hole is interpolated from the real pixels round it (smooth average, exact harmonic fill) and given paper grain of the
    strength measured in the same window."""
    box, (wx0, wy0, wx1, wy1) = window_of(arr, text_box)
    xs, ys = np.arange(wx0, wx1), np.arange(wy0, wy1)
    mask = hole_mask(wx1 - wx0, wy1 - wy0, box, wx0, wy0, TEXT_RADIUS)
    win = arr[np.ix_(ys, xs)].copy()
    gray = win.mean(axis=2)
    smooth_gray = np.asarray(Image.fromarray(np.clip(gray + 0.5, 0, 255).astype(np.uint8))
                             .filter(ImageFilter.MedianFilter(9))).astype(np.float32)
    ink_like = (gray < smooth_gray - 20) | (gray < 100)                  # the rule above and its soft shadow
    good = (~mask & ~_filter_mask(ink_like, 11, "max")).astype(np.float32)
    den = _blur2d(good, 2.5)
    avg = _blur(win * good[..., None], 2.5) / np.maximum(den, 1e-6)[..., None]
    ring = _filter_mask(mask, 7, "max") & ~mask
    tone = tone_fill(avg, ~(ring & (den > 0.2)))
    avoid = np.zeros(arr.shape[:2], bool)
    avoid[CONTENT_H - 120:, :] = True
    avoid[:, 1790:] = True
    avoid |= (arr.min(axis=2) >= WHITE_STRICT)
    grain_std, mott_std, (tx, ty, peak) = paper_strengths(arr, avoid)
    fill = np.clip(tone + synth_texture(mask.shape, grain_std, 0.5 * mott_std, slide), 0, 255)
    win[mask] = fill[mask]
    arr[wy0:wy1, wx0:wx1][mask] = win[mask]
    return f"text (smooth), grain {np.round(grain_std, 1).tolist()} from ({tx},{ty}) peak {peak:.1f}"


def pill_hole(arr):
    """-> (box, window, mask) of the logo pill."""
    box, (wx0, wy0, wx1, wy1) = window_of(arr, PILL_BOX)
    mask = hole_mask(wx1 - wx0, wy1 - wy0, box, wx0, wy0, PILL_RADIUS)
    return box, (wx0, wy0, wx1, wy1), mask


def fill_pill(arr):
    """The pill over the corner. Band part and corner part get their own donor."""
    box, (wx0, wy0, wx1, wy1), mask = pill_hole(arr)
    xs, ys = np.arange(wx0, wx1), np.arange(wy0, wy1)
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


# --- the blank block ---------------------------------------------------------------------------------------------------
def _filter_mask(mask, size, kind):
    img = Image.fromarray((mask * 255).astype(np.uint8))
    img = img.filter(ImageFilter.MaxFilter(size) if kind == "max" else ImageFilter.MinFilter(size))
    return np.asarray(img) > 127


def find_block(arr):
    """-> (bbox x0, y0, x1, y1, boolean mask of the block's near-white pixels over the whole slide)."""
    x0, y0, x1, y1 = BLOCK_SEARCH
    sub = arr[y0:y1, x0:x1]
    white = sub.min(axis=2) >= WHITE_STRICT
    xs = np.nonzero(white.sum(axis=0) >= 12)[0]
    ys = np.nonzero(white.sum(axis=1) >= 12)[0]
    if not len(xs) or not len(ys):
        raise RuntimeError("no white block found")
    bx0, bx1, by0, by1 = xs.min() + x0, xs.max() + x0 + 1, ys.min() + y0, ys.max() + y0 + 1
    # the box comes from the strict test; inside it (and 3 px round it) the looser test also takes the cream tint of the strips
    # between the rules (blue 236-243) without taking the pale torn-paper edges elsewhere on the slide
    keep = np.zeros(arr.shape[:2], bool)
    keep[by0 - 3:by1 + 3, bx0 - 3:bx1 + 3] = True
    return (bx0, by0, bx1, by1), (arr.min(axis=2) >= WHITE_MIN) & keep


CG_STATS = {}


def harmonic_cg(f0, unknown, iters=CG_ITERS, tol=CG_TOL):
    """Solve Laplace's equation on the `unknown` pixels of f0 (h, w, 3): every unknown pixel ends up the mean of its four
    neighbours, the other pixels keep their value, the window's own edge is free. Conjugate gradient, started from f0.
    (Plain smoothing passes need tens of thousands of rounds to converge across a 300 px hole and leave diamond-shaped
    blotches from the pyramid guess; the exact solution has no blotches at all.)"""
    h, w, _ = f0.shape
    U = unknown[..., None]
    ones = np.pad(np.ones((h, w), np.float64), 1)
    n_nb = (ones[:-2, 1:-1] + ones[2:, 1:-1] + ones[1:-1, :-2] + ones[1:-1, 2:])[..., None]

    def nbsum(x):
        q = np.pad(x, ((1, 1), (1, 1), (0, 0)))
        return q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]

    def apply_a(x):
        return np.where(U, n_nb * x - nbsum(x), 0.0)

    f0 = f0.astype(np.float64)
    b = np.where(U, nbsum(np.where(U, 0.0, f0)), 0.0)
    x = np.where(U, f0, 0.0)
    r = b - apply_a(x)
    d = r.copy()
    rs = (r * r).sum(axis=(0, 1))
    used = 0
    for _ in range(iters):
        used += 1
        ad = apply_a(d)
        alpha = rs / np.maximum((d * ad).sum(axis=(0, 1)), 1e-12)
        x = x + alpha * d
        r = r - alpha * ad
        rs_new = (r * r).sum(axis=(0, 1))
        if float(np.sqrt(rs_new.max())) < tol:
            break
        d = r + (rs_new / np.maximum(rs, 1e-12)) * d
        rs = rs_new
    CG_STATS.update(iters=used, residual=float(np.sqrt(rs_new.max())) if used else float(np.sqrt(rs.max())))
    return np.where(U, x, f0).astype(np.float32)


def tone_fill(win, unknown):
    """Smooth interpolation of `win` (h, w, 3 float) into the `unknown` pixels from the known ones: pull-push (a pyramid of
    averages) for a good first guess, then the exact harmonic fill (harmonic_cg)."""
    known = ~unknown
    sums = [np.where(known[..., None], win, 0.0).astype(np.float32)]
    wts = [known.astype(np.float32)]
    while min(sums[-1].shape[:2]) > 3:
        s, w = sums[-1], wts[-1]
        h, ww = w.shape
        hp, wp = h + (h % 2), ww + (ww % 2)
        s = np.pad(s, ((0, hp - h), (0, wp - ww), (0, 0)))
        w = np.pad(w, ((0, hp - h), (0, wp - ww)))
        sums.append(s.reshape(hp // 2, 2, wp // 2, 2, 3).sum(axis=(1, 3)))
        wts.append(w.reshape(hp // 2, 2, wp // 2, 2).sum(axis=(1, 3)))
    est = None
    for lvl in range(len(sums) - 1, -1, -1):
        s, w = sums[lvl], wts[lvl]
        have = w > 0
        avg = np.where(have[..., None], s / np.maximum(w, 1e-6)[..., None], 0.0)
        if est is None:
            fallback = avg[have].mean(axis=0) if have.any() else np.zeros(3, np.float32)
            est = np.where(have[..., None], avg, fallback).astype(np.float32)
        else:
            h, ww = w.shape
            up = np.stack([np.asarray(Image.fromarray(np.ascontiguousarray(est[..., c], dtype=np.float32))
                                      .resize((ww, h), Image.Resampling.BILINEAR)) for c in range(3)], axis=-1)
            est = np.where(have[..., None], avg, up).astype(np.float32)
    return harmonic_cg(est, unknown)


def _blur2d(plane, sigma):
    """Gaussian blur of a float32 plane (PIL's GaussianBlur only takes 8-bit images), separable, reflected edges."""
    r = int(3 * sigma + 0.5)
    x = np.arange(-r, r + 1, dtype=np.float32)
    k = np.exp(-(x * x) / (2.0 * sigma * sigma))
    k /= k.sum()
    plane = np.ascontiguousarray(plane, dtype=np.float32)
    h, w = plane.shape
    p = np.pad(plane, r, mode="reflect")
    tmp = np.zeros((h + 2 * r, w), np.float32)
    for i, kv in enumerate(k):
        tmp += kv * p[:, i:i + w]
    out = np.zeros((h, w), np.float32)
    for i, kv in enumerate(k):
        out += kv * tmp[i:i + h, :]
    return out


def _blur(img3, sigma):
    out = np.empty_like(img3)
    for c in range(3):
        out[..., c] = _blur2d(img3[..., c], sigma)
    return out


def plain_window(arr, avoid, size=TEXTURE_WIN, stride=24):
    """The top-left of the plainest size x size stretch of parchment on the slide: no ink, no white, none of `avoid`, and the
    lowest peak of local detail (the pixel against the blur of its surroundings, so a smooth stain does not count but a crack,
    a line or an edge does). -> (x, y, score) or None."""
    h, w, _ = arr.shape
    gray = arr.mean(axis=2).astype(np.float32)
    dev = np.abs(gray - _blur2d(gray, TEXTURE_SIGMA))
    best = None
    for y in range(8, h - size - 8, stride):
        for x in range(8, w - size - 8, stride):
            if avoid[y:y + size, x:x + size].any():
                continue
            med = float(np.median(gray[y:y + size, x:x + size]))
            if med < 150 or med > 244:
                continue
            peak = float(np.percentile(dev[y:y + size, x:x + size], 99.5))
            if best is None or peak < best[2]:
                best = (x, y, peak)
    return best


def robust_std(x):
    """Per-channel standard deviation of x (N, 3) that a crack or an edge in the sample does not inflate (MAD)."""
    med = np.median(x, axis=0)
    return 1.4826 * np.median(np.abs(x - med), axis=0)


def synth_texture(shape, grain_std, mott_std, seed):
    """Made-up paper texture (h, w, 3) with the given per-channel strength: fine grain (mostly shared between the channels,
    like the real one), mottling at two scales. Noise has no features, so nothing repeats or mirrors, unlike a tiled patch."""
    rng = np.random.default_rng(seed)
    h, w = shape

    def unit(a):
        a = a - a.mean()
        return a / max(float(a.std()), 1e-6)

    def fine():
        n = _blur2d(rng.standard_normal((h, w)).astype(np.float32), GRAIN_SYN)
        return unit(n - _blur2d(n, GRAIN_SIGMA))

    shared = fine()
    grain = np.stack([0.9 * shared + 0.44 * fine() for _ in range(3)], axis=-1) * grain_std[None, None, :]
    mott = unit(_blur2d(rng.standard_normal((h, w)).astype(np.float32), MOTTLE_SIGMA))[..., None] * mott_std[None, None, :]
    mott += unit(_blur2d(rng.standard_normal((h, w)).astype(np.float32), 3 * MOTTLE_SIGMA))[..., None] * (0.8 * mott_std[None, None, :])
    return grain + mott


def paper_strengths(arr, avoid):
    """Strength of the fine grain and of the mottling of this slide's parchment, read from its plainest 120 px stretch (none of
    `avoid`). -> (grain_std (3,), mott_std (3,), (x, y, peak))."""
    found = plain_window(arr, avoid)
    if found is None:
        raise RuntimeError("no plain parchment window for the texture")
    tx, ty, peak = found
    patch = arr[ty:ty + TEXTURE_WIN, tx:tx + TEXTURE_WIN]
    soft_patch = _blur(patch, GRAIN_SIGMA)
    grain_std = robust_std((patch - soft_patch).reshape(-1, 3))
    mott_std = robust_std((soft_patch - _blur(patch, TEXTURE_SIGMA)).reshape(-1, 3))
    return grain_std, mott_std, (tx, ty, peak)


def reflect_index(n_out, n_src, start=0):
    k = (np.arange(n_out) + start) % (2 * n_src)
    return np.where(k < n_src, k, 2 * n_src - 1 - k)


def white_share(p, white, ink, tone_px):
    """Share of white (N,) in each pixel p (N,3). A pixel is a mix of white, ink and parchment, so it lies in the triangle
    of those three colours (tone_px (N,3) is the parchment colour at each pixel); its white share is the barycentric weight of
    the nearest point of the triangle. Nearest, so that a colour no mixture explains (a neutral dark rule, jpeg ringing)
    still gets a sensible share instead of a wild one."""
    W = white[None, :]
    e1 = ink[None, :] - W                                   # white -> ink
    e2 = tone_px - W                                        # white -> parchment
    d = p - W
    a11, a22, a12 = (e1 * e1).sum(1), (e2 * e2).sum(1), (e1 * e2).sum(1)
    b1, b2 = (e1 * d).sum(1), (e2 * d).sum(1)
    det = np.maximum(a11 * a22 - a12 * a12, 1e-3)
    s = (a22 * b1 - a12 * b2) / det                         # ink weight of the point in the plane
    t = (a11 * b2 - a12 * b1) / det                         # parchment weight
    cands = []
    # inside the triangle
    q = W + s[:, None] * e1 + t[:, None] * e2
    dist = np.where((s >= 0) & (t >= 0) & (s + t <= 1), ((p - q) ** 2).sum(1), np.inf)
    cands.append((dist, 1.0 - s - t))
    # edge white-ink
    s1 = np.clip(b1 / np.maximum(a11, 1e-6), 0, 1)
    cands.append((((p - (W + s1[:, None] * e1)) ** 2).sum(1), 1.0 - s1))
    # edge white-parchment
    t2 = np.clip(b2 / np.maximum(a22, 1e-6), 0, 1)
    cands.append((((p - (W + t2[:, None] * e2)) ** 2).sum(1), 1.0 - t2))
    # edge ink-parchment (no white)
    e3 = tone_px - ink[None, :]
    r = np.clip(((p - ink[None, :]) * e3).sum(1) / np.maximum((e3 * e3).sum(1), 1e-6), 0, 1)
    cands.append((((p - (ink[None, :] + r[:, None] * e3)) ** 2).sum(1), np.zeros(len(p))))
    best_d, best_u = cands[0]
    for dist_k, u_k in cands[1:]:
        better = dist_k < best_d
        best_d, best_u = np.where(better, dist_k, best_d), np.where(better, u_k, best_u)
    return np.clip(best_u, 0.0, 1.0)


def outside_ink(arr, by0):
    """The ink colour of the border rules, read where they run over plain parchment: just above the block, right of x 1790.
    -> (3,) array or None. The darkest quarter of the dark pixels there (the cores of the rules), median per channel."""
    y0, y1 = max(0, by0 - 130), max(0, by0 - 6)
    sub = arr[y0:y1, 1790:]
    if sub.size == 0:
        return None
    px = sub[sub.mean(axis=2) < 125]
    if len(px) < 40:
        return None
    px = px[np.argsort(px.mean(axis=1))]
    return np.median(px[:max(20, len(px) // 4)], axis=0)


def recolor_block(arr, slide, pill, debug=None):
    """Turn the blank white block back into paper and keep the ink drawn over it. `arr` is changed in place.
    pill: True when the logo pill sits in the corner (its pixels are left alone here, fill_pill rebuilds them).

    Every pixel of the block, and of the RIM px round it, is a mix of white, ink and parchment. Its white share is replaced by
    paper (white_share); the ink and the parchment in it stay as they were, so the rules keep their own colour, weight and
    soft edge along their whole length. Away from ink, the rim is plain paper that fades out over its outer px (the edge left
    a halo there: white bleeding out, a soft darker shadow, a cool colour shift). Slide 14 also has a thin outline round the
    block: a rectangle round it is plain paper."""
    h, w, _ = arr.shape
    (bx0, by0, bx1, by1), m0_full = find_block(arr)
    # everything below happens in a window: the block plus TONE_PAD px of real parchment around it
    wx0, wx1 = max(0, bx0 - TONE_PAD), min(w, bx1 + TONE_PAD)
    wy0, wy1 = max(0, by0 - TONE_PAD), min(h, by1 + TONE_PAD)
    win = arr[wy0:wy1, wx0:wx1].copy()
    gray = win.mean(axis=2)
    m0 = m0_full[wy0:wy1, wx0:wx1]

    closed = _filter_mask(_filter_mask(m0, CLOSE_SIZE, "max"), CLOSE_SIZE, "min")      # the block with the ink lines filled in
    box = np.zeros_like(m0)
    box[by0 - wy0 - 3:by1 - wy0 + 3, bx0 - wx0 - 3:bx1 - wx0 + 3] = True
    closed = (closed & box) | m0                                        # every white pixel is part of the block
    hard = np.zeros_like(m0)
    if slide in HARD_RECT:
        hl, hu, hi = HARD_RECT[slide]
        hard[by0 - wy0 - hu:by1 - wy0, bx0 - wx0 - hl:bx1 - wx0] = True
        hard[by0 - wy0 + hi:by1 - wy0, bx0 - wx0 + hi:bx1 - wx0] = False               # only the margin: the block keeps its ink
    base = closed | hard | m0
    dist = np.full(m0.shape, RIM + 1, np.int16)                         # px distance from the block, up to RIM
    dist[base] = 0
    for k in range(1, RIM + 1):
        dist[_filter_mask(base, 2 * k + 1, "max") & (dist > k)] = k
    rim = (dist >= 1) & (dist <= RIM) & ~closed & ~hard
    pill_mask = np.zeros_like(m0)
    if pill:
        _pb, (px0, py0, px1, py1), pm = pill_hole(arr)
        full = np.zeros((h, w), bool)
        full[py0:py1, px0:px1] = pm
        pill_mask = full[wy0:wy1, wx0:wx1]
        closed &= ~pill_mask
        hard &= ~pill_mask
        rim &= ~pill_mask
    zone = closed | hard | rim
    unknown = zone | pill_mask

    # --- paper tone: the real parchment just outside the zone (averaged without ink and white), interpolated across it ---
    smooth = np.asarray(Image.fromarray(np.clip(win + 0.5, 0, 255).astype(np.uint8))
                        .filter(ImageFilter.MedianFilter(9))).astype(np.float32)
    ink_like = (gray < smooth.mean(axis=2) - 30) | (gray < 100)         # thin dark lines (and anything very dark)
    good = ~unknown & ~_filter_mask(ink_like, 9, "max") & (win.min(axis=2) < WHITE_STRICT)   # (pale paper is still paper)
    gk = good.astype(np.float32)
    den = _blur2d(gk, TONE_SIGMA)
    avg = _blur(win * gk[..., None], TONE_SIGMA) / np.maximum(den, 1e-6)[..., None]   # smooth parchment field, no outliers
    ring = _filter_mask(unknown, 7, "max") & ~unknown                   # 1-3 px outside the zone
    known = ring & (den > 0.25)                                         # (a lone sample would make a spike in the fill)
    if int(known.sum()) < 300:
        raise RuntimeError(f"only {int(known.sum())} parchment pixels around the block")
    tone = tone_fill(avg, ~known)

    # --- paper grain: strength read from a plain stretch of this slide, the texture made up with it ---
    avoid = np.zeros((h, w), bool)
    avoid[max(0, by0 - 60):by1 + 60, max(0, bx0 - 60):bx1 + 60] = True
    avoid[CONTENT_H - 120:, :] = True
    avoid[:, 1790:] = True                                             # the corner flourish and rules
    avoid |= (arr.min(axis=2) >= WHITE_MIN)
    grain_std, mott_std, (tx, ty, peak) = paper_strengths(arr, avoid)
    paper = np.clip(tone + synth_texture((wy1 - wy0, wx1 - wx0), grain_std, mott_std, slide), 0, 255)

    # --- the colours: block white, ink (the darkest ink inside the block; else the rules outside it) ---
    white_level = np.median(win[m0], axis=0)
    ink_pix = win[closed & ~m0 & (gray < 130)]
    if len(ink_pix) > 40:
        ink_pix = ink_pix[np.argsort(ink_pix.mean(axis=1))]
        ink, ink_from = np.median(ink_pix[:max(20, len(ink_pix) // 6)], axis=0), "inside"
    else:
        ink, ink_from = outside_ink(arr, by0), "rules outside"
        if ink is None:
            ink, ink_from = np.array(INK_FALLBACK, np.float32), "fallback"

    out = win.copy()
    tone_gray = tone.mean(axis=2)
    near_ink = _filter_mask(gray < tone_gray - 30, 5, "max")           # dark pixels and the 2 px round them
    # rim away from ink: paper, fading out over the outer px
    plain_rim = rim & ~near_ink
    wgt = np.clip((RIM + 1 - dist) / float(RIM + 1 - RIM_FULL), 0.0, 1.0)[..., None]
    out[plain_rim] = (win * (1 - wgt) + paper * wgt)[plain_rim]
    # the block, and the rim next to ink: replace the white share only
    sel = (rim & near_ink) | closed
    u = white_share(win[sel], white_level, ink, tone[sel])
    u = np.clip((u - WHITE_DEAD) / (1.0 - WHITE_DEAD), 0.0, 1.0)
    mixed = win[sel] + u[:, None] * (paper[sel] - white_level[None, :])
    full_white = np.clip((u - 0.9) / 0.1, 0.0, 1.0)[:, None]            # (almost) pure white: plain paper, no jpeg noise
    out[sel] = mixed * (1 - full_white) + paper[sel] * full_white
    out[hard] = paper[hard]
    arr[wy0:wy1, wx0:wx1] = out
    if debug is not None:
        debug.update(tone=tone, paper=paper, win=win, window=(wx0, wy0, wx1, wy1), cg=dict(CG_STATS))

    left_over = int(((arr[by0:by1, bx0:bx1].min(axis=2)) >= WHITE_MIN).sum())
    return (f"block x {bx0}-{bx1} y {by0}-{by1} ({int(m0.sum())} white px), repainted {int(zone.sum())} px "
            f"(block {int(closed.sum())}, outline {int(hard.sum())}, rim {int(plain_rim.sum())}+{int((rim & near_ink).sum())}), "
            f"white left {left_over}, ink {np.round(ink).astype(int).tolist()} ({ink_from}), "
            f"white {np.round(white_level).astype(int).tolist()}, grain from ({tx},{ty}) peak {peak:.1f}, cg {CG_STATS.get('iters')}")


CASES = {n: "text" for n in range(1, 13)}
CASES.update({13: "pill", 14: "text", 15: "pill", 16: "pill", 17: "pill", 18: "pill", 19: "pill"})
CASES[1] = "smooth"          # the logo text sits on a stain edge: a donor would not match


def clean_one(path: Path) -> str:
    full = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    arr = full[:CONTENT_H]              # a view: the fills write into `full`; the white padding rows are never read
    n = int(path.stem[-2:])
    case = CASES[n]
    notes = []
    if n in BLOCK_SLIDES:
        notes.append(recolor_block(arr, n, pill=(case == "pill")))
    if case == "pill":
        notes.append(fill_pill(arr))
    elif case == "smooth":
        notes.append(fill_text_smooth(arr, n))
    else:
        notes.append(fill_text(arr))
    Image.fromarray(np.clip(full + 0.5, 0, 255).astype(np.uint8)).save(DST / path.name)
    return f"{path.name} [{case}]: " + " | ".join(notes)


def main():
    wanted = {int(a) for a in sys.argv[1:]}
    paths = [p for p in sorted(SRC.glob("slide-*.png")) if not wanted or int(p.stem[-2:]) in wanted]
    lines = []
    for p in paths:
        line = clean_one(p)
        print(line, flush=True)
        lines.append(line)
    name = "_check.txt" if not wanted else "_check-partial.txt"
    (DST / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
