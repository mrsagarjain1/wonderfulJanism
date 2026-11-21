# -*- coding: utf-8 -*-
"""Audit the ep05 render against script.txt before any video work (runaway or missing lines, odd pace).

Reads build\\ep05-whisper-pieces.json (transcribe_ep05.py) and script.txt through ep05_align.
Writes (UTF-8, read them with the file reader, not the console):
  build\\ep05-audit.txt     summary, flagged lines, long unmatched stretches, per-line table
  build\\ep05-timeline.txt  [m:ss] Speaker: start of every script line, to choose slide anchors

Run from the workspace root:  py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\audit_ep05.py
"""
import sys
from collections import Counter
from pathlib import Path

from ep05_align import BUILD, make_alignment

WORDS_PER_SEC = 2.7          # typical pace of these voices
PAUSE_TAG_SEC = 0.4


def mmss(t):
    return f"{int(t // 60):d}:{t % 60:04.1f}"


def main():
    result = make_alignment()
    script, asr, items = result["script"], result["asr"], result["items"]
    lines = script["lines"]
    out = []

    kinds = Counter(it["kind"] for it in items)
    out.append(f"script words {len(script['tokens'])}, Whisper words {len(asr)}, match ratio {result['ratio']:.4f}")
    out.append(f"aligned {len(items)}: " + ", ".join(f"{k}={v}" for k, v in sorted(kinds.items())) +
               f"; missing (left out) {len(result['missing'])}; unmatched Whisper runs {len(result['inserts'])}")
    if items:
        out.append(f"first word at {items[0]['start']:.2f} s, last word ends {items[-1]['end']:.2f} s")
    out.append("")

    per_line = {}
    for it in items:
        per_line.setdefault(it["line"], []).append(it)
    missing_by_line = Counter(script["line_of"][i] for i in result["missing"])

    rows, flags = [], []
    for line in lines:
        got = per_line.get(line["n"], [])
        count = line["count"]
        if not got:
            rows.append((line, None))
            flags.append((line, "NO WORDS ALIGNED"))
            continue
        start, end = got[0]["start"], got[-1]["end"]
        equal = sum(1 for g in got if g["kind"] == "equal")
        frac = equal / max(1, count)
        dur = end - start
        expected = count / WORDS_PER_SEC
        reasons = []
        if count >= 5 and frac < 0.55:
            reasons.append(f"low match {frac:.0%}")
        if dur > 2.0 * expected + 2.0:
            reasons.append(f"long {dur:.1f}s vs about {expected:.1f}s")
        if count >= 6 and dur < 0.45 * expected:
            reasons.append(f"short {dur:.1f}s vs about {expected:.1f}s")
        if missing_by_line[line["n"]] >= 3:
            reasons.append(f"{missing_by_line[line['n']]} words missing")
        rows.append((line, (start, end, frac, dur, expected)))
        if reasons:
            flags.append((line, "; ".join(reasons)))

    out.append(f"FLAGGED LINES: {len(flags)}")
    for line, why in flags:
        got = per_line.get(line["n"], [])
        out.append(f"- line {line['n'] + 1} (file line {line['file_line']}) {line['speaker']}: {why}")
        out.append(f"    script : {line['text'][:200]}")
        if got:
            lo, hi = got[0]["start"] - 0.3, got[-1]["end"] + 0.3
            heard = " ".join(w["text"] for w in asr if lo <= w["start"] <= hi)
            out.append(f"    [{mmss(got[0]['start'])}-{mmss(got[-1]['end'])}] heard : {heard[:260]}")
    out.append("")

    out.append("UNMATCHED WHISPER RUNS OF 3+ WORDS (text Whisper heard that the script does not have):")
    long_runs = 0
    for j1, j2 in result["inserts"]:
        if j2 - j1 >= 3:
            long_runs += 1
            out.append(f"- [{mmss(asr[j1]['start'])}-{mmss(asr[j2 - 1]['end'])}] "
                       + " ".join(w["text"] for w in asr[j1:j2])[:200])
    if not long_runs:
        out.append("- none")
    out.append("")

    out.append("SCRIPT RUNS LEFT OUT (4+ words Whisper did not hear):")
    runs, cur = [], []
    for i in result["missing"]:
        if cur and i == cur[-1] + 1:
            cur.append(i)
        else:
            if cur:
                runs.append(cur)
            cur = [i]
    if cur:
        runs.append(cur)
    shown = 0
    for r in runs:
        if len(r) >= 4:
            shown += 1
            ln = script["line_of"][r[0]]
            out.append(f"- line {ln + 1} ({lines[ln]['speaker']}): " + " ".join(script["tokens"][i] for i in r)[:160])
    if not shown:
        out.append("- none")
    out.append("")

    out.append("WHISPER SEGMENTS WITH LOW CONFIDENCE (avg_logprob < -1.0, compression > 2.4 or no_speech > 0.6):")
    weak = 0
    for seg in result["segments"]:
        if seg.get("avg_logprob", 0) < -1.0 or seg.get("compression_ratio", 0) > 2.4 or seg.get("no_speech_prob", 0) > 0.6:
            weak += 1
            out.append(f"- [{mmss(seg['start'])}-{mmss(seg['end'])}] lp={seg['avg_logprob']} cr={seg['compression_ratio']} "
                       f"nsp={seg['no_speech_prob']} | {seg['text'][:140]}")
    if not weak:
        out.append("- none")
    out.append("")

    out.append("GAPS OF 1.5 s OR MORE BETWEEN SPOKEN LINES:")
    gaps = 0
    prev_end = None
    for line, data in rows:
        if data is None:
            continue
        if prev_end is not None and data[0] - prev_end >= 1.5:
            gaps += 1
            out.append(f"- {mmss(prev_end)} -> {mmss(data[0])} ({data[0] - prev_end:.1f} s) before line {line['n'] + 1}")
        prev_end = data[1]
    if not gaps:
        out.append("- none")
    out.append("")

    out.append("PER LINE: n  file  start-end  speaker  words  matched  seconds (about)")
    for line, data in rows:
        if data is None:
            out.append(f"{line['n'] + 1:3d} {line['file_line']:4d}  --  {line['speaker']:8s} {line['count']:3d}")
            continue
        start, end, frac, dur, expected = data
        out.append(f"{line['n'] + 1:3d} {line['file_line']:4d}  {mmss(start)}-{mmss(end)}  {line['speaker']:8s} "
                   f"{line['count']:3d}  {frac:4.0%}  {dur:5.1f} ({expected:4.1f})")

    (BUILD / "ep05-audit.txt").write_text("\n".join(out) + "\n", encoding="utf-8")

    tl = []
    for line, data in rows:
        stamp = "  ?:??" if data is None else f"{int(data[0] // 60):2d}:{int(data[0] % 60):02d}"
        tl.append(f"[{stamp}] {line['n'] + 1:3d} {line['speaker']}: {line['text'][:110]}")
    (BUILD / "ep05-timeline.txt").write_text("\n".join(tl) + "\n", encoding="utf-8")
    print(f"ratio {result['ratio']:.4f}; flagged {len(flags)}; wrote ep05-audit.txt and ep05-timeline.txt")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
