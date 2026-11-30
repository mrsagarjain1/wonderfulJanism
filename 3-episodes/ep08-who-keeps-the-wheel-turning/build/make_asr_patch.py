# -*- coding: utf-8 -*-
"""Build build\\ep08-asr-patch.json: the words Whisper's piece-wise pass left out of ep08.mp3.

Why: faster-whisper decodes a 10 s piece in windows. When the first sentence of a piece is short, the
decoder stops after it and the rest of the piece comes back empty. On ep08.mp3 (669.4 s, host Harry) the first pass
dropped or cut short nine quiet lines (Harry's seven and the start of Muniraj's line 4, about 80 words), and it cannot
hear the Hindi sign-off at all. probe_gaps_ep08.py transcribed those stretches again with context (and again with a
clip that starts in the silence before the line, where the first probe cut a line short) and the text is real, clean
speech (word probabilities mostly 0.9 to 1.0), so the words are patched in here. The 13 sign-off words are hand-timed
(MANUAL). No line needed re-rendering. These windows belong to THIS audio: after another re-render, run audit_ep08.py,
probe whatever it flags and rebuild KEEP.

Each KEEP entry takes the probe words that start and end inside a window; REMOVE drops first-pass words.
ep08_align.parse_asr() applies the patch. Run after probe_gaps_ep08.py:
  py -3.12 3-episodes\\ep08-who-keeps-the-wheel-turning\\build\\make_asr_patch.py
"""
import json
from pathlib import Path

BUILD = Path(__file__).resolve().parent

# (probe file, probe range start a, keep window lo, hi, what it holds)
# Script line numbers are the 1-based ones of ep08-audit.txt. Every window was read against the probe text first.
KEEP = [
    ("ep08-gap-probe.json",   21.2,  21.30, 26.95, "Muniraj 4 opener: Yes Harry. And look how far we've walked already, you know. We started with one question."),
    ("ep08-gap-probe.json",   83.2,  83.40, 87.25, "Harry 11: And that secret's what we're after. Who's the maker of the thing inside."),
    ("ep08-gap-probe.json",   105.0, 105.10, 106.95, "Harry 14 opener: That phrase is in our physics too."),
    ("ep08-gap-probe.json",   133.8, 133.95, 135.65, "Harry 18: And the ones who didn't come."),
    ("ep08-gap-probe.json",   161.5, 161.50, 163.97, "Harry 23 opener: That's what people visit an astrologer for."),
    ("ep08-gap-probe.json",   206.5, 206.55, 209.12, "Harry 29: So I'm shopping for my life, really. Every day."),
    ("ep08-gap-probe.json",   231.8, 231.90, 234.30, "Harry 33 opener: So the hard days aren't dropped on me."),
    ("ep08-gap-probe.json",   496.0, 496.20, 497.70, "Harry 67 opener: So most of those lives,"),
    ("ep08-gap-probe-c.json", 644.96, 644.90, 647.00, "Harry 86 opener: Let me hold the heart of it before we close."),
]
# first-pass words that start inside these windows are dropped
REMOVE = [
]

# (word, start, end, who and why). The Hindi sign-off (line 88) is out of reach of English Whisper's word choice, so its 13
# words are timed by hand from the voice map (4-tools\_logs\ep08_voice_map.py: voice on 664.28-664.72, 665.18-666.48 and
# 667.08-669.34) and the forced-English probe, whose word boundaries fit the voice once its pauses are taken out
# (it stretched "Mahavir" and "Acharya" back over the silence before them). "Boliye," is the 0.44 s of voice before the
# first jaikara. The word text is the script's own romanised token, so the alignment matches it exactly.
MANUAL = [
    ("Boliye,",  664.28, 664.72, "Muniraj 88: voice onset to the pause before the first jaikara"),
    ("Mahavir",  665.18, 665.56, "first jaikara starts with the voice"),
    ("Bhagwan",  665.56, 665.96, ""),
    ("ki",       665.96, 666.12, ""),
    ("jai!",     666.12, 666.48, "first jaikara ends with the voice"),
    ("Acharya",  667.08, 667.42, "second jaikara starts with the voice"),
    ("Shri",     667.42, 667.62, ""),
    ("Vishuddh", 667.62, 667.94, ""),
    ("Sagar",    667.94, 668.20, ""),
    ("Ji",       668.20, 668.40, ""),
    ("Maharaj",  668.40, 668.84, ""),
    ("ki",       668.84, 668.98, ""),
    ("jai!",     668.98, 669.34, "the last sound of the episode"),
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
    (BUILD / "ep08-asr-patch.json").write_text(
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
