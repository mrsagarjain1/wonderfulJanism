# -*- coding: utf-8 -*-
"""Print where the voice is on in ep05.mp3: one character per 20 ms ('#' voice, '.' silence), 25 per line (0.5 s).

Usage (workspace root): py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\speech_map.py 896 898.5
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ep05_align import HOP, speech_frames   # noqa: E402


def main():
    a, b = float(sys.argv[1]), float(sys.argv[2])
    voice = speech_frames()
    per_line = int(round(0.5 / HOP))
    i = int(round(a / HOP))
    end = int(round(b / HOP))
    print("seconds   one character = 20 ms")
    while i < end:
        row = "".join("#" if voice[j] else "." for j in range(i, min(i + per_line, end, len(voice))))
        print(f"{i * HOP:8.2f}  {row}")
        i += per_line


if __name__ == "__main__":
    main()
