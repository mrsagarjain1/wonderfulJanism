# -*- coding: utf-8 -*-
"""Listen again, with Whisper, to the stretches of ep08.mp3 that the first pass left empty.

For every range a:b (seconds in ep08.mp3) the clip a-1 .. b+1 is transcribed twice with every
suppression threshold off (so nothing is silently skipped):
  forced English  -> the words and times that can patch the caption timing (ep08-gap-probe.json)
  auto language   -> a babble check: real speech shows a steady language and a high word probability,
                     a runaway clip shows a wrong language or nonsense (see probe_babble.py in the ep04 build)
Writes build\\ep08-gap-probe.txt and build\\ep08-gap-probe.json.

Run from the workspace root:
  py -3.12 3-episodes\\ep08-who-keeps-the-wheel-turning\\build\\probe_gaps_ep08.py 495.5:499.3 668.3:670.3 ...
"""
import json
import os
import subprocess
import sys
import sysconfig
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
AUDIO = Path(r"C:\Users\user\Documents\philosphy\podcast\rahasya-eng\ep08\ep08.mp3")
SR = 16000
CONTEXT = float(os.environ.get("GAP_CONTEXT", "1.5"))        # seconds of audio kept on each side of a range
OUT_NAME = os.environ.get("GAP_OUT", "ep08-gap-probe")        # output file stem in build\

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

_site = sysconfig.get_paths().get("purelib", "")
for _sub in ("cublas", "cudnn"):
    _binp = os.path.join(_site, "nvidia", _sub, "bin")
    if os.path.isdir(_binp):
        os.add_dll_directory(_binp)
        os.environ["PATH"] = _binp + os.pathsep + os.environ.get("PATH", "")

from faster_whisper import WhisperModel  # noqa: E402


def load_clip(a, b):
    cmd = ["ffmpeg", "-nostdin", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(AUDIO),
           "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg decode failed")
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def run(model, clip, offset, language):
    segs, info = model.transcribe(
        clip, language=language, task="transcribe", beam_size=5, vad_filter=False,
        condition_on_previous_text=False, word_timestamps=True,
        no_speech_threshold=None, log_prob_threshold=None, compression_ratio_threshold=None,
    )
    out = []
    for s in segs:
        out.append({
            "start": round(offset + s.start, 2), "end": round(offset + s.end, 2),
            "text": " ".join((s.text or "").split()),
            "avg_logprob": round(float(s.avg_logprob), 3), "no_speech_prob": round(float(s.no_speech_prob), 3),
            "words": [{"start": round(offset + w.start, 3), "end": round(offset + w.end, 3),
                       "word": w.word.strip(), "p": round(float(getattr(w, "probability", 0.0)), 2)}
                      for w in (s.words or [])],
        })
    return out, info


def main():
    ranges = []
    for arg in sys.argv[1:]:
        a, b = arg.split(":")
        ranges.append((float(a), float(b)))
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    report, patch = [], []
    for a, b in ranges:
        lo = max(0.0, a - CONTEXT)
        clip = load_clip(lo, b + CONTEXT)
        rms = float(np.sqrt((clip ** 2).mean()))
        forced, _ = run(model, clip, lo, "en")
        auto, info = run(model, clip, lo, None)
        report.append(f"=== {a:.2f}-{b:.2f}  (clip {lo:.2f}-{b + CONTEXT:.2f}, rms {rms:.4f}, auto language {info.language} p={info.language_probability:.2f})")
        report.append("  forced English:")
        for s in forced:
            report.append(f"    [{s['start']:7.2f}-{s['end']:7.2f}] lp={s['avg_logprob']:+.3f} nsp={s['no_speech_prob']:.2f} | {s['text']}")
            report.append("       " + "  ".join(f"{w['word']}({w['start']:.2f}-{w['end']:.2f},p{w['p']})" for w in s["words"]))
        report.append("  auto language:")
        for s in auto:
            report.append(f"    [{s['start']:7.2f}-{s['end']:7.2f}] lp={s['avg_logprob']:+.3f} | {s['text']}")
        patch.append({"a": a, "b": b, "segments": forced})
        print(report[-1] if False else f"done {a:.1f}-{b:.1f}", flush=True)
    (BUILD / f"{OUT_NAME}.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    (BUILD / f"{OUT_NAME}.json").write_text(json.dumps(patch, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[EXIT ok]")


if __name__ == "__main__":
    main()
