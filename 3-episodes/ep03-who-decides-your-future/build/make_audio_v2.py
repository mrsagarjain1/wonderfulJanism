"""Edited ep03 audio for the v2 video: the two VoiceStudio babble stretches cut out.

Both stretches were checked with Whisper on tight windows (18 Nov 2026): nonsense words or another
language, no script words. The user asked for them to be removed.
  1. 24:08.05-24:36.55: Lina's line "That's a terrifying way to sell an apology." came out as 28 s of babble.
     Cut from the digital-silence gap after Muniraj's "His own wife." to just before his "So it's better
     for the husband...", with 0.35 s of silence put back so the two lines have a natural pause.
  2. 27:28.05-27:50.20: a babble tail after Muniraj's "...Maharaj ki Jai", up to the digital-silence gap
     before Lina's episode 4 tease.
The other scripts import CUTS, map_time and AUDIO_V2 from here, so captions, slides and bars follow the cuts.

Run from the workspace root:  py -3.12 3-episodes\\ep03-who-decides-your-future\\build\\make_audio_v2.py
"""
import subprocess
import wave
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
SOURCE = Path(r"C:\Users\user\Documents\philosphy\podcast\rahasya-eng\ep03\ep03.mp3")
AUDIO_V2 = BUILD / "ep03-audio-v2.wav"
RATE = 48000
FADE = 0.005             # 5 ms fade on both sides of each join, against clicks

# (cut start, cut end, seconds of silence put in its place), in seconds of the original audio.
CUTS = [
    (1448.047, 1476.545, 0.35),
    (1648.050, 1670.200, 0.0),
]


def map_time(t):
    """Original time -> edited time. A time inside a cut maps to the end of the join."""
    shift = 0.0
    for start, end, silence in CUTS:
        if t < start:
            break
        if t < end:
            return start + shift + silence
        shift += silence - (end - start)
    return t + shift


def in_cut(t):
    return any(start <= t < end for start, end, _ in CUTS)


def edited_duration(original_duration):
    return original_duration + sum(silence - (end - start) for start, end, silence in CUTS)


def main():
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(SOURCE), "-f", "f32le", "-ac", "1",
                          "-ar", str(RATE), "-"], stdout=subprocess.PIPE, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    fade = int(FADE * RATE)
    pieces, cursor = [], 0
    for start, end, silence in CUTS:
        a, b = int(round(start * RATE)), int(round(end * RATE))
        head = x[cursor:a].copy()
        head[-fade:] *= np.linspace(1, 0, fade)
        pieces += [head, np.zeros(int(round(silence * RATE)))]
        cursor = b
    tail = x[cursor:].copy()
    tail[:fade] *= np.linspace(0, 1, fade)
    # Every join after the first piece fades in as well.
    for i in range(2, len(pieces), 2):
        pieces[i][:fade] *= np.linspace(0, 1, fade)
    pieces.append(tail)
    y = np.concatenate(pieces)
    pcm = np.clip(np.round(y * 32767), -32768, 32767).astype("<i2")
    with wave.open(str(AUDIO_V2), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(pcm.tobytes())
    print(f"original {len(x) / RATE:.3f} s -> edited {len(y) / RATE:.3f} s (expected {edited_duration(len(x) / RATE):.3f})")
    print(AUDIO_V2, AUDIO_V2.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
