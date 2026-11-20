"""Render the ep04 video: podcast frame + gold voice bars + topic slides + XL captions.

Graph (built here): base frame -> slide overlays (0.3 s dissolves) -> panel overlay ->
speaker tags -> gold bars -> burned-in XL captions. Audio is ep04-fixed.mp3
(ep04.mp3 with the runaway-babble clip removed, see cut_config.py).
The speaker-tag track (video-assets\\tags-concat.txt) is built by make_speaker_tags.py.
The bars (voice-bars-mask.mkv) are rendered from the same ep04-fixed.mp3 by make_voice_bars.py.

Each slide input is limited to its own scene (-t) and shifted to its start time (setpts), so a
slide PNG is only decoded and faded while it is on screen. Looping all 23 slides for the whole
34 minutes made a render take about 3.7 h.

  py -3.12 3-episodes\\ep04-who-runs-your-life\\build\\render_ep04.py            full video
  py -3.12 3-episodes\\ep04-who-runs-your-life\\build\\render_ep04.py --preview  first 75 s
"""
import json
import subprocess
import sys
from pathlib import Path

from make_voice_bars import BAR_COLOR, MASK_BOX


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
ASSETS = BUILD / "video-assets"
AUDIO = ROOT / "ep04-fixed.mp3"
BASE = BUILD / "base-frame.png"
BARS = ASSETS / "voice-bars-mask.mkv"
PANEL = ASSETS / "lower-overlay.png"
CONFIG = json.loads((ASSETS / "ep04-render-config.json").read_text(encoding="utf-8"))
DURATION = CONFIG["duration"]
SCENES = CONFIG["scenes"]

PREVIEW = "--preview" in sys.argv
WINDOW = 75.0
FADE = 0.3

OUTPUT = ROOT / ("ep04-inner-science-video-preview.mp4" if PREVIEW else "ep04-inner-science-video.mp4")


def main():
    end = min(WINDOW, DURATION) if PREVIEW else DURATION
    scenes = [(n, a, b) for n, a, b in SCENES if a < end]
    scenes = [(n, a, min(b, end)) for n, a, b in scenes]

    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-stats", "-y",
           "-i", str(AUDIO), "-loop", "1", "-framerate", "30", "-i", str(BASE),
           "-i", str(BARS), "-loop", "1", "-framerate", "30", "-i", str(PANEL),
           "-f", "concat", "-safe", "0", "-i", str(ASSETS / "tags-concat.txt")]
    for n, a, b in scenes:
        cmd += ["-loop", "1", "-framerate", "30", "-t", f"{b - a:.3f}",
                "-i", str(ASSETS / f"slide-{n:02d}-layout.png")]

    bx, by, bw, bh = MASK_BOX
    graph = [
        "[1:v]fps=30,format=rgba[base]",
        f"color=c={BAR_COLOR}:s={bw}x{bh}:r=30,format=rgba[gold]",
        "[2:v]fps=30,format=gray[barshape]",
        "[gold][barshape]alphamerge[bars]",
        "[3:v]fps=30,format=rgba[panel]",
        "[4:v]fps=30,format=rgba[tags]",
    ]
    current = "base"
    for idx, (n, a, b) in enumerate(scenes):
        src = f"s{idx}"
        graph.append(
            f"[{5 + idx}:v]fps=30,format=rgba,"
            f"fade=t=in:st=0:d={FADE}:alpha=1,"
            f"fade=t=out:st={b - a - FADE:.3f}:d={FADE}:alpha=1,"
            f"setpts=PTS+{a:.3f}/TB[{src}]"
        )
        graph.append(f"[{current}][{src}]overlay=0:0:eof_action=pass:enable='between(t,{a:.3f},{b:.3f})':format=auto[c{idx}]")
        current = f"c{idx}"
    graph.append(f"[{current}][panel]overlay=0:0:format=auto[withpanel]")
    graph.append("[withpanel][tags]overlay=0:0:format=auto[withtags]")
    graph.append(f"[withtags][bars]overlay={bx}:{by}:format=auto[withbars]")
    subtitle_path = str(ASSETS / "ep04-captions.ass").replace("\\", "/").replace(":", r"\:")
    graph.append(f"[withbars]subtitles='{subtitle_path}'[subbed]")
    if PREVIEW:
        graph.append(f"[subbed]format=yuv420p[outv]")
    else:
        graph.append(f"[subbed]fade=t=out:st={DURATION - 1.4:.3f}:d=1.4,format=yuv420p[outv]")

    graph_path = ASSETS / "ep04-filtergraph.txt"
    graph_path.write_text(";\n".join(graph) + "\n", encoding="utf-8")

    cmd += ["-/filter_complex", str(graph_path),
            "-map", "[outv]", "-map", "0:a", "-map_chapters", "-1",
            "-metadata", "title=Who Runs Your Life? | Inner Science Episode 4",
            "-t", f"{end:.3f}",
            "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "19",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(OUTPUT)]
    print(" ".join(cmd))
    subprocess.run(cmd, check=True)
    print(OUTPUT, OUTPUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
