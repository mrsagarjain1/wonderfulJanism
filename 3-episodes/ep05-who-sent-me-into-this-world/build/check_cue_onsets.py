# -*- coding: utf-8 -*-
"""Compare every caption cue's start with the real start of speech in ep05.mp3.

Whisper often puts the first word after a pause too early, so a cue can show up while the room is still quiet. For
each cue that starts in silence, the script finds when speech really begins and reports the gap ("early"). It also
reports cues that stay up long after the last sound ("late").

Run from the workspace root:  py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\check_cue_onsets.py [early_limit]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ep05_align import HOP, make_alignment, speech_frames   # noqa: E402
from make_ep05_assets import make_cues, mmss                 # noqa: E402


def main():
    limit = float(sys.argv[1]) if len(sys.argv) > 1 else 0.35
    speech = speech_frames()
    items = make_alignment()["items"]
    cues = make_cues(items)
    early, late = [], []
    behind = []                      # cue appears after the voice began, with the screen blank in between
    prev_end = 0.0
    for cue in cues:
        i0 = int(cue["start"] / HOP)
        if speech[i0]:
            o = i0
            while o > 0 and speech[o - 1] and (i0 - o) * HOP < 2.0:
                o -= 1
            onset = o * HOP
            if prev_end <= onset + 0.05 and cue["start"] - onset > 0.25 and (i0 - o) * HOP < 2.0:
                behind.append((cue["start"] - onset, cue))
        prev_end = cue["end"]
        i1 = int(cue["end"] / HOP)
        if not speech[max(0, i0 - 2):i0 + 6].any():                 # the cue starts in silence
            j = i0
            while j < min(len(speech), i1) and not speech[j]:
                j += 1
            early.append((j * HOP - cue["start"], cue))
        last = None
        for j in range(min(len(speech), i1) - 1, i0 - 1, -1):
            if speech[j]:
                last = (j + 1) * HOP
                break
        if last is not None and cue["end"] - last > 0.8:
            late.append((cue["end"] - last, cue))
    for name, rows in (("early", early), ("late", late)):
        print(f"cues shown {name}: >{limit:.2f} s: {sum(1 for d, _ in rows if d > limit)}, "
              f">0.5 s: {sum(1 for d, _ in rows if d > 0.5)}, >0.8 s: {sum(1 for d, _ in rows if d > 0.8)}, "
              f">1.2 s: {sum(1 for d, _ in rows if d > 1.2)} (of {len(cues)} cues)")
    blank = []                       # the screen holds no caption while the voice is on (time between two cues)
    for k, cue in enumerate(cues[:-1]):
        a, b = int(cue["end"] / HOP), int(cues[k + 1]["start"] / HOP)
        talk = float(speech[a:b].sum()) * HOP
        if talk > 0.3:
            blank.append((talk, cue))
    print(f"gaps between cues that hold the voice for >0.3 s: {len(blank)}, >0.5 s: "
          f"{sum(1 for d, _ in blank if d > 0.5)}, >1.0 s: {sum(1 for d, _ in blank if d > 1.0)}")
    for d, cue in sorted(blank, key=lambda r: -r[0])[:15]:
        print(f"  after {mmss(cue['end'])}  {d:4.2f} s of voice with no caption  | {cue['text'].replace(chr(10), ' / ')}")
    print(f"cues shown behind the voice (screen blank while it spoke) >0.25 s: {len(behind)}, "
          f">0.5 s: {sum(1 for d, _ in behind if d > 0.5)}, >1.0 s: {sum(1 for d, _ in behind if d > 1.0)}")
    print("\nworst cues behind the voice (seconds after the voice began):")
    for d, cue in sorted(behind, key=lambda r: -r[0])[:25]:
        print(f"  {mmss(cue['start'])}  {d:4.2f} s  {cue['text'].replace(chr(10), ' / ')}")
    print("\nworst early starts (seconds before speech):")
    for d, cue in sorted(early, key=lambda r: -r[0])[:40]:
        if d > limit:
            print(f"  {mmss(cue['start'])}  {d:4.2f} s  {cue['text'].replace(chr(10), ' / ')}")
    print("\nworst late ends (seconds after the last sound):")
    for d, cue in sorted(late, key=lambda r: -r[0])[:15]:
        print(f"  {mmss(cue['end'])}  {d:4.2f} s  {cue['text'].replace(chr(10), ' / ')}")


if __name__ == "__main__":
    main()
