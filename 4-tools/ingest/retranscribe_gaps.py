# -*- coding: utf-8 -*-
"""Re-transcribe the parts of a talk that the first Whisper pass cut off.

Why: in the first pass, decoding windows of 25 s or more ran out of tokens and the text just
stops (about 210 characters). This script finds those SRT blocks, cuts the audio of each range
into pieces of about 10 s at the quietest moment, and transcribes every piece on its own (no
previous-text prompt), so nothing can be cut off.

Usage:  py -3.12 retranscribe_gaps.py [source-folder]
  source-folder defaults to 2-sources\\rahasy-1 (needs audio\\*.mp3 and transcript\\rahasy-1.srt)
Writes in <source-folder>\\transcript\\ :
  retranscribe-pieces.json   every new piece: start, end, text, scores
  retranscribe.log           progress, flushed after every piece
The audio and the original SRT are only read.
"""
import glob
import json
import os
import re
import subprocess
import sys
import sysconfig
import time
import traceback
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "2-sources" / "rahasy-1"
AUDIO_DIR = SRC / "audio"
TR_DIR = SRC / "transcript"
# second argument (optional): a JSON file of ranges [{"start": s, "end": e}] made by find_thin_ranges.py;
# without it the ranges are the cut-off blocks of the original SRT
RANGES_FILE = Path(sys.argv[2]) if len(sys.argv) > 2 else None
TAG = "-thin" if RANGES_FILE else ""
LOGFILE = TR_DIR / f"retranscribe{TAG}.log"
OUT_JSON = TR_DIR / f"retranscribe{TAG}-pieces.json"

SR = 16000
MIN_BLOCK_S = 25.0      # an SRT block this long is suspect
SKIP_UP_TO_BLOCK = 16   # blocks 1-16 are the opening chant
MERGE_GAP_S = 1.0       # capped blocks closer than this form one range
SEARCH_LO, SEARCH_HI = 7.5, 11.5   # cut a piece 7.5-11.5 s after its start, at the quietest point
MAX_LAST = 13.5         # the last piece of a range may be this long

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

try:
    LOGFILE.write_text("", encoding="utf-8")
except Exception:
    pass


def log(msg):
    print(msg, flush=True)
    try:
        with open(LOGFILE, "a", encoding="utf-8") as f:
            f.write(str(msg) + "\n")
    except Exception:
        pass


# CUDA runtime DLLs from the nvidia-* pip packages (Windows).
_site = sysconfig.get_paths().get("purelib", "")
for _sub in ("cublas", "cudnn"):
    _binp = os.path.join(_site, "nvidia", _sub, "bin")
    if os.path.isdir(_binp):
        os.add_dll_directory(_binp)
        os.environ["PATH"] = _binp + os.pathsep + os.environ.get("PATH", "")
        log(f"[setup] CUDA DLL dir: {_binp}")

from faster_whisper import WhisperModel  # noqa: E402


