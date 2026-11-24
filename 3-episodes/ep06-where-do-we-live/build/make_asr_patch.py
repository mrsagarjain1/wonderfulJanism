# -*- coding: utf-8 -*-
"""Build build\\ep06-asr-patch.json: the words Whisper's piece-wise pass left out of ep06.mp3.

Why: faster-whisper decodes a 10 s piece in windows. When the first sentence of a piece is short, the
decoder stops after it and the rest of the piece comes back empty. On the re-rendered ep06.mp3 (875.2 s, host
Harry) the first pass dropped the openings of three quiet Harry lines (23 words in all). probe_gaps_ep06.py
transcribed those stretches again with context and the text is real, clean speech (word probabilities mostly 0.9 to
1.0), so the words are patched in here. No line needed re-rendering. These windows belong to THIS audio: after
another re-render, run audit_ep06.py, probe whatever it flags and rebuild KEEP.

Each KEEP entry takes the probe words that start and end inside a window; REMOVE drops first-pass words.
ep06_align.parse_asr() applies the patch. Run after probe_gaps_ep06.py:
  py -3.12 3-episodes\\ep06-where-do-we-live\\build\\make_asr_patch.py
"""
import json
from pathlib import Path

BUILD = Path(__file__).resolve().parent

# (probe file, probe range start a, keep window lo, hi, what it holds)
KEEP = [
    ("ep06-gap-probe-c.json", 113.0, 112.75, 116.50, "Harry 16 opener: That's the law of conservation, almost word for word"),
    ("ep06-gap-probe.json",   344.8, 345.20, 348.40, "Harry 45: I'd point up and say, the sky. The blue."),
    ("ep06-gap-probe.json",   400.5, 400.80, 401.90, "Harry 51 opener: So it's not up there."),
]
# first-pass words that start inside these windows are dropped
REMOVE = [
]

# (word, start, end, who and why): from the voice map, one character = 20 ms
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
    (BUILD / "ep06-asr-patch.json").write_text(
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
