# -*- coding: utf-8 -*-
"""List every Latin-script word in the spoken text, to spot Hindi words that should be Devanagari.

Usage:  py -3.12 list_words.py <episode>
"""
import re
import sys
from collections import Counter

from common import find_episode, read_script, report, speech_lines, spoken, use_utf8

use_utf8()
ep = find_episode(sys.argv[1] if len(sys.argv) > 1 else None)
txt = "\n".join(spoken(l) for l in speech_lines(read_script(ep)))
w = Counter(x.lower() for x in re.findall(r"[A-Za-z][A-Za-z'-]*", txt))
out = [f"LATIN WORDS ({len(w)} unique):",
       ", ".join(k if v == 1 else f"{k}:{v}" for k, v in sorted(w.items()))]
report("list_words", out, ep)
