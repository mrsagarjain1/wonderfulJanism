# -*- coding: utf-8 -*-
"""Look for the signs of a bad VoiceStudio line in ep05.mp3 that the text audit cannot see.

1. Voice where no script word is (a laugh, a breath burst, noise or an extra phrase between lines): voiced runs of
   0.25 s or more that no aligned word covers, even with 0.3 s of slack on each side.
2. Rushed or dragged speech: words per second of each line (8+ words), the fastest and slowest few, next to the
   episode's median.

Run from the workspace root:  py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\check_voice_outliers.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ep05_align import HOP, make_alignment, speech_frames   # noqa: E402


def mmss(t):
    return f"{int(t // 60)}:{t % 60:05.2f}"


def main():
    result = make_alignment()
    items = result["items"]
    voice = speech_frames()
    covered = np.zeros(len(voice), dtype=bool)
    slack = 0.3
    for it in items:
        a = max(0, int((it["start"] - slack) / HOP))
        b = min(len(voice), int((it["end"] + slack) / HOP) + 1)
        covered[a:b] = True
    stray = voice & ~covered
    runs, i = [], 0
    while i < len(stray):
        if stray[i]:
            j = i
            while j < len(stray) and stray[j]:
                j += 1
            if (j - i) * HOP >= 0.25:
                runs.append((i * HOP, j * HOP))
            i = j
        else:
            i += 1
    print(f"voice outside every script word (>= 0.25 s, 0.3 s slack): {len(runs)} stretch(es)")
    for a, b in runs:
        print(f"  {mmss(a)} - {mmss(b)}  ({b - a:.2f} s)")

    rates = []
    first, last, count = {}, {}, {}
    for it in items:
        n = it["line"]
        first.setdefault(n, it["start"])
        last[n] = it["end"]
        count[n] = count.get(n, 0) + 1
    for n in first:
        words, span = count[n], last[n] - first[n]
        if words >= 8 and span > 0:
            rates.append((words / span, n, words, span))
    median = float(np.median([r[0] for r in rates]))
    print(f"\nwords per second over {len(rates)} lines of 8+ words: median {median:.2f}")
    lines = result["script"]["lines"]
    for title, picked in (("fastest", sorted(rates, reverse=True)[:5]), ("slowest", sorted(rates)[:5])):
        print(f"{title}:")
        for rate, n, words, span in picked:
            print(f"  {mmss(first[n])}  {lines[n]['speaker']:8s} {rate:4.2f} w/s  ({words} words, {span:.1f} s)  "
                  f"{lines[n]['text'][:60]}")


if __name__ == "__main__":
    main()
