# -*- coding: utf-8 -*-
"""English piece-wise transcription of the ep08 podcast render, for subtitle word timings.

Same approach as the ep04 build (transcribe_ep04.py) and 4-tools\\ingest\\transcribe_pieces.py: cut the
audio into pieces of about 10 s at the quietest point, transcribe each piece on its own with
large-v3, beam 5, no previous-text prompt, English, word_timestamps=True (the subtitles need
word-level timing).

Usage (from the workspace root):  py -3.12 3-episodes\\ep08-who-keeps-the-wheel-turning\\build\\transcribe_ep08.py
Writes build\\ep08-whisper-pieces.json and build\\ep08-transcribe.log. Reads only ep08.mp3.
"""
import json
import os
import subprocess
import sys
import sysconfig
import time
import traceback
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
AUDIO = Path(r"C:\Users\user\Documents\philosphy\podcast\rahasya-eng\ep08\ep08.mp3")
JSON_PATH = BUILD / "ep08-whisper-pieces.json"
LOGFILE = BUILD / "ep08-transcribe.log"

SR = 16000
SEARCH_LO, SEARCH_HI = 7.5, 11.5
MAX_LAST = 13.5
SILENT_RMS = 0.001

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass
LOGFILE.write_text("", encoding="utf-8")


def log(msg):
    print(msg, flush=True)
    with open(LOGFILE, "a", encoding="utf-8") as f:
        f.write(str(msg) + "\n")


_site = sysconfig.get_paths().get("purelib", "")
for _sub in ("cublas", "cudnn"):
    _binp = os.path.join(_site, "nvidia", _sub, "bin")
    if os.path.isdir(_binp):
        os.add_dll_directory(_binp)
        os.environ["PATH"] = _binp + os.pathsep + os.environ.get("PATH", "")

from faster_whisper import WhisperModel  # noqa: E402


def load_audio(path):
    cmd = ["ffmpeg", "-nostdin", "-vn", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg decode failed:\n" + proc.stderr.decode("utf-8", "ignore")[-800:])
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def frame_energy(x):
    fr = 320
    n = len(x) // fr
    e = np.sqrt((x[: n * fr].reshape(n, fr) ** 2).mean(axis=1))
    return np.convolve(e, np.ones(5) / 5, mode="same")


def plan_pieces(x):
    en = frame_energy(x)
    total = len(x) / SR
    pieces, pos = [], 0.0
    while total - pos > MAX_LAST:
        lo = int((pos + SEARCH_LO) * 50)
        hi = min(int((pos + SEARCH_HI) * 50), len(en) - 1)
        cut = (lo + int(np.argmin(en[lo:hi]))) / 50.0
        pieces.append((pos, cut))
        pos = cut
    pieces.append((pos, total))
    return pieces


def mmss(t):
    return f"{int(t // 60):d}:{int(t % 60):02d}"


def main():
    t0 = time.time()
    os.environ.setdefault("HF_HUB_ENABLE_HF_TRANSFER", "1")
    log(f"[audio] decoding {AUDIO}")
    x = load_audio(AUDIO)
    total = len(x) / SR
    log(f"[audio] {total:.1f} s ({mmss(total)})")
    pieces = plan_pieces(x)
    log(f"[plan] {len(pieces)} pieces")
    log("[model] loading large-v3 on cuda (float16)")
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    log("[model] ready")

    results = []
    for i, (ps, pe) in enumerate(pieces, 1):
        clip = x[int(ps * SR): int(pe * SR)]
        if len(clip) == 0 or float(np.sqrt((clip ** 2).mean())) < SILENT_RMS:
            results.append({"start": round(ps, 2), "end": round(pe, 2), "segments": [], "silent": True})
            log(f"[piece {i:3d}/{len(pieces)}] {mmss(ps)}-{mmss(pe)}  no sound in the file")
            continue
        # Second pass: every suppression threshold is off. With the defaults the first pass silently dropped
        # six quiet Harry sentences (see ep08-audit.txt); real speech is never skipped this way.
        segs, _info = model.transcribe(
            clip, language="en", task="transcribe", beam_size=5,
            condition_on_previous_text=False, vad_filter=False, word_timestamps=True,
            no_speech_threshold=None, log_prob_threshold=None, compression_ratio_threshold=None,
        )
        out = []
        for s in segs:
            out.append({
                "start": round(ps + s.start, 2), "end": round(ps + s.end, 2),
                "text": (s.text or "").strip(),
                "avg_logprob": round(float(s.avg_logprob), 3),
                "no_speech_prob": round(float(s.no_speech_prob), 3),
                "compression_ratio": round(float(s.compression_ratio), 2),
                "words": [
                    {"start": round(ps + w.start, 3), "end": round(ps + w.end, 3), "word": w.word}
                    for w in (s.words or [])
                ],
            })
        text = " ".join(o["text"] for o in out)
        results.append({"start": round(ps, 2), "end": round(pe, 2), "segments": out})
        log(f"[piece {i:3d}/{len(pieces)}] {mmss(ps)}-{mmss(pe)}  {len(text):3d} chars")
        if i % 10 == 0:
            JSON_PATH.write_text(json.dumps({"pieces": results}, ensure_ascii=False), encoding="utf-8")

    JSON_PATH.write_text(json.dumps({"pieces": results}, ensure_ascii=False), encoding="utf-8")
    dt = time.time() - t0
    chars = sum(len(s["text"]) for p in results for s in p["segments"])
    log(f"[done] {chars} characters, {dt:.0f} s wall time ({total / dt:.1f}x realtime)")
    log("[EXIT ok]")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("[FATAL]\n" + traceback.format_exc())
        log("[EXIT fail]")
        sys.exit(2)
