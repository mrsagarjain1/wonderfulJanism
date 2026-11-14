# -*- coding: utf-8 -*-
"""Read-only check of rahasy-1.srt: which blocks have far less text than their duration allows (cut off)?
Output: build\\srt_gaps.log (UTF-8)."""
import re

SRC = r"C:\Users\user\Documents\philosphy\wonderfulJanism\rahasy-1.srt"
LOG = r"C:\Users\user\Documents\philosphy\wonderfulJanism\build\srt_gaps.log"
raw = open(SRC, encoding="utf-8", errors="replace").read()
blocks = re.split(r"\r?\n\r?\n", raw.strip())
rows = []


def sec(t):
    h, m, rest = t.split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


for b in blocks:
    parts = b.splitlines()
    if len(parts) < 3:
        continue
    m = re.match(r"(\d+:\d+:\d+,\d+) --> (\d+:\d+:\d+,\d+)", parts[1])
    if not m:
        continue
    s, e = sec(m.group(1)), sec(m.group(2))
    text = " ".join(parts[2:]).strip()
    rows.append((int(parts[0]), s, e, text))

out = []
out.append("blocks: %d | file covers %.1f min" % (len(rows), rows[-1][2] / 60))
normal = [len(t) / (e - s) for (_, s, e, t) in rows if (e - s) >= 3 and "\ufffd" not in t and len(t) > 20]
med = sorted(normal)[len(normal) // 2]
out.append("typical text rate in blocks that look complete: %.1f characters per second" % med)
flag = []
for (n, s, e, t) in rows:
    d = e - s
    cut = t.endswith("\ufffd") or "\ufffd" in t[-3:]
    sparse = d >= 14 and (len(t) / d) < 0.55 * med
    if (cut or sparse) and not (n <= 16):
        flag.append((n, s, e, d, len(t), len(t.encode("utf-8")), cut))
tot = sum(f[3] for f in flag)
out.append("")
out.append("BLOCKS THAT LOOK CUT OFF (long block, little text) - %d blocks, %.1f minutes of audio (invocation excluded)" % (len(flag), tot / 60))
for (n, s, e, d, c, by, cut) in flag:
    out.append("  block %3d  %2d:%02d-%2d:%02d  %4.0f s  %3d chars (%3d bytes)  expected about %3.0f chars  %s" % (
        n, s // 60, s % 60, e // 60, e % 60, d, c, by, d * med, "ends mid-character" if cut else ""))
out.append("")
out.append("bytes per cut-off block (a fixed cap would show the same number): " + ", ".join(sorted({str(f[5]) for f in flag})[:12]))
open(LOG, "w", encoding="utf-8").write("\n".join(out) + "\n")
