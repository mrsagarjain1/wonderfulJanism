# -*- coding: utf-8 -*-
"""How big is the break before the word Gyani (written ज्ञानी) in the episode already rendered, compared with
Muniraj saying the name Harry in the same kind of place? Uses build\\analyze_full_words.json (Whisper word times).
Output: build\\gyani_breaks.log (UTF-8)."""
import json
import re
import subprocess

import numpy as np

BASE = r"C:\Users\user\Documents\philosphy\wonderfulJanism"
WORDS = BASE + r"\build\analyze_full_words.json"
AUDIO = BASE + r"\1.mp3"
LOG = BASE + r"\build\gyani_breaks.log"
SR = 16000
out = []


def log(m=""):
    out.append(str(m))


words = json.load(open(WORDS, encoding="utf-8"))["words"]
p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", AUDIO, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
a = np.frombuffer(p.stdout, dtype=np.float32).copy()


def lvl(s, e):
    seg = a[int(s * SR):int(e * SR)]
    return 20 * np.log10(float(np.sqrt(np.mean(seg ** 2))) + 1e-9) if len(seg) > 10 else -99.0


norm = lambda w: re.sub(r"[^a-z']", "", w.lower())
rows = []
for i, (s, e, pr, w) in enumerate(words):
    n = norm(w)
    if re.search(r"(ani|anee|aani)$", n) and len(n) >= 4:
        kind = "GYANI"
    elif n == "harry":
        kind = "Harry"
    else:
        continue
    prev = words[i - 1] if i > 0 else None
    nxt = words[i + 1] if i + 1 < len(words) else None
    gb = s - prev[1] if prev else 9.9
    ga = (nxt[0] - e) if nxt else 9.9
    ctx = [lvl(words[j][0], words[j][1]) for j in range(max(0, i - 4), i) if words[j][1] - words[j][0] > 0.05]
    rel = lvl(s, e) - (float(np.mean(ctx)) if ctx else lvl(s, e))
    before = " ".join(norm(words[j][3]) for j in range(max(0, i - 3), i))
    after = " ".join(norm(words[j][3]) for j in range(i + 1, min(len(words), i + 3)))
    rows.append((kind, s, w.strip(), gb, ga, e - s, rel, before, after))

log("EVERY GYANI AND EVERY 'HARRY' IN THE RENDERED EPISODE (the render has Muniraj saying ज्ञानी 6 times and Harry 5 times)")
log("gap before = silence between the previous word and this one (a normal gap inside a sentence is under 0.10 s)")
log("level = this word's loudness relative to the 4 words before it (positive = pushed louder)")
log("")
for kind in ("GYANI", "Harry"):
    sub = [r for r in rows if r[0] == kind]
    log("%s: %d found" % (kind, len(sub)))
    for (k, s, w, gb, ga, d, rel, bef, aft) in sub:
        log("  %5d:%02d  gap before %4.2f s  gap after %4.2f s  length %4.2f s  level %+5.1f dB  | ...%s [%s] %s" % (
            int(s // 60), int(s % 60), gb, ga, d, rel, bef, w, aft))
    if sub:
        log("  -> median gap before %.2f s | median length %.2f s | median level %+.1f dB" % (
            float(np.median([r[3] for r in sub])), float(np.median([r[5] for r in sub])), float(np.median([r[6] for r in sub]))))
    log("")

gaps = [words[i][0] - words[i - 1][1] for i in range(1, len(words))]
log("ALL WORD-TO-WORD GAPS IN THE EPISODE: median %.2f s | 75th percentile %.2f s | 90th percentile %.2f s" % (
    float(np.median(gaps)), float(np.percentile(gaps, 75)), float(np.percentile(gaps, 90))))
open(LOG, "w", encoding="utf-8").write("\n".join(out) + "\n")
