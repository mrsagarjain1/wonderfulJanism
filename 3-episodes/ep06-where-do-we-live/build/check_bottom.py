# -*- coding: utf-8 -*-
"""Is the strip above the Gemini Notebook pill free of slide content on every exported ep05 slide?

The pill sits at x 1761-1916, y 1037-1072. remove_slide_logo.py rebuilds that corner from the 48 rows above it
(x 1752-1919, y 984-1031), so that strip must hold only paper and the torn edge. Prints, per slide, the count of
dark pixels (ink) and of pixels that differ strongly from the strip's own median colour.
"""
from pathlib import Path

import numpy as np
from PIL import Image

SRC = Path(__file__).resolve().parent / "slides"

for path in sorted(SRC.glob("slide-*.png")):
    arr = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    strip = arr[984:1032, 1752:1920, :]
    paper = strip.min(axis=2) < 236
    ink = int((strip.max(axis=2) < 120).sum())
    med = np.median(strip[paper], axis=0) if paper.any() else np.array([0, 0, 0])
    far = int((np.linalg.norm(strip - med, axis=2)[paper] > 70).sum())
    print(f"{path.name}: dark ink {ink}, strongly different paper pixels {far}, paper share {paper.mean():.0%}")
