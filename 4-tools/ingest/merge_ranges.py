# -*- coding: utf-8 -*-
"""Merge re-transcribed pieces into rahasy-1-full.srt by time (second pass, after find_thin_ranges.py).

Usage:  py -3.12 merge_ranges.py [source-folder] [pieces file]
        defaults: 2-sources\\rahasy-1  and  retranscribe-thin-pieces.json
For every range in the pieces file, blocks of rahasy-1-full.srt that overlap the range by more than half their
length are dropped and the new segments are added. The old file is kept as rahasy-1-full.before-<pieces name>.srt.
Rewrites rahasy-1-full.srt / .txt / -full-timed.txt and appends a section to gaps-report.txt.
"""
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "2-sources" / "rahasy-1"
PIECES = sys.argv[2] if len(sys.argv) > 2 else "retranscribe-thin-pieces.json"
TR = SRC / "transcript"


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
        rows.append((g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000, g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000, " ".join(p[2:]).strip()))
    return rows


def ts(t):
    t = max(0.0, t)
    h, rem = divmod(int(t), 3600)
    m, s = divmod(rem, 60)
    ms = int(round((t - int(t)) * 1000))
    if ms == 1000:
        ms, s = 0, s + 1
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def mmss(t):
    return f"{int(t // 60)}:{int(t % 60):02d}"


base_path = TR / "rahasy-1-full.srt"
rows = read_srt(base_path)
data = json.loads((TR / PIECES).read_text(encoding="utf-8"))
ranges = data["ranges"]
new = []
for piece in data["pieces"]:
    for s in piece["segments"]:
        if s["text"].strip():
            new.append((s["start"], s["end"], s["text"].strip(), piece["range"]))


def overlap(a0, a1, b0, b1):
    return max(0.0, min(a1, b1) - max(a0, b0))


kept, dropped = [], []
for (s, e, t) in rows:
    d = max(0.01, e - s)
    if any(overlap(s, e, g["start"], g["end"]) / d > 0.5 for g in ranges):
        dropped.append((s, e, t))
    else:
        kept.append((s, e, t))

shutil.copy2(base_path, TR / f"rahasy-1-full.before-{Path(PIECES).stem}.srt")
merged = sorted(kept + [(s, e, t) for (s, e, t, _r) in new], key=lambda r: (r[0], r[1]))
with open(base_path, "w", encoding="utf-8", newline="\n") as f:
    for i, (s, e, t) in enumerate(merged, 1):
        f.write(f"{i}\n{ts(s)} --> {ts(e)}\n{t}\n\n")
(TR / "rahasy-1-full.txt").write_text("\n".join(t for (_s, _e, t) in merged) + "\n", encoding="utf-8")
(TR / "rahasy-1-full-timed.txt").write_text("\n".join(f"[{mmss(s)}] {t}" for (s, _e, t) in merged) + "\n", encoding="utf-8")

rep = ["", f"SECOND PASS ({PIECES}): ranges with thin or missing text, transcribed again in pieces of about 10 s",
       f"blocks dropped: {len(dropped)} | new blocks: {len(new)} | blocks in the full SRT now: {len(merged)}"]
for gi, g in enumerate(ranges, 1):
    rep.append(f"RANGE {gi}: {mmss(g['start'])}-{mmss(g['end'])}")
    for (s, e, t) in dropped:
        if overlap(s, e, g["start"], g["end"]) > 0:
            rep.append(f"  OLD [{mmss(s)}] {t}")
    for (s, e, t, r) in new:
        if r == gi:
            rep.append(f"  NEW [{mmss(s)}] {t}")
with open(TR / "gaps-report.txt", "a", encoding="utf-8") as f:
    f.write("\n".join(rep) + "\n")
print(f"dropped {len(dropped)} | added {len(new)} | total {len(merged)}")
