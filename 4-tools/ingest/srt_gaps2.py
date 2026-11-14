# -*- coding: utf-8 -*-
"""Read-only: every SRT block of 25 s or more, with its text length, to find the cut-off signature.
Usage: py -3.12 srt_gaps2.py [srt file]   (default: 2-sources\\rahasy-1\\transcript\\rahasy-1.srt)
Output: 4-tools\\_logs\\srt_gaps2.log (UTF-8)."""
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "2-sources" / "rahasy-1" / "transcript" / "rahasy-1.srt")
LOG = str(ROOT / "4-tools" / "_logs" / "srt_gaps2.log")
raw = open(SRC, encoding="utf-8", errors="replace").read()
rows = []


def sec(t):
    h, m, rest = t.split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


for b in re.split(r"\r?\n\r?\n", raw.strip()):
    p = b.splitlines()
    if len(p) < 3:
        continue
    m = re.match(r"(\d+:\d+:\d+,\d+) --> (\d+:\d+:\d+,\d+)", p[1])
    if m:
        rows.append((int(p[0]), sec(m.group(1)), sec(m.group(2)), " ".join(p[2:]).strip()))

# normal (short) blocks: how many characters per second do they hold?
short = [len(t) / (e - s) for (_, s, e, t) in rows if 3 <= (e - s) <= 12 and len(t) > 30]
short.sort()
out = []
out.append("short blocks (3-12 s): median %.1f chars/s, 90th percentile %.1f chars/s" % (short[len(short) // 2], short[int(len(short) * 0.9)]))
long_ = [(n, s, e, t) for (n, s, e, t) in rows if (e - s) >= 25 and n > 16]
out.append("blocks of 25 s or more (after the invocation): %d, total %.1f min" % (len(long_), sum(e - s for (_, s, e, _) in long_) / 60))
out.append("")
caps = []
for (n, s, e, t) in long_:
    d = e - s
    sig = 190 <= len(t) <= 240
    out.append("  block %3d  %2d:%02d-%2d:%02d  %4.0f s  %3d chars  %s" % (n, s // 60, s % 60, e // 60, e % 60, d, len(t), "<-- about 210 chars: looks capped" if sig else ""))
    if sig or len(t) < 120:
        caps.append((n, s, e, d, len(t)))
rate = short[int(len(short) * 0.9)]  # fast, dense speech
missing = sum(max(0.0, d - c / rate) for (_, _, _, d, c) in caps)
out.append("")
out.append("%d blocks look capped or nearly empty, together %.1f min of audio; at the fast rate of %.1f chars/s the text present covers all but about %.1f min of it" % (
    len(caps), sum(c[3] for c in caps) / 60, rate, missing / 60))
out.append("chars of the capped ones: " + str(sorted(Counter(c[4] for c in caps if c[4] >= 190).items())))
out.append("")
out.append("TIME RANGES TO RE-LISTEN (merged): " + "; ".join("%d:%02d-%d:%02d" % (s // 60, s % 60, e // 60, e % 60) for (_, s, e, _, _) in caps))
open(LOG, "w", encoding="utf-8").write("\n".join(out) + "\n")
