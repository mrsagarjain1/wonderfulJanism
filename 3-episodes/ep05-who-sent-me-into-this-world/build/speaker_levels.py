# -*- coding: utf-8 -*-
"""Average voice level of each speaker in ep05.mp3 (dBFS RMS over the 20 ms frames where that speaker's words are on).

Run from the workspace root:  py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\speaker_levels.py
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ep05_align import AUDIO, HOP, make_alignment, speech_frames   # noqa: E402


def main():
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(AUDIO), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"]
    x = np.frombuffer(subprocess.run(cmd, stdout=subprocess.PIPE, check=True).stdout, dtype=np.float32)
    n = int(HOP * 16000)
    frames = len(x) // n
    power = (x[:frames * n].reshape(frames, n) ** 2).mean(axis=1)
    voice = speech_frames()
    result = make_alignment()
    items = result["items"]
    per, per_line = {}, {}
    for it in items:
        a, b = int(it["start"] / HOP), int(it["end"] / HOP)
        idx = [i for i in range(a, min(b, frames)) if voice[i]]
        if idx:
            per.setdefault(it["speaker"], []).extend(power[idx].tolist())
            per_line.setdefault(it["line"], []).extend(power[idx].tolist())
    print("speaker   frames   mean level (dBFS, power mean)   median frame   10th pct")
    for who in ("Muniraj", "Lina", "Harry"):
        p = np.array(per.get(who, [1e-12]))
        db = 10 * np.log10(p + 1e-12)
        print(f"{who:8s} {len(p):7d}   {10 * np.log10(p.mean() + 1e-12):7.1f}                       "
              f"{np.median(db):7.1f}      {np.percentile(db, 10):7.1f}")
    mean_db = {who: 10 * np.log10(np.mean(p) + 1e-12) for who, p in per.items()}
    first = {}
    for it in items:
        first.setdefault(it["line"], it)
    print("\nlines 8 dB or more below their speaker's mean (a viewer may miss them):")
    for n, p in sorted(per_line.items()):
        it = first[n]
        level = 10 * np.log10(np.mean(p) + 1e-12)
        if level < mean_db[it["speaker"]] - 8:
            text = result["script"]["lines"][n]["text"]
            m, s = divmod(it["start"], 60)
            print(f"  {int(m)}:{s:04.1f}  {it['speaker']:8s} {level:6.1f} dB  ({level - mean_db[it['speaker']]:+.1f})  {text[:70]}")


if __name__ == "__main__":
    main()
