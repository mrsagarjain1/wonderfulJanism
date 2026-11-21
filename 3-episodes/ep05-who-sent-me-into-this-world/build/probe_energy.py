# -*- coding: utf-8 -*-
"""Loudness of ep05.mp3 in short windows, to see whether a stretch holds speech or silence.

Usage (workspace root): py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\probe_energy.py 764 768.5 0.1
Prints seconds and dBFS per window, and a bar. Writes nothing.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "ep05.mp3"
SR = 16000


def main():
    a, b, step = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
    cmd = ["ffmpeg", "-nostdin", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(AUDIO),
           "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    x = np.frombuffer(subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout, dtype=np.float32)
    n = int(step * SR)
    for i in range(0, len(x) - n + 1, n):
        rms = float(np.sqrt((x[i:i + n] ** 2).mean()))
        db = 20 * np.log10(rms + 1e-9)
        print(f"{a + i / SR:8.2f}  {db:6.1f} dB  " + "#" * max(0, int((db + 70) / 2)))


if __name__ == "__main__":
    main()
