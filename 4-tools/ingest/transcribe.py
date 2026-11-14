"""
Transcribe the Hindi audio discourse in this folder using faster-whisper.

Audio is decoded with ffmpeg (16 kHz mono float32) and handed to faster-whisper as a
numpy array. This deliberately bypasses faster-whisper's internal PyAV decoder, which is
incompatible with the installed PyAV version (av.open rejects 'metadata_errors').

- Tries GPU (large-v3, float16); on any failure it falls back to CPU (int8).
- Writes <audio-stem>.txt (plain transcript) and <audio-stem>.srt (timestamped).
- Mirrors progress to transcribe.log so output survives even if the terminal closes.
"""
import os
import sys
import glob
import time
import subprocess
import traceback
import sysconfig

import numpy as np

WORKDIR = r"C:\Users\user\Documents\philosphy\wonderfulJanism"
MODEL_SIZE = "large-v3"
LANG = "hi"
SR = 16000
LOGFILE = os.path.join(WORKDIR, "transcribe.log")

try:
    open(LOGFILE, "w", encoding="utf-8").close()
except Exception:
    pass

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def log(msg):
    print(msg, flush=True)
    try:
        with open(LOGFILE, "a", encoding="utf-8") as f:
            f.write(str(msg) + "\n")
    except Exception:
        pass


# Make the CUDA runtime DLLs from the nvidia-* pip packages discoverable on Windows.
_site = sysconfig.get_paths().get("purelib", "")
for _sub in ("cublas", "cudnn"):
    _binp = os.path.join(_site, "nvidia", _sub, "bin")
    if os.path.isdir(_binp):
        try:
            os.add_dll_directory(_binp)
            os.environ["PATH"] = _binp + os.pathsep + os.environ.get("PATH", "")
            log(f"[setup] CUDA DLL dir: {_binp}")
        except Exception as e:
            log(f"[setup] could not add DLL dir {_binp}: {e!r}")

from faster_whisper import WhisperModel


def find_audio():
    audio = []
    for ext in ("*.mp3", "*.wav", "*.m4a", "*.ogg", "*.flac", "*.aac"):
        audio.extend(glob.glob(os.path.join(WORKDIR, ext)))
    if not audio:
        log("[error] no audio file found in " + WORKDIR)
        sys.exit(1)
    audio.sort()
    return audio[0]


def load_audio_ffmpeg(path, sr=SR):
    cmd = [
        "ffmpeg", "-nostdin", "-vn", "-i", path,
        "-f", "f32le", "-ac", "1", "-ar", str(sr), "-",
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        tail = proc.stderr.decode("utf-8", "ignore")[-800:]
        raise RuntimeError("ffmpeg decode failed:\n" + tail)
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def fmt_ts(seconds):
    if seconds < 0:
        seconds = 0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    if ms == 1000:
        ms, s = 0, s + 1
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def attempt(samples, txt_path, srt_path, device, compute_type):
    log(f"[model] loading {MODEL_SIZE} on {device} ({compute_type})...")
    model = WhisperModel(MODEL_SIZE, device=device, compute_type=compute_type)
    log(f"[model] ready on {device}; starting transcription (language={LANG})")

    segments, info = model.transcribe(
        samples,
        language=LANG,
        task="transcribe",
        beam_size=5,
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=500),
    )
    total = float(getattr(info, "duration", 0.0)) or (len(samples) / SR)
    log(f"[run] audio duration: {total:.1f}s")

    parts = []
    with open(srt_path, "w", encoding="utf-8") as srt:
        for i, seg in enumerate(segments, 1):
            line = (seg.text or "").strip()
            parts.append(line)
            srt.write(f"{i}\n{fmt_ts(seg.start)} --> {fmt_ts(seg.end)}\n{line}\n\n")
            srt.flush()
            pct = (seg.end / total * 100.0) if total else 0.0
            log(f"[seg {i:4d}] {seg.end:8.1f}s / {total:.0f}s  ({pct:5.1f}%)")

    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts).strip() + "\n")
    return total


def main():
    t0 = time.time()
    audio = find_audio()
    stem, _ = os.path.splitext(audio)
    txt_path = stem + ".txt"
    srt_path = stem + ".srt"
    log(f"[audio] {os.path.basename(audio)}")

    log("[audio] decoding with ffmpeg -> 16 kHz mono float32")
    samples = load_audio_ffmpeg(audio)
    log(f"[audio] decoded {len(samples):,} samples ({len(samples) / SR:.1f}s)")

    total, used = None, None
    for device, compute_type in (("cuda", "float16"), ("cpu", "int8")):
        try:
            total = attempt(samples, txt_path, srt_path, device, compute_type)
            used = device
            break
        except Exception:
            log(f"[warn] {device} path failed:")
            log(traceback.format_exc())
            if device == "cuda":
                log("[warn] retrying on CPU (int8) - this will be slower...")
            else:
                log("[FATAL] CPU path also failed. Giving up.")
                log("[EXIT fail]")
                sys.exit(2)

    dt = time.time() - t0
    speed = (total / dt) if (total and dt) else 0.0
    log("[done] transcription complete.")
    log(f"[done] device: {used}   wall time: {dt:.1f}s   ({speed:.1f}x realtime)")
    log(f"[done] TXT: {txt_path}")
    log(f"[done] SRT: {srt_path}")
    log("[EXIT ok]")


if __name__ == "__main__":
    main()
