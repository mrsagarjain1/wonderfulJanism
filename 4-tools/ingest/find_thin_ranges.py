# -*- coding: utf-8 -*-
"""Second look at a repaired SRT: find places where speech may still be missing.

Two signs of lost text that the 25-second test of srt_gaps2.py does not catch:
  thin block  a block of 8 s or more with fewer than 5 characters per second
              (or 5 s or more with fewer than 2.5), usually a sentence that stops after a few words
  hole        a silence of 6 s or more between two blocks, where speech was dropped
Usage:  py -3.12 find_thin_ranges.py [source-folder] [srt name]
        defaults: 2-sources\\rahasy-1  and  rahasy-1-full.srt;  the first 150 s (the opening chant) are skipped
Writes  <source>\\transcript\\thin-ranges.json  and  thin-ranges.txt
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "2-sources" / "rahasy-1"
NAME = sys.argv[2] if len(sys.argv) > 2 else "rahasy-1-full.srt"
TR = SRC / "transcript"
SKIP_BEFORE_S = 150.0


def read_srt(path):
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    rows = []
    for b in re.split(r"\r?\n\r?\n", raw.strip()):
        p = b.splitlines()
        if len(p) < 3:
            continue
        m = re.match(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", p[1])
        if not m:
            continue
        g = [int(v) for v in m.groups()]
        rows.append((int(p[0]), g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000,
                     g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000, " ".join(p[2:]).strip()))
    return rows


def mmss(t):
    return f"{int(t // 60)}:{int(t % 60):02d}"


rows = [r for r in read_srt(TR / NAME) if r[2] > SKIP_BEFORE_S]
found = []   # (start, end, kind, detail)
for i, (n, s, e, t) in enumerate(rows):
    d = e - s
    cps = len(t) / d if d else 99
    if (d >= 8 and cps < 5.0) or (d >= 5 and cps < 2.5):
        found.append((s, e, "thin", f"{d:.0f} s, {len(t)} chars, {cps:.1f} chars/s: {t[:50]}"))
    if i + 1 < len(rows):
        gap = rows[i + 1][1] - e
        if gap >= 6.0:
            found.append((e, rows[i + 1][1], "hole", f"{gap:.0f} s of silence between blocks {n} and {rows[i + 1][0]}"))

found.sort()
merged = []
for s, e, kind, detail in found:
    if merged and s - merged[-1]["end"] <= 1.0:
        merged[-1]["end"] = max(merged[-1]["end"], e)
        merged[-1]["why"].append(f"{kind}: {detail}")
    else:
        merged.append({"start": s, "end": e, "why": [f"{kind}: {detail}"]})

total = sum(g["end"] - g["start"] for g in merged)
(TR / "thin-ranges.json").write_text(json.dumps(merged, ensure_ascii=False, indent=1), encoding="utf-8")
lines = [f"{len(merged)} ranges, {total:.0f} s ({total / 60:.1f} min) to check again, from {NAME}"]
for g in merged:
    lines.append(f"{mmss(g['start'])}-{mmss(g['end'])} ({g['end'] - g['start']:.0f} s)")
    lines += ["    " + w for w in g["why"]]
(TR / "thin-ranges.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(lines[0])
