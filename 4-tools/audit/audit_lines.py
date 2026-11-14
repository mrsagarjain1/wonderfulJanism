# -*- coding: utf-8 -*-
"""Audit every line of the rendered episode on its own.
1. Find each cached line-segment inside the stitched episode (exact sample match) and map segments to script lines in order.
2. Transcribe each segment with Whisper and compare with the script text.
3. Flag: unreadable/garbled, runaway length, rushed pace, loud laughs, speaker loudness imbalance.
Output: build\\audit_lines.log and build\\audit_lines.json (UTF-8)."""
import glob
import json
import os
import re
import subprocess
import sys
import sysconfig
import time
import traceback
import difflib
import wave

import numpy as np

BASE = r"C:\Users\user\Documents\philosphy\wonderfulJanism"
SCRIPT = BASE + r"\rahasy-1-podcast-script-20min.txt"
STITCHED = r"C:\Users\user\AppData\Roaming\OmniVoice\outputs\longform_cache\b5ca19d99987555dc1e4.wav"
SEGDIR = r"C:\Users\user\AppData\Roaming\OmniVoice\outputs\longform_cache\segments"
LOG = BASE + r"\build\audit_lines.log"
JOUT = BASE + r"\build\audit_lines.json"
SINCE = time.mktime(time.strptime("2026-11-09 12:00", "%Y-%m-%d %H:%M"))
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

