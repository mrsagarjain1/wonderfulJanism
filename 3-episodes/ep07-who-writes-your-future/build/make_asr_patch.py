# -*- coding: utf-8 -*-
"""Build build\\ep07-asr-patch.json: the words Whisper's piece-wise pass left out of ep07.mp3.

Why: faster-whisper decodes a 10 s piece in windows. When the first sentence of a piece is short, the
decoder stops after it and the rest of the piece comes back empty. On ep07.mp3 (883.5 s, host Harry) the first pass
dropped or cut short seven quiet Harry lines (about 75 words), and it cannot hear the Hindi sign-off at all.
probe_gaps_ep07.py transcribed those stretches again with context (and again with none where the first probe cut a line
short) and the text is real, clean speech (word probabilities mostly 0.9 to 1.0), so the words are patched in here. The
13 sign-off words are hand-timed (MANUAL). No line needed re-rendering. These windows belong to THIS audio: after
another re-render, run audit_ep07.py, probe whatever it flags and rebuild KEEP.

Each KEEP entry takes the probe words that start and end inside a window; REMOVE drops first-pass words.
ep07_align.parse_asr() applies the patch. Run after probe_gaps_ep07.py:
  py -3.12 3-episodes\\ep07-who-writes-your-future\\build\\make_asr_patch.py
"""
import json
from pathlib import Path

BUILD = Path(__file__).resolve().parent

# (probe file, probe range start a, keep window lo, hi, what it holds)
# Script line numbers are the 1-based ones of ep07-audit.txt. Every window was read against the probe text first.
KEEP = [
    ("ep07-gap-probe-b.json", 59.4,  59.35, 63.72, "Harry 8: Knows everything, can do anything, and cares. That's"),
    ("ep07-gap-probe.json",   415.9, 416.00, 420.60, "Harry 58: So pleasing him can't quietly upgrade my fate, not without making him dishonest."),
    ("ep07-gap-probe.json",   495.8, 495.90, 498.60, "Muniraj 66 end 'Heh.' (heard as 'hai.') + Harry 67: That's a stark way to put it."),
    ("ep07-gap-probe.json",   611.4, 611.50, 613.10, "Harry 83 opener: So the idea that he moves us"),
    ("ep07-gap-probe.json",   690.5, 690.50, 696.20, "Harry 92: So the remedy isn't pleasing someone up there. It's working on what's already in my hands."),
    ("ep07-gap-probe.json",   849.5, 849.60, 852.97, "Harry 111 opener: Let me hold on to the heart of it before we close. My"),
    ("ep07-gap-probe-b.json", 868.4, 868.30, 871.80, "Harry 113 opener: Let's continue the conversation in Episode 8 of Inner Science."),
]
# first-pass words that start inside these windows are dropped
REMOVE = [
]

# (word, start, end, who and why). The Hindi sign-off (line 116) is out of reach of English Whisper, so its 13 words are timed
# from a Hindi pass (4-tools\_logs\ep07_signoff_hi.txt) and from the voice map (voice on 878.28-880.36 and 880.80-883.42).
# "Boliye," is not heard by Whisper at all: it is the 0.50 s of voice before Mahavir (878.78 s). The word text is the
# script's own romanised token, so the alignment matches it exactly.
MANUAL = [
    ("Boliye,",  878.28, 878.78, "Muniraj 116: voice onset to Mahavir"),
    ("Mahavir",  878.78, 879.40, ""),
    ("Bhagwan",  879.40, 879.76, ""),
    ("ki",       879.76, 879.96, ""),
    ("jai!",     879.96, 880.36, "first jaikara ends with the voice"),
    ("Acharya",  880.80, 881.12, "second jaikara starts with the voice"),
    ("Shri",     881.12, 881.38, ""),
    ("Vishuddh", 881.38, 881.82, ""),
    ("Sagar",    881.82, 882.22, ""),
    ("Ji",       882.22, 882.34, ""),
    ("Maharaj",  882.34, 882.86, ""),
    ("ki",       882.86, 883.04, ""),
    ("jai!",     883.04, 883.42, "the last sound of the episode"),
]


def main():
    add, notes = [], []
    cache = {}
    for name, a, lo, hi, what in KEEP:
        if name not in cache:
            cache[name] = json.loads((BUILD / name).read_text(encoding="utf-8"))
        block = next(b for b in cache[name] if abs(b["a"] - a) < 0.01)
        got = []
        for seg in block["segments"]:
            for w in seg["words"]:
                if w["start"] >= lo and w["end"] <= hi:
                    got.append({"start": w["start"], "end": w["end"], "word": w["word"]})
        add.extend(got)
        notes.append(f"{lo:8.2f}-{hi:8.2f}  {len(got):2d} words  {' '.join(g['word'] for g in got)}   [{what}]")
    for word, start, end, what in MANUAL:
        add.append({"start": start, "end": end, "word": word})
        if what:
            notes.append(f"{start:8.2f}-{end:8.2f}  manual: {what}")
    add.sort(key=lambda w: w["start"])
    (BUILD / "ep07-asr-patch.json").write_text(
        json.dumps({"remove": REMOVE, "add": add}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(notes))
    print(f"patch: {len(add)} words added, {len(REMOVE)} removal window(s)")


if __name__ == "__main__":
    try:
        import sys
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
