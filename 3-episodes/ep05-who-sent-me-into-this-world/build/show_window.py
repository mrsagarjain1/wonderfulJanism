# -*- coding: utf-8 -*-
"""Print the Whisper words and the aligned script words between two times, to see how the alignment placed them.

Usage (workspace root): py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\show_window.py 890 898
         py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\show_window.py interp
The second form lists every script word whose time was interpolated (Whisper did not hear it).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ep05_align import make_alignment  # noqa: E402


def main():
    result = make_alignment()
    if sys.argv[1] == "interp":
        for it in result["items"]:
            if it["kind"] == "interp":
                print(f"  {it['start']:8.2f} {it['end']:8.2f}  {it['speaker']:8s} line {it['line']:3d}  {it['text']}")
        return
    a, b = float(sys.argv[1]), float(sys.argv[2])
    print(f"-- Whisper words {a:.1f}-{b:.1f} s")
    for w in result["asr"]:
        if a <= w["start"] <= b:
            print(f"  {w['start']:8.2f} {w['end']:8.2f}  {w['text']}")
    print(f"-- aligned script words {a:.1f}-{b:.1f} s")
    for it in result["items"]:
        if a <= it["start"] <= b:
            print(f"  {it['start']:8.2f} {it['end']:8.2f}  {it['kind']:8s} {it['speaker']:8s} line {it['line']:3d}  {it['text']}")


if __name__ == "__main__":
    main()
