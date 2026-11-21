# -*- coding: utf-8 -*-
"""Build build\\ep05-asr-patch.json: the words Whisper's piece-wise pass left out of ep05.mp3.

Why: faster-whisper decodes a 10 s piece in windows. When the first sentence of a piece is short, the
decoder stops after it and the rest of the piece comes back empty (the first pass and the second pass with
every threshold off gave the same 22,423 characters). Seven quiet sentences were lost this way, six of them
Harry's. probe_gaps_ep05.py transcribed those stretches again with a second of context on each side and
the text is real, clean speech (word probabilities 0.8 to 1.0), so the words are patched in here.

Each KEEP entry takes the probe words that start and end inside a window; REMOVE drops first-pass words.
MANUAL words are short lines Whisper never heard or set in the wrong place (a quiet one-line reply, a filler "um"); their
times are read off the voice map of ep05.mp3 (build\\speech_map.py), where one character is 20 ms.
ep05_align.parse_asr() applies the patch. Run after probe_gaps_ep05.py:
  py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\make_asr_patch.py
"""
import json
from pathlib import Path

BUILD = Path(__file__).resolve().parent

# (probe file, probe range start a, keep window lo, hi, what it holds)
KEEP = [
    ("ep05-gap-probe.json", 495.5, 495.70, 498.75, "Harry: Independent, yet bound by what it has done itself."),
    ("ep05-gap-probe.json", 668.3, 668.35, 669.80, "Harry: If not the Lord,"),
    ("ep05-gap-probe.json", 753.4, 753.60, 756.35, "Muniraj: That's the principle opening the mystery of this world."),
    ("ep05-gap-probe-c3.json", 764.85, 764.95, 767.00, "Harry: Is that what the scriptures actually say,"),
    ("ep05-gap-probe.json", 884.2, 884.00, 886.80, "Harry: How could directing the world make God suffer?"),
    ("ep05-gap-probe.json", 1248.1, 1248.40, 1253.20, "Harry: Human, animal, heavenly, or hellish. + Muniraj: The four gati."),
    ("ep05-gap-probe.json", 1486.3, 1486.70, 1493.95, "Harry: If no one sends us into the four gati, what is the unseen process ..."),
    ("ep05-gap-probe.json", 1486.3, 1494.00, 1494.50, "Lina: And (the first word of the last line, which the first pass stretched back to the piece start)"),
]
# first-pass words that start inside these windows are dropped
REMOVE = [
    (1493.40, 1493.60),
    (846.80, 846.90),      # "See," that Whisper put at 846.84 s; the voice says "See?" at 846.02 s
    (896.30, 896.34),      # "Then" stretched over Harry's reply; Muniraj says it at 897.24 s
    (897.15, 897.21),      # "look", re-timed together with "Then"
]

# (word, start, end, who and why): from the voice map, one character = 20 ms
MANUAL = [
    ("The", 612.84, 613.04, "Harry, 10:12: 'The person did.' (Whisper heard nothing; the voice is on 612.84-613.68 s)"),
    ("person", 613.04, 613.36, ""),
    ("did.", 613.36, 613.68, ""),
    ("But,", 391.08, 391.34, "Muniraj, 6:31: 'But, um,' comes after 1.3 s of silence (Whisper had it right after 'thought.')"),
    ("um,", 391.94, 392.30, ""),
    ("Hmm.", 845.24, 845.68, "Muniraj, 14:05: 'Hmm. See?' (Whisper put 'See' at 846.84 s, the voice says it at 846.02 s)"),
    ("See,", 846.02, 846.44, ""),
    ("Of", 896.48, 896.60, "Harry, 14:56: 'Of course.' (voice on 896.48-897.14 s; Whisper heard none of it)"),
    ("course.", 896.62, 897.14, ""),
    ("Then", 897.24, 897.44, "Muniraj, 14:57: 'Then look at all the fighting' starts at 897.24 s, after Harry's reply"),
    ("look", 897.44, 897.62, ""),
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
    (BUILD / "ep05-asr-patch.json").write_text(
        json.dumps({"remove": REMOVE, "add": add}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(notes))
    print(f"patch: {len(add)} words added, {len(REMOVE)} removal window(s)")


if __name__ == "__main__":
    main()
