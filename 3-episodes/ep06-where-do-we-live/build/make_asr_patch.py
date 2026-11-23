# -*- coding: utf-8 -*-
"""Build build\\ep06-asr-patch.json: the words Whisper's piece-wise pass left out of ep06.mp3.

Why: faster-whisper decodes a 10 s piece in windows. When the first sentence of a piece is short, the
decoder stops after it and the rest of the piece comes back empty. On ep06 the first pass dropped the
openings of five quiet Adam lines and the Hindi sign-off. probe_gaps_ep06.py transcribed those stretches
again with context and the text is real, clean speech (word probabilities mostly 0.9 to 1.0), so the words
are patched in here. No line needed re-rendering.

Each KEEP entry takes the probe words that start and end inside a window; REMOVE drops first-pass words.
ep06_align.parse_asr() applies the patch. Run after probe_gaps_ep06.py:
  py -3.12 3-episodes\\ep06-where-do-we-live\\build\\make_asr_patch.py
"""
import json
from pathlib import Path

BUILD = Path(__file__).resolve().parent

# (probe file, probe range start a, keep window lo, hi, what it holds)
KEEP = [
    ("ep06-gap-probe.json",   192.8, 193.00, 195.90, "Adam 25: So grief is partly a mistake about what was lost."),
    ("ep06-gap-probe-b.json", 506.3, 506.05, 508.05, "Adam 63 opener: That part even physics backs up"),
    ("ep06-gap-probe.json",   718.2, 718.15, 720.10, "Adam 88 opener: Learned from your own experience"),
    ("ep06-gap-probe.json",   783.7, 783.68, 785.45, "Adam 98: That's the one I'd most want answered."),
    ("ep06-gap-probe.json",   838.2, 838.20, 844.90, "Adam 106 opener: Let me say it back ... changes form. The"),
    ("ep06-gap-probe.json",   880.5, 880.95, 883.40, "Muniraj 110: Boliye, Mahavir Bhagwan ki jai."),
]
# first-pass words that start inside these windows are dropped
REMOVE = [
    (458.10, 458.14),      # "Oh," that Whisper put at 458.12 s; the voice says "So" at 457.54-458.14 s
]

# (word, start, end, who and why): from the voice map, one character = 20 ms
MANUAL = [
    ("So", 457.54, 458.14, "Muniraj, 7:37: 'So Akash is a real substance' (Whisper heard 'Oh,' 0.6 s late; the voice is on 457.54-458.14 s)"),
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
