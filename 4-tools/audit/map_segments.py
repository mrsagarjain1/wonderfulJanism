# -*- coding: utf-8 -*-
"""Find which cached segment file holds each flagged line, by matching sample bytes inside the stitched WAV.
Output: build\\map_segments.log (UTF-8)."""
import glob
import os
import time
import wave

import numpy as np

STITCHED = r"C:\Users\user\AppData\Roaming\OmniVoice\outputs\longform_cache\b5ca19d99987555dc1e4.wav"
SEGDIR = r"C:\Users\user\AppData\Roaming\OmniVoice\outputs\longform_cache\segments"
LOG = r"C:\Users\user\Documents\philosphy\wonderfulJanism\build\map_segments.log"
# line number : approximate window in the stitched audio (seconds), from align_lines.log
FLAGGED = {2: (6.4, 33.9), 90: (595.9, 603.6), 123: (822.5, 827.6), 137: (914.6, 922.5), 169: (1102.4, 1107.1), 171: (1111.3, 1116.0)}
out = []


def log(m=""):
    out.append(str(m))


with wave.open(STITCHED) as w:
    sr, nch, sw, nfr = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
log("stitched: %d Hz, %d ch, %d-bit, %.1f s" % (sr, nch, sw * 8, nfr / sr))
raw = open(STITCHED, "rb").read()
data_off = raw.find(b"data") + 8
stitched = raw[data_off:]
bps = sr * nch * sw  # bytes per second

segs = []
for f in glob.glob(os.path.join(SEGDIR, "*.wav")):
    if os.path.getmtime(f) < time.mktime(time.strptime("2026-11-09 12:00", "%Y-%m-%d %H:%M")):
        continue
    try:
        with wave.open(f) as w:
            segs.append((w.getnframes() / w.getframerate(), f, w.getframerate()))
    except Exception:
        pass
log("segment files written since 12:00 today: %d" % len(segs))
log("")

for line, (t0, t1) in FLAGGED.items():
    win = t1 - t0
    lo, hi = max(0.0, t0 - 25), t1 + 25
    region = stitched[int(lo * bps):int(hi * bps)]
    hits = []
    for d, f, srate in segs:
        if d > win + 1.0 or d < 1.0:
            continue
        with wave.open(f) as w:
            n = w.getnframes()
            w.setpos(max(0, n // 2 - 1000))
            probe = w.readframes(2000)
        pos = region.find(probe)
        if pos >= 0:
            start = lo + pos / bps - (max(0, n // 2 - 1000)) / srate
            hits.append((d, f, start))
    log("LINE %d window %.1f-%.1f s (%.1f s)" % (line, t0, t1, win))
    if not hits:
        log("   no exact byte match among segments of suitable length")
    for d, f, start in hits:
        log("   segment %s  duration %.2f s  starts at %.2f s in the episode  written %s" % (
            os.path.basename(f), d, start, time.strftime("%H:%M:%S", time.localtime(os.path.getmtime(f)))))
open(LOG, "w", encoding="utf-8").write("\n".join(out) + "\n")
