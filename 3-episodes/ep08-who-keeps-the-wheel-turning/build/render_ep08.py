"""Render the ep08 video: podcast frame + gold voice bars + name tags + topic slides + XL captions.

Graph (built here): base frame -> bottom gradient and voice-bar panel -> name tags -> gold bars (these three are the
podcast screen) -> slide overlays (0.3 s dissolves, covering the podcast screen) -> compact gold bars in the caption
band while a slide is up -> burned-in XL captions. Audio is ep08.mp3. 24 fps, so the join with the 24 fps intro and
outro needs no frame-rate conversion.

Each slide input is limited to its own scene (-t) and shifted to its start time (setpts), so a slide PNG is only
decoded and faded while it is on screen (looping every slide for the whole video made the ep04 render take 3.7 h).
When the next slide starts as this one ends, this one is held under it for the 0.3 s dissolve, so the two blend into each
other instead of dipping through the podcast screen.

  py -3.12 3-episodes\\ep08-who-keeps-the-wheel-turning\\build\\render_ep08.py            full video
  py -3.12 3-episodes\\ep08-who-keeps-the-wheel-turning\\build\\render_ep08.py --preview  first 75 s
"""
import json
import subprocess
import sys
from pathlib import Path

from make_voice_bars import BAR_COLOR, MASK_BOX, SMALL_MASK_BOX

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
ASSETS = BUILD / "video-assets"
AUDIO = Path(r"C:\Users\user\Documents\philosphy\podcast\rahasya-eng\ep08\ep08.mp3")
BASE = BUILD / "base-frame.png"
BARS = ASSETS / "voice-bars-mask.mkv"
PANEL = ASSETS / "lower-overlay.png"
TAGS = ASSETS / "tags.png"
CONFIG = json.loads((ASSETS / "ep08-render-config.json").read_text(encoding="utf-8"))
DURATION = CONFIG["duration"]
SCENES = CONFIG["scenes"]

PREVIEW = "--preview" in sys.argv
WINDOW = 75.0
FADE = 0.3
FPS = 24
TOUCH = 0.05             # scenes whose gap is under this are treated as touching

OUTPUT = ROOT / ("ep08-inner-science-video-preview.mp4" if PREVIEW else "ep08-inner-science-video.mp4")


def main():
    end = min(WINDOW, DURATION) if PREVIEW else DURATION
    touching = [i + 1 < len(SCENES) and abs(SCENES[i + 1][1] - SCENES[i][2]) <= TOUCH for i in range(len(SCENES))]
    scenes = []
    for i, (n, a, b) in enumerate(SCENES):
        if a >= end:
            continue
        scenes.append((n, a, min(b, end), touching[i] and b < end))

    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-stats", "-y",
           "-i", str(AUDIO), "-loop", "1", "-framerate", str(FPS), "-i", str(BASE),
           "-i", str(BARS), "-loop", "1", "-framerate", str(FPS), "-i", str(PANEL),
           "-loop", "1", "-framerate", str(FPS), "-i", str(TAGS)]
    for n, a, b, hold in scenes:
        length = (b - a) + (FADE if hold else 0.0)
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{length:.3f}",
                "-i", str(ASSETS / f"slide-{n:02d}-layout.png")]

    bx, by, bw, bh = MASK_BOX
    sx, sy, sw, sh = SMALL_MASK_BOX
    graph = [
        f"[1:v]fps={FPS},format=rgba[base]",
        f"color=c={BAR_COLOR}:s={bw}x{bh}:r={FPS},format=rgba[gold]",
        f"[2:v]fps={FPS},format=gray[barshape]",
        "[gold][barshape]alphamerge[bars0]",
        "[bars0]split=2[bars][barsx]",
        f"[barsx]scale={sw}:{sh}:flags=bicubic[barsmall]",
        f"[3:v]fps={FPS},format=rgba[panel]",
        f"[4:v]fps={FPS},format=rgba[tags]",
        "[base][panel]overlay=0:0:format=auto[p1]",
        "[p1][tags]overlay=0:0:format=auto[p2]",
        f"[p2][bars]overlay={bx}:{by}:format=auto[p3]",
    ]
    current = "p3"
    windows = []                    # stretches where a slide is fully up (for the compact bars)
    for idx, (n, a, b, hold) in enumerate(scenes):
        src = f"s{idx}"
        length = (b - a) + (FADE if hold else 0.0)
        chain = f"[{5 + idx}:v]fps={FPS},format=rgba"
        if a > 0.05:
            chain += f",fade=t=in:st=0:d={FADE}:alpha=1"
        if not hold and b < DURATION - 0.05:
            chain += f",fade=t=out:st={b - a - FADE:.3f}:d={FADE}:alpha=1"
        chain += f",setpts=PTS+{a:.3f}/TB[{src}]"
        graph.append(chain)
        graph.append(f"[{current}][{src}]overlay=0:0:eof_action=pass:enable='between(t,{a:.3f},{a + length:.3f})':format=auto[c{idx}]")
        current = f"c{idx}"
        if windows and a - windows[-1][1] <= TOUCH:
            windows[-1][1] = b
        else:
            windows.append([a, b])
    enable = "+".join(f"between(t,{wa + FADE:.3f},{wb - FADE:.3f})" for wa, wb in windows if wb - wa > 2 * FADE + 0.2) or "0"
    graph.append(f"[{current}][barsmall]overlay={sx}:{sy}:format=auto:enable='{enable}'[withsmall]")
    subtitle_path = str(ASSETS / "ep08-captions.ass").replace("\\", "/").replace(":", r"\:")
    graph.append(f"[withsmall]subtitles='{subtitle_path}'[subbed]")
    if PREVIEW:
        graph.append("[subbed]format=yuv420p[outv]")
    else:
        graph.append(f"[subbed]fade=t=out:st={DURATION - 1.4:.3f}:d=1.4,format=yuv420p[outv]")

    graph_path = ASSETS / "ep08-filtergraph.txt"
    graph_path.write_text(";\n".join(graph) + "\n", encoding="utf-8")

    cmd += ["-/filter_complex", str(graph_path),
            "-map", "[outv]", "-map", "0:a", "-map_chapters", "-1",
            "-metadata", "title=Who Keeps the Wheel Turning? | Inner Science Episode 8",
            "-t", f"{end:.3f}", "-r", str(FPS),
            "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "19",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(OUTPUT)]
    print(" ".join(cmd), flush=True)
    if "--dry" in sys.argv:           # write the filter graph and stop (to read it before a long render)
        print("dry run: graph written to", graph_path)
        return
    subprocess.run(cmd, check=True)
    print(OUTPUT, OUTPUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
