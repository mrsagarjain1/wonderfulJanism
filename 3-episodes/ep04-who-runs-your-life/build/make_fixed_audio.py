"""Cut the runaway-babble clip out of ep04.mp3 and write ep04-fixed.mp3 (see cut_config.py).

Both cut points are inside near-digital silence, so the join is click-free and keeps about 0.26 s
of natural pause. Chapters are dropped: the one chapter spanned the old length and turned into a
stray text track in the mp4.

Run from the workspace root:  py -3.12 3-episodes\\ep04-who-runs-your-life\\build\\make_fixed_audio.py
"""
import subprocess
from pathlib import Path

from cut_config import CUT_END, CUT_LEN, CUT_START

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "ep04.mp3"
DST = ROOT / "ep04-fixed.mp3"


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         check=True, capture_output=True, text=True).stdout.strip()
    return float(out)


def main():
    graph = (f"[0:a]atrim=0:{CUT_START:.3f},asetpts=PTS-STARTPTS[a];"
             f"[0:a]atrim=start={CUT_END:.3f},asetpts=PTS-STARTPTS[b];"
             "[a][b]concat=n=2:v=0:a=1[out]")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(SRC),
                    "-filter_complex", graph, "-map", "[out]", "-map_chapters", "-1",
                    "-c:a", "libmp3lame", "-b:a", "192k", str(DST)], check=True)
    src_len, dst_len = duration(SRC), duration(DST)
    print(f"original {src_len:.3f} s, fixed {dst_len:.3f} s, removed {src_len - dst_len:.3f} s "
          f"(expected {CUT_LEN:.3f} s)")
    if abs((src_len - dst_len) - CUT_LEN) > 0.1:
        raise SystemExit("fixed audio length is not original minus the cut: check the cut points")


if __name__ == "__main__":
    main()
