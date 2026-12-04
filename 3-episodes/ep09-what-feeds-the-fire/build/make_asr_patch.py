# -*- coding: utf-8 -*-
"""Build build\\ep09-asr-patch.json: the words Whisper's piece-wise pass left out of ep09.mp3.

Why: faster-whisper decodes a 10 s piece in windows. When the first sentence of a piece is short, the
decoder stops after it and the rest of the piece comes back empty. On ep09.mp3 (934.3 s, host Harry) the first pass
dropped three quiet Harry lines (about 20 words): "So the real trouble isn't up there at all." (line 11),
"And the other way round." (the start of line 71) and "A lot of us wonder, though." (the start of line 74).
probe_gaps_ep09.py transcribed those stretches again with 1.5 s of context and the text is real, clean speech
(word probabilities mostly 0.9 to 1.0; the voice map of the same stretches shows the voice on where the probe puts the
words), so the words are patched in here. Unlike ep07 and ep08, the first pass DID hear the Hindi sign-off ("Boliye.
Mahavir Bhagwan Ki Jai. Achari Shri Vishuddha Sagar Ji. Maharaj Ki Jai.", 928.02-934.08 s, voice on 928.22-928.82 and
930.00-934.20), so nothing is timed by hand (MANUAL stays empty). No line needed re-rendering. These windows belong to
THIS audio: after another re-render, run audit_ep09.py, probe whatever it flags and rebuild KEEP.

Each KEEP entry takes the probe words that start and end inside a window; REMOVE drops first-pass words.
ep09_align.parse_asr() applies the patch. Run after probe_gaps_ep09.py:
  py -3.12 3-episodes\\ep09-what-feeds-the-fire\\build\\make_asr_patch.py
"""
import json
from pathlib import Path

BUILD = Path(__file__).resolve().parent

# (probe file, probe range start a, keep window lo, hi, what it holds)
# Script line numbers are the 1-based ones of ep09-audit.txt. Every window was read against the probe text first.
KEEP = [
    ("ep09-gap-probe.json",   72.9,  72.95,  75.52, "Harry 11: So the real trouble isn't up there at all."),
    ("ep09-gap-probe.json",   543.3, 543.20, 544.60, "Harry 71 opener: And the other way round."),
    ("ep09-gap-probe.json",   563.7, 563.60, 565.08, "Harry 74 opener: A lot of us wonder, though."),
]
# first-pass words that start inside these windows are dropped
REMOVE = [
]

# (word, start, end, who and why): words timed by hand for what Whisper cannot hear. None in ep09.
MANUAL = [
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
    (BUILD / "ep09-asr-patch.json").write_text(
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
