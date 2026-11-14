# -*- coding: utf-8 -*-
"""Scan the whole rendered episode for stretches that are loud but that Whisper cannot read (gibberish),
and for segments Whisper is unsure about. Output: build\\analyze_full.log (UTF-8), build\\analyze_full_words.json."""
import json
import os
import subprocess
import sys
import sysconfig
import time
import traceback

import numpy as np

AUDIO = r"C:\Users\user\Documents\philosphy\wonderfulJanism\1.mp3"
LOG = r"C:\Users\user\Documents\philosphy\wonderfulJanism\build\analyze_full.log"
WORDS = r"C:\Users\user\Documents\philosphy\wonderfulJanism\build\analyze_full_words.json"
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
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", AUDIO, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    a = np.frombuffer(p.stdout, dtype=np.float32).copy()
    dur = len(a) / SR
    log("decoded %.1f s" % dur)

    from faster_whisper import WhisperModel
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    log("model ready after %.0f s" % (time.time() - t0))
    segs, info = model.transcribe(a, language="en", task="transcribe", beam_size=1, temperature=0.0,
                                  condition_on_previous_text=False, vad_filter=False, word_timestamps=True)
    words, seglist = [], []
    for s in segs:
        seglist.append((s.start, s.end, s.avg_logprob, s.no_speech_prob, s.text.strip()))
        for w in (s.words or []):
            words.append((w.start, w.end, w.probability, w.word))
    log("transcribed in %.0f s total | %d segments, %d words" % (time.time() - t0, len(seglist), len(words)))
    json.dump({"words": words, "segments": seglist}, open(WORDS, "w", encoding="utf-8"), ensure_ascii=False)

    # energy per 0.25 s
    hop = SR // 4
    n = len(a) // hop
    db = np.array([20 * np.log10(float(np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2))) + 1e-9) for i in range(n)])

    # gaps between recognised words
    log("")
    log("UNREADABLE STRETCHES: a gap of 2.5 s or more between recognised words, with the mean loudness inside the gap")
    log("(normal pauses between lines are under 1 s; a loud gap means audio that is not speech Whisper can read)")
    prev_end = 0.0
    prev_word = "(start)"
    flagged = []
    for (s, e, pr, w) in words + [(dur, dur, 1.0, "(end)")]:
        gap = s - prev_end
        if gap >= 2.5:
            i0, i1 = int(prev_end * 4), int(s * 4)
            seg = db[i0:i1]
            loud = float(np.mean(seg > -40)) if len(seg) else 0.0
            flagged.append((prev_end, s, gap, float(np.mean(seg)) if len(seg) else -99, loud, prev_word, w))
        prev_end, prev_word = e, w
    for (g0, g1, gap, mdb, loud, pw, nw) in flagged:
        kind = "LOUD/UNREADABLE" if loud > 0.5 else ("quiet" if loud < 0.15 else "mixed")
        log("  %7.1f-%7.1f s  gap %5.1f s  mean %6.1f dB  %3.0f%% of frames loud  %-15s after '%s' before '%s'" % (
            g0, g1, gap, mdb, loud * 100, kind, pw.strip(), nw.strip()))
    log("total loud/unreadable seconds: %.1f" % sum(g[2] for g in flagged if g[4] > 0.5))

    # shaky segments
    log("")
    log("SEGMENTS WHISPER IS UNSURE ABOUT (avg_logprob below -0.7 or no_speech above 0.8)")
    for (s, e, lp, ns, tx) in seglist:
        if lp < -0.7 or ns > 0.8:
            log("  %7.1f-%7.1f  logprob %5.2f  nospeech %.2f | %s" % (s, e, lp, ns, tx[:110]))

    # words with very low confidence
    low = [(s, pr, w) for (s, e, pr, w) in words if pr < 0.25 and len(w.strip()) > 2]
    log("")
    log("WORDS RECOGNISED WITH CONFIDENCE UNDER 0.25 (%d)" % len(low))
    for (s, pr, w) in low[:40]:
        log("  %7.1f s  p=%.2f  %s" % (s, pr, w.strip()))
except Exception:
    log("FAILED")
    log(traceback.format_exc())
log("[EXIT after %.0f s]" % (time.time() - t0))
