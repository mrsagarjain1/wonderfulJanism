# -*- coding: utf-8 -*-
"""Merge the re-transcribed pieces into the original SRT.

Usage:  py -3.12 merge_full_srt.py [source-folder]     (default 2-sources\\rahasy-1)
Reads   transcript\\rahasy-1.srt  and  transcript\\retranscribe-pieces.json  (made by retranscribe_gaps.py)
Writes  transcript\\rahasy-1-full.srt          original blocks, with every cut-off block replaced by the new text
        transcript\\rahasy-1-full.txt          plain text, one block per line (same style as rahasy-1.txt)
        transcript\\rahasy-1-full-timed.txt    one block per line with its [mm:ss] start, for reading and auditing
        gaps-report.txt                       per range: old text vs new text, characters, pieces that need a listen
The original rahasy-1.srt and rahasy-1.txt are never changed.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "2-sources" / "rahasy-1"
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
        rows.append((int(p[0]), g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000,
                     g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000, " ".join(p[2:]).strip()))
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
    return f"{int(t // 60):d}:{int(t % 60):02d}"


rows = read_srt(TR / "rahasy-1.srt")
data = json.loads((TR / "retranscribe-pieces.json").read_text(encoding="utf-8"))
ranges = data["ranges"]
capped_nums = {n for g in ranges for n in g["blocks"]}

new_blocks = []   # (start, end, text, flags)
flags_all = []
for piece in data["pieces"]:
    for s in piece["segments"]:
        text = s["text"].strip()
        if not text:
            continue
        flags = []
        dur = max(0.1, s["end"] - s["start"])
        cps = len(text) / dur
        if cps < 5 or cps > 22:
            flags.append(f"{cps:.1f} chars/s")
        if s["no_speech_prob"] > 0.6:
            flags.append(f"no_speech {s['no_speech_prob']}")
        if s["avg_logprob"] < -1.0:
            flags.append(f"logprob {s['avg_logprob']}")
        if s["compression_ratio"] > 2.4:
            flags.append(f"repetition {s['compression_ratio']}")
        new_blocks.append((s["start"], s["end"], text, flags))
        if flags:
            flags_all.append((s["start"], s["end"], text, flags))

merged = [(s, e, t) for (n, s, e, t) in rows if n not in capped_nums] + [(s, e, t) for (s, e, t, _f) in new_blocks]
merged.sort(key=lambda r: (r[0], r[1]))

with open(TR / "rahasy-1-full.srt", "w", encoding="utf-8", newline="\n") as f:
    for i, (s, e, t) in enumerate(merged, 1):
        f.write(f"{i}\n{ts(s)} --> {ts(e)}\n{t}\n\n")
(TR / "rahasy-1-full.txt").write_text("\n".join(t for (_s, _e, t) in merged) + "\n", encoding="utf-8")
(TR / "rahasy-1-full-timed.txt").write_text("\n".join(f"[{mmss(s)}] {t}" for (s, _e, t) in merged) + "\n", encoding="utf-8")

rep = []
old_total = sum(len(t) for (n, s, e, t) in rows if n in capped_nums)
new_total = sum(len(t) for (_s, _e, t, _f) in new_blocks)
rep.append("GAPS REPORT: the cut-off blocks of rahasy-1.srt, re-transcribed in pieces of about 10 s")
rep.append(f"original blocks replaced: {len(capped_nums)} | text before: {old_total} characters | text now: {new_total} characters")
rep.append(f"blocks in the full SRT: {len(merged)} (original had {len(rows)})")
rep.append("")
for gi, g in enumerate(ranges, 1):
    olds = [(n, s, e, t) for (n, s, e, t) in rows if n in g["blocks"]]
    news = [b for b in new_blocks if b[0] >= g["start"] - 0.05 and b[1] <= g["end"] + 0.5]
    rep.append(f"RANGE {gi}: {mmss(g['start'])}-{mmss(g['end'])}  (original blocks {g['blocks'][0]}-{g['blocks'][-1]})")
    rep.append(f"  before: {sum(len(t) for (_n, _s, _e, t) in olds)} characters | now: {sum(len(b[2]) for b in news)} characters")
    for (n, s, e, t) in olds:
        rep.append(f"  OLD [{mmss(s)}] {t}")
    for (s, e, t, fl) in news:
        rep.append(f"  NEW [{mmss(s)}] {t}" + (f"   <-- check: {', '.join(fl)}" if fl else ""))
    rep.append("")
rep.append(f"PIECES THAT NEED A LISTEN ({len(flags_all)}):")
for (s, e, t, fl) in flags_all:
    rep.append(f"  [{mmss(s)}-{mmss(e)}] {', '.join(fl)} | {t[:90]}")
(TR / "gaps-report.txt").write_text("\n".join(rep) + "\n", encoding="utf-8")
print(f"merged {len(merged)} blocks | old {old_total} chars -> new {new_total} chars | {len(flags_all)} pieces flagged")
