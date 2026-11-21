# -*- coding: utf-8 -*-
"""Integrated loudness (LUFS) of the intro, the main part and the outro inside a finished episode video.

Usage: py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\part_loudness.py VIDEO [INTRO_S] [OUTRO_S]
INTRO_S and OUTRO_S default to 30 and 10 (the length of intro.mp4 and outro.mp4). A 1 s margin is left at each join.
"""
import re
import subprocess
import sys


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         check=True, capture_output=True, text=True).stdout.strip()
    return float(out)


def lufs(path, start, length):
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", path,
           "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"]
    text = subprocess.run(cmd, capture_output=True, text=True).stderr
    m = re.search(r"Integrated loudness:\s+I:\s+(-?[\d.]+) LUFS[\s\S]*?Peak:\s+(-?[\d.]+) dBFS", text)
    return (float(m.group(1)), float(m.group(2))) if m else (float("nan"), float("nan"))


def main():
    video = sys.argv[1]
    intro = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
    outro = float(sys.argv[3]) if len(sys.argv) > 3 else 10.0
    total = duration(video)
    parts = [("intro", 0.0, intro - 1.0),
             ("main", intro + 1.0, total - outro - intro - 2.0),
             ("outro", total - outro + 1.0, outro - 1.0)]
    print(f"{video}  ({total:.1f} s)")
    for name, start, length in parts:
        i, peak = lufs(video, start, length)
        print(f"  {name:6s} {start:8.1f} s + {length:7.1f} s   {i:6.1f} LUFS   true peak {peak:5.1f} dBFS")


if __name__ == "__main__":
    main()