def read_srt(path):
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    rows = []
    for b in re.split(r"\r?\n\r?\n", raw.strip()):
        p = b.splitlines()
        if len(p) < 3:
            continue
        m = re.match(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", p[1])
        if not m:
            continue
        g = [int(v) for v in m.groups()]
        s = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        e = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        rows.append((int(p[0]), s, e, " ".join(p[2:]).strip()))
    return rows


def load_audio(path):
    cmd = ["ffmpeg", "-nostdin", "-vn", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg decode failed:\n" + proc.stderr.decode("utf-8", "ignore")[-800:])
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def frame_energy(x):
    fr = 320  # 20 ms
    n = len(x) // fr
    e = np.sqrt((x[: n * fr].reshape(n, fr) ** 2).mean(axis=1))
    return np.convolve(e, np.ones(5) / 5, mode="same")


def plan_pieces(x, a, b):
    seg = x[int(a * SR): int(b * SR)]
    en = frame_energy(seg)
    total = len(seg) / SR
    pieces, pos = [], 0.0
    while total - pos > MAX_LAST:
        lo = int((pos + SEARCH_LO) * 50)
        hi = min(int((pos + SEARCH_HI) * 50), len(en) - 1)
        cut = (lo + int(np.argmin(en[lo:hi]))) / 50.0
        pieces.append((a + pos, a + cut))
        pos = cut
    pieces.append((a + pos, a + total))
    return pieces


def mmss(t):
    return f"{int(t // 60):d}:{int(t % 60):02d}"


def main():
    t0 = time.time()
    srt_path = TR_DIR / "rahasy-1.srt"
    audio_files = sorted(glob.glob(str(AUDIO_DIR / "*.mp3")))
    if not audio_files or not srt_path.exists():
        log("[error] need audio\\*.mp3 and transcript\\rahasy-1.srt in " + str(SRC))
        sys.exit(1)
    audio_path = audio_files[0]
    if RANGES_FILE:
        ranges = [{"start": g["start"], "end": g["end"], "blocks": []}
                  for g in json.loads(RANGES_FILE.read_text(encoding="utf-8"))]
        log(f"[plan] {len(ranges)} ranges from {RANGES_FILE.name}")
    else:
        rows = read_srt(srt_path)
        capped = [r for r in rows if (r[2] - r[1]) >= MIN_BLOCK_S and r[0] > SKIP_UP_TO_BLOCK]
        ranges = []
        for r in capped:
            if ranges and r[1] - ranges[-1]["end"] <= MERGE_GAP_S:
                ranges[-1]["end"] = r[2]
                ranges[-1]["blocks"].append(r[0])
            else:
                ranges.append({"start": r[1], "end": r[2], "blocks": [r[0]]})
        log(f"[plan] {len(capped)} suspect blocks ({sum(r[2] - r[1] for r in capped) / 60:.1f} min) in {len(ranges)} ranges")
    for g in ranges:
        blocks = f"  blocks {g['blocks'][0]}-{g['blocks'][-1]}" if g["blocks"] else ""
        log(f"[plan]   {mmss(g['start'])}-{mmss(g['end'])}{blocks}")

    log("[audio] decoding with ffmpeg -> 16 kHz mono float32")
    x = load_audio(audio_path)
    log(f"[audio] {os.path.basename(audio_path)}: {len(x) / SR:.1f} s")

    log("[model] loading large-v3 on cuda (float16)")
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    log("[model] ready")

    all_pieces = [p for g in ranges for p in plan_pieces(x, g["start"], g["end"])]
    log(f"[plan] {len(all_pieces)} pieces to transcribe")

    results, done = [], 0
    for gi, g in enumerate(ranges, 1):
        for (ps, pe) in plan_pieces(x, g["start"], g["end"]):
            done += 1
            clip = x[int(ps * SR): int(pe * SR)]
            segs, _info = model.transcribe(
                clip, language="hi", task="transcribe", beam_size=5,
                condition_on_previous_text=False, vad_filter=False, word_timestamps=False,
            )
            out = []
            for s in segs:
                out.append({
                    "start": round(ps + s.start, 2), "end": round(ps + s.end, 2),
                    "text": (s.text or "").strip(),
                    "avg_logprob": round(float(s.avg_logprob), 3),
                    "no_speech_prob": round(float(s.no_speech_prob), 3),
                    "compression_ratio": round(float(s.compression_ratio), 2),
                })
            text = " ".join(o["text"] for o in out)
            results.append({"range": gi, "start": round(ps, 2), "end": round(pe, 2), "segments": out})
            cps = len(text) / max(0.1, pe - ps)
            log(f"[piece {done:3d}/{len(all_pieces)}] range {gi:2d}  {mmss(ps)}-{mmss(pe)}  {pe - ps:4.1f}s  {len(text):3d} chars  {cps:4.1f} chars/s")
        OUT_JSON.write_text(json.dumps({"ranges": ranges, "pieces": results}, ensure_ascii=False, indent=1), encoding="utf-8")

    log(f"[done] {done} pieces in {time.time() - t0:.0f} s")
    log("[EXIT ok]")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("[FATAL]\n" + traceback.format_exc())
        log("[EXIT fail]")
        sys.exit(2)
