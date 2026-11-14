# -*- coding: utf-8 -*-
"""How are lines joined in the stitched episode, which script lines changed after the render, and what exactly is wrong
in line 10 (babble tail) and line 137 (long laugh)? Output: build\\gap_analysis.log (UTF-8)."""
import difflib
import json
import os
import re
import subprocess
import sys
import sysconfig
import traceback
import wave

import numpy as np

BASE = r"C:\Users\user\Documents\philosphy\wonderfulJanism"
JIN = BASE + r"\build\audit_lines.json"
SEGDIR = r"C:\Users\user\AppData\Roaming\OmniVoice\outputs\longform_cache\segments"
LOG = BASE + r"\build\gap_analysis.log"
SR = 16000
open(LOG, "w", encoding="utf-8").close()


def log(m=""):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(str(m) + "\n")


site = sysconfig.get_paths().get("purelib", "")
for sub in ("cublas", "cudnn"):
    b = os.path.join(site, "nvidia", sub, "bin")
    if os.path.isdir(b):
        os.add_dll_directory(b)
        os.environ["PATH"] = b + os.pathsep + os.environ.get("PATH", "")

try:
    res = json.load(open(JIN, encoding="utf-8"))
    # pause tags per line from the script
    lab = re.compile(r"^([A-Za-z][\w-]*):\s")
    pauses = []
    for raw in open(BASE + r"\rahasy-1-podcast-script-20min.txt", encoding="utf-8").read().splitlines():
        if lab.match(raw):
            pauses.append(sum(float(x) for x in re.findall(r"\[pause\s*([0-9.]+)s\]", raw)))

    def read(path):
        with wave.open(path) as w:
            sr = w.getframerate()
            a = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        return a, sr

    def edge_silence(a, sr):
        fr = sr // 100
        n = len(a) // fr
        db = np.array([20 * np.log10(float(np.sqrt(np.mean(a[k * fr:(k + 1) * fr] ** 2))) + 1e-9) for k in range(n)])
        loud = np.where(db > -50)[0]
        if not len(loud):
            return len(a) / sr, 0.0
        return loud[0] * 0.01, (n - 1 - loud[-1]) * 0.01

    lead, trail = [], []
    for r in res:
        a, sr = read(os.path.join(SEGDIR, r["file"]))
        l, t = edge_silence(a, sr)
        lead.append(l)
        trail.append(t)
    gaps = [res[i + 1]["start"] - (res[i]["start"] + res[i]["dur"]) for i in range(len(res) - 1)]
    log("HOW LINES ARE JOINED (seconds)")
    log("silence at the start of a segment: median %.2f, range %.2f-%.2f" % (np.median(lead), min(lead), max(lead)))
    log("silence at the end of a segment  : median %.2f, range %.2f-%.2f" % (np.median(trail), min(trail), max(trail)))
    log("gap inserted between segments    : median %.3f, range %.3f-%.3f" % (np.median(gaps), min(gaps), max(gaps)))
    wp = [trail[i] for i in range(len(res)) if pauses[i] > 0]
    wo = [trail[i] for i in range(len(res)) if pauses[i] == 0]
    log("trailing silence, lines WITH a [pause] tag (%d): median %.2f | lines without (%d): median %.2f" % (len(wp), np.median(wp), len(wo), np.median(wo)))
    for i in (0, 1, 2):
        log("  line %d %-8s start %.2f dur %.2f lead %.2f trail %.2f pause tag %.1f gap-after %.3f" % (
            i + 1, res[i]["label"], res[i]["start"], res[i]["dur"], lead[i], trail[i], pauses[i], gaps[i]))

    # lines that changed after the render
    log("")
    log("SCRIPT LINES THAT DIFFER FROM WHAT WAS RENDERED (the script was saved again at 12:58, after the 12:45 render)")
    GY = re.compile(r"\b(gyani|gyaani|jnani|gnani|jyani|gyanee|gyan)\b", re.I)
    tok = lambda s: re.findall(r"[a-z']+", s.lower().replace("\u2019", "'"))
    changed = []
    for r in res:
        st, ht = tok(r["text"]), tok(r["heard"])
        sm = difflib.SequenceMatcher(None, st, ht, autojunk=False)
        dele, ins = [], []
        for op, a0, a1, b0, b1 in sm.get_opcodes():
            if op in ("delete", "replace"):
                dele += st[a0:a1]
            if op in ("insert", "replace"):
                ins += ht[b0:b1]
        gy_h = len(GY.findall(r["heard"]))
        gy_s = r["text"].count("\u091c\u094d\u091e\u093e\u0928\u0940")
        harry_h = len(re.findall(r"\bharry\b", r["heard"], re.I))
        harry_s = len(re.findall(r"\bHarry\b", r["text"]))
        note = []
        if gy_h != gy_s:
            note.append("Gyani heard %d, in script now %d" % (gy_h, gy_s))
        if harry_h != harry_s and r["label"] == "Muniraj":
            note.append("Harry heard %d, in script now %d" % (harry_h, harry_s))
        if note:
            changed.append(r["i"])
            log("  line %3d %-8s %s | script now: %s" % (r["i"], r["label"], "; ".join(note), r["text"][:90]))
    log("lines changed in a way I can detect: %s" % changed)

    # exact word times for line 10 and 137
    from faster_whisper import WhisperModel
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")

    def decode(path):
        p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return np.frombuffer(p.stdout, dtype=np.float32).copy()

    for num in (10, 137, 2):
        r = res[num - 1]
        a = decode(os.path.join(SEGDIR, r["file"]))
        segs, info = model.transcribe(a, language="en", task="transcribe", beam_size=5, temperature=0.0,
                                      condition_on_previous_text=False, vad_filter=False, word_timestamps=True,
                                      no_speech_threshold=None, log_prob_threshold=None, compression_ratio_threshold=None)
        words = [(w.start, w.end, w.word.strip()) for s in segs for w in (s.words or [])]
        log("")
        log("LINE %d (%s, %.2f s, episode time %d:%02d) word times inside the clip:" % (num, r["label"], r["dur"], int(r["start"] // 60), int(r["start"] % 60)))
        if num == 2:
            log("  (first 6 and last 3 of %d words)" % len(words))
            show = words[:6] + words[-3:]
        else:
            show = words
        for (s, e, w) in show:
            seg = a[int(s * SR):int(e * SR)]
            lv = 20 * np.log10(float(np.sqrt(np.mean(seg ** 2))) + 1e-9) if len(seg) else -99
            log("  %5.2f-%5.2f  %6.1f dB  %s" % (s, e, lv, w))
        sp = [20 * np.log10(float(np.sqrt(np.mean(a[int(s * SR):int(e * SR)] ** 2))) + 1e-9) for (s, e, w) in words[:-3] if e - s > 0.05]
        if num != 2 and sp:
            log("  median level of the speech words: %.1f dB" % float(np.median(sp)))
except Exception:
    log("FAILED")
    log(traceback.format_exc())
log("[EXIT]")
