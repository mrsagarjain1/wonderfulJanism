# -*- coding: utf-8 -*-
"""Find the babble in ep04.mp3.

Mode 1 (scan): flag caption cues whose words are mostly not in the script (Whisper
hallucination over gibberish shows as out-of-script text).
Mode 2 (probe): transcribe a clip with thresholds None, auto language - the memory
test for babble: real speech ~0.97 word prob, babble ~0.6 nonsense or wrong language.

Run from the workspace root:
  py -3.12 3-episodes\\ep04-who-runs-your-life\\build\\probe_babble.py scan
  py -3.12 3-episodes\\ep04-who-runs-your-life\\build\\probe_babble.py probe 634 652
"""
import json
import os
import re
import subprocess
import sys
import sysconfig
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "ep04.mp3"
SR = 16000

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def norm(token):
    token = token.lower().replace("\u2019", "'")
    return re.sub(r"[^a-z0-9]+", "", token)


def scan():
    script_words = set()
    for line in (ROOT / "script.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*(Lina|Muniraj)\s*:\s*(.*)$", line)
        if not m:
            continue
        body = re.sub(r"^\([^)]*\)\s*", "", m.group(2))
        body = re.sub(r"\[[^]]*\]", " ", body)
        for token in re.findall(r"[A-Za-z0-9]+(?:['\u2019][A-Za-z0-9]+)*", body):
            if norm(token):
                script_words.add(norm(token))
    srt = (ROOT / "ep04-captions.srt").read_text(encoding="utf-8-sig")
    blocks = re.findall(r"(\d\d:\d\d:\d\d,\d\d\d --> \d\d:\d\d:\d\d,\d\d\d)\n(.+?)(?:\n\n|\Z)", srt, re.S)
    print(f"script words={len(script_words)} cues={len(blocks)}")
    for stamp, text in blocks:
        words = [norm(w) for w in re.findall(r"[A-Za-z0-9]+(?:['\u2019][A-Za-z0-9]+)*", text)]
        words = [w for w in words if w]
        if len(words) < 3:
            continue
        inside = sum(1 for w in words if w in script_words)
        if inside / len(words) < 0.5:
            print(f"{stamp}  in-script {inside}/{len(words)}  {' '.join(text.split())}")


def load_clip(a, b):
    cmd = ["ffmpeg", "-nostdin", "-ss", str(a), "-to", str(b), "-i", str(AUDIO),
           "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg decode failed")
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def probe(a, b):
    _site = sysconfig.get_paths().get("purelib", "")
    for _sub in ("cublas", "cudnn"):
        _binp = os.path.join(_site, "nvidia", _sub, "bin")
        if os.path.isdir(_binp):
            os.add_dll_directory(_binp)
            os.environ["PATH"] = _binp + os.pathsep + os.environ.get("PATH", "")
    from faster_whisper import WhisperModel
    clip = load_clip(a, b)
    rms = float(np.sqrt((clip ** 2).mean()))
    print(f"clip {a}-{b}: {len(clip)/SR:.1f}s rms={rms:.4f}")
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    segs, info = model.transcribe(
        clip, task="transcribe", beam_size=5, vad_filter=False,
        condition_on_previous_text=False, word_timestamps=True,
        no_speech_threshold=None, log_prob_threshold=None,
        compression_ratio_threshold=None,
    )
    print(f"detected language={info.language} p={info.language_probability:.2f}")
    for s in segs:
        print(f"[{a + s.start:7.2f}-{a + s.end:7.2f}] lp={s.avg_logprob:+.3f} nsp={s.no_speech_prob:.2f} | {' '.join((s.text or '').split())}")
        for w in (s.words or []):
            p = getattr(w, "probability", None)
            print(f"    w {a + w.start:7.2f}-{a + w.end:7.2f} p={p if p is None else round(p, 2)} {' '.join(str(w.word).split())}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "probe":
        ranges = [(float(x), float(y)) for x, y in zip(sys.argv[2::2], sys.argv[3::2])]
        _site = sysconfig.get_paths().get("purelib", "")
        for _sub in ("cublas", "cudnn"):
            _binp = os.path.join(_site, "nvidia", _sub, "bin")
            if os.path.isdir(_binp):
                os.add_dll_directory(_binp)
                os.environ["PATH"] = _binp + os.pathsep + os.environ.get("PATH", "")
        from faster_whisper import WhisperModel
        model = WhisperModel("large-v3", device="cuda", compute_type="float16")
        for a, b in ranges:
            clip = load_clip(a, b)
            rms = float(np.sqrt((clip ** 2).mean()))
            print(f"=== clip {a}-{b}: {len(clip)/SR:.1f}s rms={rms:.4f}")
            segs, info = model.transcribe(
                clip, task="transcribe", beam_size=5, vad_filter=False,
                condition_on_previous_text=False, word_timestamps=True,
                no_speech_threshold=None, log_prob_threshold=None,
                compression_ratio_threshold=None,
            )
            print(f"language={info.language} p={info.language_probability:.2f}")
            for s in segs:
                print(f"[{a + s.start:7.2f}-{a + s.end:7.2f}] lp={s.avg_logprob:+.3f} nsp={s.no_speech_prob:.2f} | {' '.join((s.text or '').split())}")
    else:
        scan()
