# -*- coding: utf-8 -*-
"""Find where ep05.mp3 sits inside an exported video, at several points, so main-part times can become video times.

An editor export can add or cut material (a longer intro, a disclaimer card, an end screen). This matches the loudness
envelope of the narration (ep05.mp3) against the envelope of the video's audio in 20 s windows and prints, for each
window, how many seconds later it plays in the video. Equal numbers mean one fixed shift; a jump marks an insertion.

Usage (workspace root):
  py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\locate_in_video.py VIDEO [window_start_seconds ...]
With no window starts it uses 20 points spread over the episode.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "ep05.mp3"
SR = 16000
ENV_HZ = 100            # envelope samples per second
WINDOW_S = 20.0
SEARCH_BEFORE_S = 5.0   # the video can only play the narration later, but allow a little slack
SEARCH_AFTER_S = 120.0


def decode(path):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    return np.frombuffer(subprocess.run(cmd, stdout=subprocess.PIPE, check=True).stdout, dtype=np.float32)


def envelope(x):
    n = SR // ENV_HZ
    frames = len(x) // n
    return np.sqrt((x[:frames * n].reshape(frames, n) ** 2).mean(axis=1))


def best_lag(a_win, b_seg):
    a = a_win - a_win.mean()
    b = b_seg - b_seg.mean()
    size = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    corr = np.fft.irfft(np.fft.rfft(b, size) * np.conj(np.fft.rfft(a, size)), size)[:len(b) - len(a) + 1]
    norm = np.sqrt(np.convolve(b * b, np.ones(len(a)), mode="valid")) * np.sqrt((a * a).sum()) + 1e-9
    score = corr / norm
    i = int(np.argmax(score))
    return i, float(score[i]), float(np.median(np.abs(score)))


def main():
    video = sys.argv[1]
    a = envelope(decode(AUDIO))
    b = envelope(decode(video))
    total = len(a) / ENV_HZ
    starts = [float(s) for s in sys.argv[2:]] or list(np.linspace(0, total - WINDOW_S, 20))
    win = int(WINDOW_S * ENV_HZ)
    print(f"narration {total:.2f} s, video audio {len(b) / ENV_HZ:.2f} s")
    print("narration time   plays in video at   shift      match   (match 1.0 = identical shape)")
    for s in starts:
        i0 = int(s * ENV_HZ)
        lo = max(0, i0 - int(SEARCH_BEFORE_S * ENV_HZ))
        hi = min(len(b), i0 + win + int(SEARCH_AFTER_S * ENV_HZ))
        lag, score, floor = best_lag(a[i0:i0 + win], b[lo:hi])
        at = (lo + lag) / ENV_HZ
        print(f"  {s:8.1f} s       {at:9.2f} s       {at - s:+7.2f} s   {score:5.2f}  (background {floor:.2f})")


if __name__ == "__main__":
    main()
