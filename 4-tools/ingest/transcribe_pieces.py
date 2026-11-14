# -*- coding: utf-8 -*-
"""Transcribe a whole talk in short pieces, so no stretch can be cut off.

Why: one pass over the whole file (transcribe.py) loses text. Decoding windows of 25 s or more run out of
tokens and the text just stops. Here the audio is cut into pieces of about 10 s at the quietest moment and
every piece is transcribed on its own (no previous-text prompt). About 3.5 times faster than real time on the
RTX 4060, and no repair pass is needed afterwards.
A piece with no sound at all in the file (digital silence) is not sent to Whisper, which would invent text for it
(rahasy-2 has 90 s of it at 5:56-7:26); it is listed in the check report instead.

Usage:  py -3.12 transcribe_pieces.py <source-folder> [--resume] [--max-pieces N]
        <source-folder> is a talk folder, for example 2-sources\\rahasy-2 (needs audio\\*.mp3).
        --resume       reuse the pieces already in <talk>-pieces.json (or the .partial.json of an interrupted run);
                       only missing pieces are transcribed, and the model is not loaded if none are missing
        --max-pieces   a quick test run on the first N pieces
Writes in <source-folder>\\transcript\\   (<talk> is the folder name):
  <talk>-full.srt         one block per Whisper segment
  <talk>-full.txt         plain text, one block per line
  <talk>-full-timed.txt   the same with [mm:ss] at the start of each line, for reading and auditing
  <talk>-pieces.json      every piece with its segments and scores (same shape as retranscribe-pieces.json)
  <talk>-check.txt        what needs a listen: silent pieces, pieces with no text, thin or dense text,
                          low confidence, repetition, and silences of 6 s or more between blocks
  <talk>-transcribe.log   progress, flushed after every piece
The audio is only read. Do not run it while VoiceStudio is rendering (they share the 8 GB card).
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import sysconfig
import time
import traceback
from pathlib import Path

import numpy as np

ap = argparse.ArgumentParser(description="Transcribe a whole talk in pieces of about 10 s.")
ap.add_argument("source", help="talk folder, for example 2-sources\\rahasy-2")
ap.add_argument("--resume", action="store_true", help="reuse pieces already transcribed")
ap.add_argument("--max-pieces", type=int, default=None, help="only the first N pieces (test run)")
ARGS = ap.parse_args()

SRC = Path(ARGS.source).resolve()
TALK = SRC.name
AUDIO_DIR = SRC / "audio"
TR_DIR = SRC / "transcript"
TR_DIR.mkdir(parents=True, exist_ok=True)
LOGFILE = TR_DIR / f"{TALK}-transcribe.log"

SR = 16000
SEARCH_LO, SEARCH_HI = 7.5, 11.5   # cut a piece 7.5-11.5 s after its start, at the quietest point
MAX_LAST = 13.5                    # the last piece may be this long
HOLE_S = 6.0                       # a silence this long between two blocks is worth a look
SILENT_RMS = 0.001                 # a piece quieter than this (about -60 dB; speech is about 0.08) has no sound in the file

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

_model = None


def get_model():
    """Load the model on first use, so a --resume run with nothing left to do does not touch the GPU."""
    global _model
    if _model is None:
        log("[model] loading large-v3 on cuda (float16)")
        _model = WhisperModel("large-v3", device="cuda", compute_type="float16")
        log("[model] ready")
    return _model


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


def ts(t):
    t = max(0.0, t)
    h, rem = divmod(int(t), 3600)
    m, s = divmod(rem, 60)
    ms = int(round((t - int(t)) * 1000))
    if ms == 1000:
        ms, s = 0, s + 1
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_outputs(results, total):
    """SRT, text, timed text and the check report from the piece results."""
    blocks, flagged, silent = [], [], []
    last_text = None
    for piece in results:
        ps, pe = piece["start"], piece["end"]
        dur = max(0.1, pe - ps)
        if piece.get("silent"):
            if silent and abs(silent[-1][1] - ps) < 0.05:
                silent[-1][1] = pe
            else:
                silent.append([ps, pe])
            continue
        segs = [s for s in piece["segments"] if s["text"].strip()]
        text = " ".join(s["text"].strip() for s in segs)
        why = []
        if not segs:
            if dur >= 4.0:
                why.append(f"no text in {dur:.0f} s")
        else:
            cps = len(text) / dur
            if dur >= 6.0 and cps < 4.0:
                why.append(f"thin {cps:.1f} chars/s")
            if cps > 20.0:
                why.append(f"dense {cps:.1f} chars/s")
            if any(s["no_speech_prob"] > 0.6 for s in segs):
                why.append("no_speech " + str(max(s["no_speech_prob"] for s in segs)))
            if any(s["avg_logprob"] < -1.0 for s in segs):
                why.append("logprob " + str(min(s["avg_logprob"] for s in segs)))
            if any(s["compression_ratio"] > 2.4 for s in segs):
                why.append("repetition " + str(max(s["compression_ratio"] for s in segs)))
        for s in segs:
            t = s["text"].strip()
            if t == last_text:
                why.append("same text twice in a row")
            last_text = t
            blocks.append((s["start"], s["end"], t))
        if why:
            flagged.append((ps, pe, why, text))
    blocks.sort(key=lambda b: (b[0], b[1]))

    with open(TR_DIR / f"{TALK}-full.srt", "w", encoding="utf-8", newline="\n") as f:
        for i, (s, e, t) in enumerate(blocks, 1):
            f.write(f"{i}\n{ts(s)} --> {ts(e)}\n{t}\n\n")
    (TR_DIR / f"{TALK}-full.txt").write_text("\n".join(t for (_s, _e, t) in blocks) + "\n", encoding="utf-8")
    (TR_DIR / f"{TALK}-full-timed.txt").write_text(
        "\n".join(f"[{mmss(s)}] {t}" for (s, _e, t) in blocks) + "\n", encoding="utf-8")

    holes = []
    edges = [0.0] + [b[1] for b in blocks]
    starts = [b[0] for b in blocks] + [total]
    for a, b in zip(edges, starts):
        if b - a >= HOLE_S:
            holes.append((a, b))
    chars = sum(len(t) for (_s, _e, t) in blocks)
    rep = [f"CHECK {TALK}: {len(results)} pieces | {len(blocks)} blocks | {chars} characters | "
           f"{chars / max(1.0, total):.1f} chars/s over {mmss(total)}", ""]
    rep.append(f"NO SOUND IN THE FILE (digital silence, not transcribed) ({len(silent)}):")
    for (a, b) in silent:
        rep.append(f"  {mmss(a)}-{mmss(b)} ({b - a:.0f} s)")
    rep.append("")
    rep.append(f"PIECES THAT NEED A LISTEN ({len(flagged)}):")
    for (ps, pe, why, text) in flagged:
        rep.append(f"  [{mmss(ps)}-{mmss(pe)}] {', '.join(why)} | {text[:90]}")
    rep.append("")
    rep.append(f"SILENCES OF {HOLE_S:.0f} s OR MORE BETWEEN BLOCKS ({len(holes)}):")
    for (a, b) in holes:
        rep.append(f"  {mmss(a)}-{mmss(b)} ({b - a:.0f} s)")
    (TR_DIR / f"{TALK}-check.txt").write_text("\n".join(rep) + "\n", encoding="utf-8")
    return len(blocks), chars, len(flagged), len(holes), len(silent)


def read_done():
    """Pieces from an earlier run, by (start, end)."""
    done = {}
    for name in (f"{TALK}-pieces.json", f"{TALK}-pieces.partial.json"):
        p = TR_DIR / name
        if p.exists():
            try:
                for piece in json.loads(p.read_text(encoding="utf-8"))["pieces"]:
                    done[(piece["start"], piece["end"])] = piece
            except Exception:
                log(f"[warn] could not read {name}; ignoring it")
    return done


def main():
    t0 = time.time()
    audio_files = sorted(glob.glob(str(AUDIO_DIR / "*.mp3")))
    if not audio_files:
        log("[error] no audio\\*.mp3 in " + str(SRC))
        sys.exit(1)
    audio_path = audio_files[0]
    log("[audio] decoding with ffmpeg -> 16 kHz mono float32")
    x = load_audio(audio_path)
    total = len(x) / SR
    log(f"[audio] {os.path.basename(audio_path)}: {total:.1f} s ({mmss(total)})")

    pieces = plan_pieces(x)
    if ARGS.max_pieces:
        pieces = pieces[:ARGS.max_pieces]
    log(f"[plan] {len(pieces)} pieces of about 10 s" + (" (test run)" if ARGS.max_pieces else ""))
    done = read_done() if ARGS.resume else {}
    if ARGS.resume:
        log(f"[resume] {len(done)} pieces from an earlier run")

    results, reused, silent_n = [], 0, 0
    json_path = TR_DIR / f"{TALK}-pieces.json"
    partial_path = TR_DIR / f"{TALK}-pieces.partial.json"
    ranges = [{"start": 0.0, "end": round(total, 2), "blocks": []}]
    for i, (ps, pe) in enumerate(pieces, 1):
        clip = x[int(ps * SR): int(pe * SR)]
        key = (round(ps, 2), round(pe, 2))
        if len(clip) == 0 or float(np.sqrt((clip ** 2).mean())) < SILENT_RMS:
            results.append({"range": 1, "start": key[0], "end": key[1], "segments": [], "silent": True})
            silent_n += 1
            log(f"[piece {i:3d}/{len(pieces)}] {mmss(ps)}-{mmss(pe)}  no sound in the file, not transcribed")
            continue
        if key in done:
            results.append(done[key])
            reused += 1
            continue
        segs, _info = get_model().transcribe(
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
        results.append({"range": 1, "start": key[0], "end": key[1], "segments": out})
        cps = len(text) / max(0.1, pe - ps)
        log(f"[piece {i:3d}/{len(pieces)}] {mmss(ps)}-{mmss(pe)}  {pe - ps:4.1f}s  {len(text):3d} chars  {cps:4.1f} chars/s")
        if i % 10 == 0:
            partial_path.write_text(json.dumps({"ranges": ranges, "pieces": results}, ensure_ascii=False, indent=1), encoding="utf-8")

    if reused:
        log(f"[resume] {reused} pieces reused, {len(results) - reused - silent_n} transcribed now")
    json_path.write_text(json.dumps({"ranges": ranges, "pieces": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    if partial_path.exists():
        partial_path.unlink()
    n_blocks, chars, n_flag, n_holes, n_silent = write_outputs(results, total if not ARGS.max_pieces else pieces[-1][1])
    dt = time.time() - t0
    log(f"[done] {n_blocks} blocks, {chars} characters, {n_flag} pieces flagged, {n_holes} silences of {HOLE_S:.0f} s or more, "
        f"{n_silent} stretches with no sound in the file")
    log(f"[done] {dt:.0f} s wall time ({(pieces[-1][1]) / dt:.1f}x realtime)")
    log("[EXIT ok]")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("[FATAL]\n" + traceback.format_exc())
        log("[EXIT fail]")
        sys.exit(2)
