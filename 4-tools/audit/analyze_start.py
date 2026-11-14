# -*- coding: utf-8 -*-
"""Look at the beginning of the rendered episode: loudness envelope plus a word-level transcript.
Writes everything to build\\analyze_start.log (UTF-8)."""
import os
import subprocess
import sys
import sysconfig
import traceback

import numpy as np

AUDIO = r"C:\Users\user\Documents\philosphy\wonderfulJanism\1.mp3"
LOG = r"C:\Users\user\Documents\philosphy\wonderfulJanism\build\analyze_start.log"
SECONDS = 150
SR = 16000
open(LOG, "w", encoding="utf-8").close()


def log(m=""):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(str(m) + "\n")
    print(m, flush=True)


site = sysconfig.get_paths().get("purelib", "")
for sub in ("cublas", "cudnn"):
    b = os.path.join(site, "nvidia", sub, "bin")
    if os.path.isdir(b):
        os.add_dll_directory(b)
        os.environ["PATH"] = b + os.pathsep + os.environ.get("PATH", "")

cmd = ["ffmpeg", "-nostdin", "-v", "error", "-t", str(SECONDS), "-i", AUDIO, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
if p.returncode != 0:
    log("ffmpeg failed: " + p.stderr.decode("utf-8", "ignore")[-400:])
    sys.exit(1)
a = np.frombuffer(p.stdout, dtype=np.float32).copy()
log("decoded %.1f s of %s" % (len(a) / SR, AUDIO))

# loudness envelope, 0.1 s frames, first 14 s
log("")
log("LOUDNESS (dBFS per 0.1 s frame, ten per row; -90 = digital silence, about -45 = faint noise, above -30 = speech)")
frame = SR // 10
db = []
for i in range(0, 14 * 10):
    seg = a[i * frame:(i + 1) * frame]
    rms = float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0
    db.append(20 * np.log10(rms + 1e-9))
for s in range(14):
    log("t=%4.1f-%4.1fs: " % (s, s + 0.9) + " ".join("%4d" % round(v) for v in db[s * 10:(s + 1) * 10]))
first_loud = next((i / 10 for i, v in enumerate(db) if v > -40), None)
first_any = next((i / 10 for i, v in enumerate(db) if v > -60), None)
log("first frame above -60 dB: %s s | first frame above -40 dB: %s s" % (first_any, first_loud))

# transcript
try:
    from faster_whisper import WhisperModel
    try:
        model = WhisperModel("large-v3", device="cuda", compute_type="float16")
        log("model: large-v3 on cuda float16")
    except Exception:
        log("cuda failed, using cpu int8: " + traceback.format_exc()[-300:])
        model = WhisperModel("large-v3", device="cpu", compute_type="int8")
    try:
        lang = model.detect_language(a[:10 * SR])
        top = sorted(lang[2], key=lambda x: -x[1])[:4]
        log("language guess for the first 10 s: " + ", ".join("%s %.2f" % (k, v) for k, v in top))
    except Exception as e:
        log("language detection skipped: %r" % (e,))
    segs, info = model.transcribe(
        a, language="en", task="transcribe", beam_size=5, temperature=0.0,
        condition_on_previous_text=False, vad_filter=False, word_timestamps=True)
    log("")
    log("SEGMENTS (avg_logprob below -1.0 or compression above 2.4 means the text is shaky)")
    words_out = []
    for i, s in enumerate(segs, 1):
        log("[%2d] %6.2f-%6.2f  logprob %5.2f  nospeech %.2f  compr %.2f | %s" % (
            i, s.start, s.end, s.avg_logprob, s.no_speech_prob, s.compression_ratio, s.text.strip()))
        for w in (s.words or []):
            if w.start < 25:
                words_out.append("%6.2f-%6.2f p=%.2f %s" % (w.start, w.end, w.probability, w.word))
    log("")
    log("WORDS IN THE FIRST 25 s (p = Whisper's confidence in the word)")
    for w in words_out:
        log(w)
except Exception:
    log("TRANSCRIPTION FAILED")
    log(traceback.format_exc())
log("[EXIT]")