t0 = time.time()
try:
    # ---- script lines
    lab = re.compile(r"^([A-Za-z][\w-]*):\s")
    lines = []
    for raw in open(SCRIPT, encoding="utf-8").read().splitlines():
        m = lab.match(raw)
        if not m:
            continue
        body = raw[m.end():]
        d = re.match(r"^\(([^)]*)\)\s*", body)
        if d:
            body = body[d.end():]
        pause = sum(float(x) for x in re.findall(r"\[pause\s*([0-9.]+)s\]", body))
        body = re.sub(r"\[[^\]]*\]", " ", body).strip()
        lines.append({"label": m.group(1), "text": body, "pause": pause, "dir": d.group(1) if d else ""})
    log("script lines: %d" % len(lines))

    # ---- stitched episode and segments
    with wave.open(STITCHED) as w:
        ssr, nfr = w.getframerate(), w.getnframes()
        stitched = w.readframes(nfr)
    log("stitched episode: %.1f s at %d Hz" % (nfr / ssr, ssr))
    segs = []
    for f in glob.glob(os.path.join(SEGDIR, "*.wav")):
        if os.path.getmtime(f) < SINCE:
            continue
        with wave.open(f) as w:
            if w.getframerate() != ssr or w.getsampwidth() != 2 or w.getnchannels() != 1:
                continue
            raw = w.readframes(w.getnframes())
        arr = np.frombuffer(raw, dtype="<i2")
        if len(arr) < 8000:
            continue
        segs.append((f, raw, arr))
    log("segment files since 12:00: %d" % len(segs))

    placed = []
    unmatched = []
    for f, raw, arr in segs:
        win = 4000
        a = arr.astype(np.float64)
        cs = np.concatenate([[0.0], np.cumsum(a * a)])
        idx = np.arange(0, len(arr) - win, 500)
        en = cs[idx + win] - cs[idx]
        pos = int(idx[int(np.argmax(en))])
        probe = raw[pos * 2:(pos + win) * 2]
        start = 0
        found = 0
        while True:
            p = stitched.find(probe, start)
            if p < 0:
                break
            if p % 2 == 0:
                placed.append((p // 2 - pos, f, len(arr) / ssr))
                found += 1
            start = p + 1
        if not found:
            unmatched.append(os.path.basename(f))
    placed.sort()
    log("segments placed in the episode: %d | segment files not found in it: %d" % (len(placed), len(unmatched)))
    ok_map = len(placed) == len(lines)
    log("mapping by order is %s (%d placed vs %d script lines)" % ("USABLE" if ok_map else "NOT EXACT", len(placed), len(lines)))
    if not ok_map:
        log("placed starts (s): " + ", ".join("%.1f" % (p[0] / ssr) for p in placed[:12]) + " ...")

    # ---- Whisper per segment
    from faster_whisper import WhisperModel
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    tok = lambda s: re.findall(r"[a-z']+", s.lower().replace("\u2019", "'"))
    LAUGH = re.compile(r"^(?:h?e+h+e*h*|h?a+h+a*h*|hee+|hoh+o*|heh+|hehe+|haha+)$")

    def decode(path):
        p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return np.frombuffer(p.stdout, dtype=np.float32).copy()

    results = []
    n = min(len(placed), len(lines))
    for i in range(n):
        start, f, dur = placed[i]
        ln = lines[i]
        a16 = decode(f)
        segs_t, info = model.transcribe(a16, language="en", task="transcribe", beam_size=1, temperature=0.0,
                                        condition_on_previous_text=False, vad_filter=False, word_timestamps=True,
                                        no_speech_threshold=None, log_prob_threshold=None, compression_ratio_threshold=None)
        words = []
        lps = []
        for s in segs_t:
            lps.append(s.avg_logprob)
            for w in (s.words or []):
                words.append((w.start, w.end, w.word.strip(), w.probability))
        st = tok(ln["text"])
        wt = []
        for (_, _, w, _) in words:
            wt += tok(w)
        sm = difflib.SequenceMatcher(None, st, wt, autojunk=False)
        matched = sum(b.size for b in sm.get_matching_blocks())
        cov = matched / len(st) if st else 1.0
        extra = max(0, len(wt) - matched)
        arr = np.frombuffer(open(f, "rb").read()[44:], dtype="<i2").astype(np.float32) / 32768.0
        rms_db = 20 * np.log10(float(np.sqrt(np.mean(arr ** 2))) + 1e-9)
        # voiced rms: frames above -45 dB
        fr = ssr // 20
        frames = [20 * np.log10(float(np.sqrt(np.mean(arr[k * fr:(k + 1) * fr] ** 2))) + 1e-9) for k in range(len(arr) // fr)]
        voiced = [x for x in frames if x > -45]
        vdb = float(np.mean(voiced)) if voiced else -99.0
        span = (words[-1][1] - words[0][0]) if words else 0.0
        wps = (len(wt) / span) if span > 0.5 else 0.0
        expect = len(st) / 2.7 + 0.6
        # laugh words
        laughs = []
        med = float(np.median([20 * np.log10(float(np.sqrt(np.mean(arr[int(a_ * ssr):int(b_ * ssr)] ** 2))) + 1e-9)
                               for (a_, b_, w_, p_) in words if not LAUGH.match(w_.lower().strip(" ,.!?'\"")) and b_ - a_ > 0.05])) if len(words) > 3 else -30.0
        for (a_, b_, w_, p_) in words:
            wl = w_.lower().strip(" ,.!?'\"")
            if LAUGH.match(wl) and wl not in ("he", "ha", "a"):
                seg_ = arr[int(a_ * ssr):int(b_ * ssr)]
                if len(seg_):
                    laughs.append((w_, a_, 20 * np.log10(float(np.sqrt(np.mean(seg_ ** 2))) + 1e-9) - med, 20 * np.log10(float(np.max(np.abs(seg_))) + 1e-9)))
        results.append({"i": i + 1, "label": ln["label"], "dur": dur, "expect": expect, "cov": cov, "extra": extra, "wps": wps,
                        "rms": rms_db, "voiced": vdb, "laughs": laughs, "text": ln["text"], "heard": " ".join(w for (_, _, w, _) in words),
                        "start": start / ssr, "file": os.path.basename(f)})
        if (i + 1) % 25 == 0:
            log("... %d lines done after %.0f s" % (i + 1, time.time() - t0))

    json.dump(results, open(JOUT, "w", encoding="utf-8"), ensure_ascii=False, default=float)

    # ---- report
    log("")
    log("FLAGGED LINES (coverage = share of the line's English words Whisper found in order; extra = words heard that are not in the line)")
    for r in results:
        flags = []
        if r["cov"] < 0.75 and len(tok(r["text"])) >= 3:
            flags.append("GARBLED/UNREADABLE")
        if r["extra"] >= 4:
            flags.append("EXTRA WORDS HEARD (%d)" % r["extra"])
        if r["dur"] > 2.0 * r["expect"] and r["dur"] > 6:
            flags.append("RUNAWAY LENGTH")
        if r["wps"] > 4.0 and len(tok(r["text"])) >= 8:
            flags.append("RUSHED %.1f words/s" % r["wps"])
        for (w_, a_, rel, pk) in r["laughs"]:
            if rel > 3.0:
                flags.append("LOUD LAUGH '%s' +%.0f dB over the speech" % (w_, rel))
        if flags:
            log("line %3d %-8s %5.1f s (expect %4.1f) cov %3.0f%% | %s" % (r["i"], r["label"], r["dur"], r["expect"], r["cov"] * 100, "; ".join(flags)))
            log("         script: %s" % r["text"][:110])
            log("         heard : %s" % r["heard"][:110])
    log("")
    log("ALL LAUGHS Whisper could hear (level relative to the same clip's speech; above +3 dB sounds loud)")
    for r in results:
        for (w_, a_, rel, pk) in r["laughs"]:
            log("  line %3d %-8s '%s' at %.1f s: %+.1f dB vs speech, peak %.1f dBFS" % (r["i"], r["label"], w_, a_, rel, pk))
    log("")
    log("LINES THAT SHOULD CONTAIN A LAUGH BUT WHISPER HEARD NONE (script has 'Heh')")
    for r in results:
        if re.search(r"\bHeh", r["text"]) and not r["laughs"]:
            log("  line %3d %-8s %s" % (r["i"], r["label"], r["text"][:90]))
    log("")
    for lab_ in ("Harry", "Muniraj"):
        v = [r["voiced"] for r in results if r["label"] == lab_]
        if v:
            log("speaker loudness: %-8s median voiced level %.1f dBFS over %d lines (min %.1f, max %.1f)" % (lab_, float(np.median(v)), len(v), min(v), max(v)))
    log("")
    log("pace: median words/s Harry %.2f | Muniraj %.2f" % (
        float(np.median([r["wps"] for r in results if r["label"] == "Harry" and r["wps"] > 0])),
        float(np.median([r["wps"] for r in results if r["label"] == "Muniraj" and r["wps"] > 0]))))
except Exception:
    log("FAILED")
    log(traceback.format_exc())
log("[EXIT after %.0f s]" % (time.time() - t0))
