# -*- coding: utf-8 -*-
"""Take apart the unreadable stretch near the start (about 6-34 s) of the rendered episode, and look at
the longest line-segments VoiceStudio wrote today. Output: build\\analyze_gap.log (UTF-8)."""
import glob
import os
import subprocess
import sys
import sysconfig
import time
import traceback
import wave

import numpy as np

AUDIO = r"C:\Users\user\Documents\philosphy\wonderfulJanism\1.mp3"
SEGDIR = r"C:\Users\user\AppData\Roaming\OmniVoice\outputs\longform_cache\segments"
LOG = r"C:\Users\user\Documents\philosphy\wonderfulJanism\build\analyze_gap.log"
SR = 16000
T0, T1 = 5.5, 36.0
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


def decode(path, start=0.0, dur=None):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-ss", str(start)]
    if dur:
        cmd += ["-t", str(dur)]
    cmd += ["-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode("utf-8", "ignore")[-300:])
    return np.frombuffer(p.stdout, dtype=np.float32).copy()


try:
    a = decode(AUDIO, T0, T1 - T0)
    log("analysing %.1f-%.1f s of the episode" % (T0, T1))

    # signal character per 0.5 s window
    log("")
    log("SIGNAL (per 0.5 s): dBFS, zero-crossings per second, spectral centroid Hz, spectral flatness (0 = tonal/voiced, 1 = noise)")
    win = SR // 2
    for i in range(0, len(a) - win + 1, win):
        s = a[i:i + win]
        rms = float(np.sqrt(np.mean(s ** 2)))
        db = 20 * np.log10(rms + 1e-9)
        zc = float(np.mean(np.abs(np.diff(np.sign(s))) > 0)) * SR
        spec = np.abs(np.fft.rfft(s * np.hanning(len(s)))) + 1e-9
        freqs = np.fft.rfftfreq(len(s), 1 / SR)
        cen = float(np.sum(freqs * spec) / np.sum(spec))
        flat = float(np.exp(np.mean(np.log(spec))) / np.mean(spec))
        log("%5.1fs  %6.1f dB  zc %5.0f  centroid %5.0f  flat %.3f" % (T0 + i / SR, db, zc, cen, flat))

    from faster_whisper import WhisperModel
    try:
        model = WhisperModel("large-v3", device="cuda", compute_type="float16")
        log("")
        log("model: large-v3 on cuda float16")
    except Exception:
        model = WhisperModel("large-v3", device="cpu", compute_type="int8")
        log("model: large-v3 on cpu int8")

    for lang in ("hi", "en", None):
        log("")
        log("TRANSCRIPT of the stretch, language=%s, no-speech and low-confidence skipping switched off" % (lang,))
        segs, info = model.transcribe(
            a, language=lang, task="transcribe", beam_size=5, temperature=0.0,
            condition_on_previous_text=False, vad_filter=False, word_timestamps=True,
            no_speech_threshold=None, log_prob_threshold=None, compression_ratio_threshold=None)
        log("detected language: %s %.2f" % (info.language, info.language_probability))
        for s in segs:
            log("  %6.2f-%6.2f  logprob %5.2f  nospeech %.2f | %s" % (T0 + s.start, T0 + s.end, s.avg_logprob, s.no_speech_prob, s.text.strip()))

    # longest segment files written today
    log("")
    log("LONGEST LINE-SEGMENTS VoiceStudio wrote since 12:30 today (one file per script line)")
    cut = time.mktime(time.strptime("2026-11-09 12:30", "%Y-%m-%d %H:%M"))
    rows = []
    for f in glob.glob(os.path.join(SEGDIR, "*.wav")):
        if os.path.getmtime(f) >= cut:
            try:
                with wave.open(f) as w:
                    rows.append((w.getnframes() / w.getframerate(), w.getframerate(), f))
            except Exception:
                pass
    rows.sort(reverse=True)
    log("segments since 12:30: %d | total audio %.1f s" % (len(rows), sum(r[0] for r in rows)))
    for d, sr, f in rows[:8]:
        log("  %6.2f s  %s  %s" % (d, time.strftime("%H:%M:%S", time.localtime(os.path.getmtime(f))), os.path.basename(f)))
    for d, sr, f in rows[:2]:
        seg = decode(f)
        log("")
        log("TRANSCRIPT of %s (%.1f s), language=hi, skipping off" % (os.path.basename(f), d))
        segs, info = model.transcribe(
            seg, language="hi", task="transcribe", beam_size=5, temperature=0.0,
            condition_on_previous_text=False, vad_filter=False, word_timestamps=False,
            no_speech_threshold=None, log_prob_threshold=None, compression_ratio_threshold=None)
        for s in segs:
            log("  %6.2f-%6.2f  logprob %5.2f | %s" % (s.start, s.end, s.avg_logprob, s.text.strip()))
except Exception:
    log("FAILED")
    log(traceback.format_exc())
log("[EXIT]")
