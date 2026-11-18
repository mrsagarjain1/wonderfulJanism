import argparse
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
ASSETS = BUILD / "video-assets"
AUDIO = BUILD / "ep03-audio-v2.wav"   # make_audio_v2.py: ep03.mp3 with the two babble stretches cut out
CONFIG = json.loads((ASSETS / "ep03-render-config.json").read_text(encoding="utf-8"))
# New look (no speaker glow, outlined captions, voice bars). The first render, ep03-inner-science-video.mp4, is kept.
FINAL = ROOT / "ep03-inner-science-video-v2.mp4"
PREVIEW = BUILD / "preview-ep03-v2-75s.mp4"
# From 0:28: the end of the opening slides, then Muniraj and Lina taking turns on the interview frame.
PREVIEW_START = 28.0
PREVIEW_SECONDS = 75.0


def build_command(output: Path, preview_start=None, preview_seconds=None):
    duration = float(CONFIG["duration"])
    cmd = [
        "ffmpeg", "-hide_banner", "-y", "-filter_complex_threads", "2",
        "-i", str(AUDIO),
        "-loop", "1", "-framerate", "30", "-i", str(ASSETS / "interview-frame.png"),
        "-i", str(ASSETS / "voice-bars-mask.mkv"),
        "-i", str(ASSETS / "slides-track-and-mask.mkv"),
    ]
    graph = (ASSETS / "ep03-filtergraph.txt").read_text(encoding="utf-8")
    cmd += ["-filter_complex", graph, "-map", "[outv]", "-map", "0:a:0"]
    if preview_seconds is not None:
        # Output-side seek: the graph still runs from 0:00, so captions and slides keep their times.
        cmd += ["-ss", f"{preview_start:.3f}", "-t", f"{preview_seconds:.3f}"]
    else:
        cmd += ["-t", f"{duration:.3f}"]
    cmd += ["-af", f"afade=t=in:st=0:d=0.7,afade=t=out:st={duration-1.3:.3f}:d=1.2"]
    if preview_seconds is not None:
        cmd += ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "20", "-b:v", "0"]
    else:
        cmd += ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "0"]
    cmd += ["-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-metadata", "title=Who Decides Your Future? | Inner Science Episode 3", "-movflags", "+faststart", str(output)]
    return cmd


if __name__ == "__main__":
    # Refresh the still composition after the visual assets are generated.
    prepare = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(BUILD / "interview-base-lina-80.png"),
        "-i", str(ASSETS / "lower-thirds.png"),
        "-filter_complex", "[0:v]scale=1920:1080:flags=lanczos,setsar=1[bg];[bg][1:v]overlay=0:0:format=auto[out]",
        "-map", "[out]", "-frames:v", "1", str(ASSETS / "interview-frame.png"),
    ]
    subprocess.run(prepare, check=True)
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    output = PREVIEW if args.preview else FINAL
    if args.preview:
        cmd = build_command(output, PREVIEW_START, PREVIEW_SECONDS)
    else:
        cmd = build_command(output)
    print("Starting", "preview" if args.preview else "final render", "->", output)
    subprocess.run(cmd, check=True)
    print("Finished", output, "bytes", output.stat().st_size)
