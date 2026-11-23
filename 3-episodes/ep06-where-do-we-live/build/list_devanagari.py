# -*- coding: utf-8 -*-
"""List every Devanagari word in script.txt with its count and whether ep06_align.TERMS covers it.

Writes build\\ep06-devanagari.txt. Run from the workspace root.
"""
import re
from collections import Counter
from pathlib import Path

from ep06_align import BUILD, SCRIPT_PATH, TERMS

text = SCRIPT_PATH.read_text(encoding="utf-8")
words = Counter(re.findall(r"[\u0900-\u097F]+", text))
known = {dev for dev, _r, _p in TERMS}
covered_words = set()
for dev in known:
    covered_words.update(re.findall(r"[\u0900-\u097F]+", dev))
lines = [f"{len(words)} unique Devanagari words"]
for word, n in sorted(words.items(), key=lambda kv: -kv[1]):
    lines.append(f"{n:3d}  {word}  {'ok' if word in covered_words else 'NOT IN TERMS'}")
(BUILD / "ep06-devanagari.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(lines[0])
