# -*- coding: utf-8 -*-
"""List every script line whose first word starts in the middle of a stretch of voice.

Each script line is a separate voice clip, joined to the next with a pause, so a line should begin where the voice
comes in after silence. A first word that starts while the voice has already been on for a while means Whisper put it on
the tail of the previous word (it then shows up early, or overlaps the previous cue), or put it late (the mirror case).
check_cue_onsets.py cannot see this: it treats a cue that starts on a voiced frame as on time.

Run from the build folder:  py -3.12 check_line_starts.py [min_seconds_into_run]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ep09_align import HOP, make_alignment, speech_frames   # noqa: E402


def frame(t):
    return int(round(t / HOP))


def main():
    limit = float(sys.argv[1]) if len(sys.argv) > 1 else 0.06
    voice = speech_frames()
    items = make_alignment()["items"]
    n = len(voice)
    first_of_line = {}
    for k, it in enumerate(items):
        first_of_line.setdefault(it["line"], k)
    rows = []
    for line, k in sorted(first_of_line.items()):
        it = items[k]
        i0 = min(n - 1, frame(it["start"]))
        if not voice[i0]:
            continue
        rs = i0
        while rs > 0 and voice[rs - 1]:
            rs -= 1
        re_ = i0
        while re_ < n and voice[re_]:
            re_ += 1
        into = (i0 - rs) * HOP
        if into <= limit:
            continue
        nxt = re_
        while nxt < n and not voice[nxt]:
            nxt += 1
        prev = items[k - 1] if k else None
        rows.append((line, it, rs * HOP, re_ * HOP, nxt * HOP, prev, into))
    print(f"line starts: {len(first_of_line)}, starting more than {limit:.2f} s into a voice run: {len(rows)}")
    for line, it, rs, re_, nxt, prev, into in rows:
        pv = f"prev '{prev['text']}' {prev['start']:.2f}-{prev['end']:.2f} {prev['speaker']}" if prev else "-"
        print(f"L{line + 1:<3} {it['speaker']:<8} '{it['text']}' {it['start']:.2f}-{it['end']:.2f}  run {rs:.2f}-{re_:.2f} "
              f"(into run {into:.2f} s, run left {re_ - it['start']:.2f} s, next onset {nxt:.2f})  {pv}")


if __name__ == "__main__":
    main()
