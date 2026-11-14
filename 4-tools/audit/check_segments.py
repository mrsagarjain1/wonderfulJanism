# -*- coding: utf-8 -*-
"""Transcribe the six flawed cached line-segments (and two good ones for comparison).
Output: build\\check_segments.log (UTF-8)."""
import os
import subprocess
import sys
import sysconfig
import traceback
import wave

import numpy as np

SEG = r"C:\Users\user\AppData\Roaming\OmniVoice\outputs\longform_cache\segments"
LOG = r"C:\Users\user\Documents\philosphy\wonderfulJanism\build\check_segments.log"
SR = 16000
CASES = [
    ("line 2   Harry    'Let me introduce my guest. <name in Devanagari>'", "64465855d8885d8f79c7.wav"),
    ("line 169 Harry    'From a forgiveness ritual in a small town...'", "efaefcec4dbf8545a4d9.wav"),
    ("line 171 Harry    'Leave us with the heart of it...'", "fc3d1b9f720bed40da64.wav"),
    ("line 90  Muniraj  'Heh. And the tradition counts eighteen thousand...'", "6355190b4c4b1a288b6e.wav"),
    ("line 123 Muniraj  'And look at the world...' (rushed)", "23dd028e95070f5e7e79.wav"),
    ("line 137 Muniraj  'Such is the power of a pure form...' (rushed)", "0d301543821c958df615.wav"),
    ("GOOD     Muniraj  'Yes. Well, the whole world talks about controlling the population'", "9702c79c5f8accd35df4.wav"),
]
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


def decode(path):
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return np.frombuffer(p.stdout, dtype=np.float32).copy()


try:
    from faster_whisper import WhisperModel
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    for title, name in CASES:
        path = os.path.join(SEG, name)
        a = decode(path)
        d = len(a) / SR
        rms = 20 * np.log10(float(np.sqrt(np.mean(a ** 2))) + 1e-9)
        pk = 20 * np.log10(float(np.max(np.abs(a))) + 1e-9)
        # fraction of 50 ms frames that are loud
        fr = SR // 20
        n = len(a) // fr
        loud = float(np.mean([20 * np.log10(float(np.sqrt(np.mean(a[i * fr:(i + 1) * fr] ** 2))) + 1e-9) > -40 for i in range(n)]))
        log("")
        log("%s" % title)
        log("   file %s | %.2f s | rms %.1f dB | peak %.1f dB | %.0f%% of frames loud" % (name, d, rms, pk, loud * 100))
        for lang in ("en", "hi"):
            segs, info = model.transcribe(a, language=lang, task="transcribe", beam_size=5, temperature=0.0,
                                          condition_on_previous_text=False, vad_filter=False, word_timestamps=True,
                                          no_speech_threshold=None, log_prob_threshold=None, compression_ratio_threshold=None)
            txt = []
            nw = 0
            lp = []
            for s in segs:
                txt.append(s.text.strip())
                nw += len(s.words or [])
                lp.append(s.avg_logprob)
            log("   [%s] %d words, mean logprob %s | %s" % (lang, nw, ("%.2f" % (sum(lp) / len(lp))) if lp else "-", " ".join(txt)[:230]))
except Exception:
    log("FAILED")
    log(traceback.format_exc())
log("[EXIT]")
