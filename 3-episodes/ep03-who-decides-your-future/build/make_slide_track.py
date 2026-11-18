import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
ASSETS = BUILD / "video-assets"
CONFIG = json.loads((ASSETS / "ep03-render-config.json").read_text(encoding="utf-8"))
FPS = 30
OUTDIR = ASSETS / "slide-track-parts"
OUTDIR.mkdir(parents=True, exist_ok=True)


def run(args):
    subprocess.run(args, check=True)


def make_part(index, start_frame, end_frame, slide_no=None):
    count = end_frame - start_frame
    if count <= 0:
        return None
    duration = count / FPS
    output = OUTDIR / f"part-{index:03d}.mkv"
    if slide_no is None:
        source_video = f"color=c=black:s=1920x1080:r={FPS}:d={duration:.6f}"
        source_mask = source_video
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-filter_complex_threads", "2",
               "-f", "lavfi", "-i", source_video, "-f", "lavfi", "-i", source_mask]
        filters = [
            f"[0:v]fps={FPS},trim=end_frame={count},setpts=PTS-STARTPTS,format=yuv420p[v]",
            f"[1:v]fps={FPS},trim=end_frame={count},setpts=PTS-STARTPTS,format=gray[m]",
        ]
    else:
        source = ASSETS / f"slide-{slide_no:02d}-layout.png"
        mask_source = f"color=c=white:s=1920x1080:r={FPS}:d={duration:.6f}"
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-filter_complex_threads", "2",
               "-loop", "1", "-framerate", str(FPS), "-i", str(source), "-f", "lavfi", "-i", mask_source]
        fade_out = max(0.0, duration - 0.35)
        filters = [
            f"[0:v]scale=1920:1080:flags=lanczos,setsar=1,fps={FPS},trim=end_frame={count},setpts=PTS-STARTPTS,format=yuv420p[v]",
            f"[1:v]fps={FPS},format=gray,fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out:.6f}:d=0.35,trim=end_frame={count},setpts=PTS-STARTPTS[m]",
        ]
    cmd += ["-filter_complex", ";".join(filters), "-map", "[v]", "-map", "[m]", "-frames:v", str(count),
            "-c:v:0", "h264_nvenc", "-preset:v:0", "p4", "-rc:v:0", "vbr", "-cq:v:0", "20", "-b:v:0", "0",
            "-pix_fmt:v:0", "yuv420p", "-g:v:0", "60",
            "-c:v:1", "libx264", "-preset:v:1", "ultrafast", "-crf:v:1", "0", "-pix_fmt:v:1", "gray", "-g:v:1", "60",
            "-r", str(FPS), str(output)]
    run(cmd)
    return output


def main():
    scenes = [(int(n), float(a), float(b)) for n, a, b in CONFIG["scenes"]]
    frames_total = round(float(CONFIG["duration"]) * FPS)
    cursor = 0
    parts = []
    idx = 0
    for slide, start, end in scenes:
        start_frame, end_frame = round(start * FPS), round(end * FPS)
        if start_frame < cursor:
            raise ValueError(f"Overlapping slide intervals around frame {start_frame}")
        if start_frame > cursor:
            parts.append(make_part(idx, cursor, start_frame, None))
            idx += 1
        parts.append(make_part(idx, start_frame, end_frame, slide))
        idx += 1
        cursor = end_frame
    if cursor < frames_total:
        parts.append(make_part(idx, cursor, frames_total, None))
    list_path = ASSETS / "slide-track-concat.txt"
    list_path.write_text("\n".join("file '" + p.as_posix().replace("'", "'\\''") + "'" for p in parts if p), encoding="utf-8")
    target = ASSETS / "slides-track-and-mask.mkv"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path), "-map", "0:v:0", "-map", "0:v:1", "-c", "copy", str(target)])
    print(target, target.stat().st_size, "parts", len(parts), "frames", frames_total)


if __name__ == "__main__":
    main()
