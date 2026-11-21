"""Join the anime intro, the ep05 video and the anime outro into ep05-final.mp4 (same shape as ep04-final.mp4).

intro.mp4 and outro.mp4 are the 30 s and 10 s clips in the podcast folder (1920x1080, 24 fps, stereo AAC). The main
video is the 24 fps render of render_ep05.py, so no frame-rate conversion happens. Its audio is mono and goes to
both channels at -3 dB each (the standard up-mix, same as ep04-final). Loudness is measured on the stereo file, where
two equal channels add 3 dB: copying the mono at full level made the main part -14.8 LUFS, 2.7 LU above the intro
(-17.5) and 5 LU above the outro (-20.0). At -3 dB it measures about -17.8 LUFS, level with the intro, so nothing
else is normalised (check with build\\part_loudness.py).
One NVENC encode of the three together.

Run from the workspace root:  py -3.12 3-episodes\\ep05-who-sent-me-into-this-world\\build\\join_final.py
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PODCAST = Path(r"C:\Users\user\Documents\philosphy\podcast\rahasya-eng\ep05")
INTRO = PODCAST / "intro.mp4"
OUTRO = PODCAST / "outro.mp4"
MAIN = ROOT / "ep05-inner-science-video.mp4"
OUTPUT = PODCAST / "ep05-final.mp4"
FPS = 24


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         check=True, capture_output=True, text=True).stdout.strip()
    return float(out)


def main():
    video = [f"[{i}:v]fps={FPS},scale=1920:1080:flags=lanczos,setsar=1,format=yuv420p[v{i}]" for i in range(3)]
    audio = [
        "[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a0]",
        "[1:a]aresample=48000,pan=stereo|c0=0.7071*c0|c1=0.7071*c0,aformat=sample_fmts=fltp[a1]",
        "[2:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a2]",
    ]
    graph = video + audio + ["[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[outv][outa]"]
    graph_path = ROOT / "build" / "video-assets" / "ep05-join-graph.txt"
    graph_path.write_text(";\n".join(graph) + "\n", encoding="utf-8")
    expected = duration(INTRO) + duration(MAIN) + duration(OUTRO)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-stats", "-y",
           "-i", str(INTRO), "-i", str(MAIN), "-i", str(OUTRO),
           "-/filter_complex", str(graph_path), "-map", "[outv]", "-map", "[outa]", "-map_chapters", "-1",
           "-metadata", "title=Who Sent Me Into This World? | Inner Science Episode 5",
           "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "19", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(OUTPUT)]
    print(" ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)
    got = duration(OUTPUT)
    print(f"expected {expected:.3f} s, got {got:.3f} s, {OUTPUT.stat().st_size} bytes")
    if abs(got - expected) > 0.5:
        raise SystemExit("final length differs from intro + main + outro")


if __name__ == "__main__":
    main()
