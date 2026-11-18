import argparse
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
ASSETS = BUILD / "video-assets"
AUDIO = Path(r"C:\Users\user\Documents\philosphy\podcast\rahasya-eng\ep03\ep03.mp3")
CONFIG = json.loads((ASSETS / "ep03-render-config.json").read_text(encoding="utf-8"))
FRAME = ASSETS / "interview-frame.png"
FRAME_COUNT = round(float(CONFIG["duration"]) * 30)


def prepare_frame():
    graph = "[0:v]scale=1920:1080:flags=lanczos,setsar=1[bg];[bg][1:v]overlay=0:0:format=auto[out]"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(BUILD / "interview-base-lina-80.png"),
        "-i", str(ASSETS / "lower-thirds.png"),
        "-filter_complex", graph, "-map", "[out]", "-frames:v", "1", str(FRAME)
    ], check=True)


def render(seconds=None):
    prepare_frame()
    duration = min(float(CONFIG["duration"]), seconds) if seconds else float(CONFIG["duration"])
    frames = round(duration * 30)
    cmd = ["ffmpeg", "-hide_banner", "-y", "-filter_complex_threads", "2", "-i", str(AUDIO)]
    cmd += ["-loop", "1", "-framerate", "30", "-i", str(FRAME)]
    cmd += ["-loop", "1", "-framerate", "30", "-i", str(ASSETS / "halo-muni.png")]
    cmd += ["-loop", "1", "-framerate", "30", "-i", str(ASSETS / "halo-lina.png")]
    for mask in [ASSETS / "muniraj-glow-mask.gray", ASSETS / "lina-glow-mask.gray"]:
        cmd += ["-f", "rawvideo", "-pixel_format", "gray", "-video_size", "1x1", "-framerate", "30", "-i", str(mask)]
    graph = ";\n".join([
        "[1:v]fps=30,format=rgba[base]",
        "[0:a]lowpass=f=350,volume=5,showwaves=s=620x146:mode=p2p:scale=sqrt:rate=30:colors=0xD8B6FF,format=rgba,colorkey=0x000000:0.04:0.02[wave]",
        "[base][wave]overlay=650:727:format=auto[wavebase]",
        "[2:v]format=rgba,split=2[muni_rgb0][muni_a0]",
        "[muni_rgb0]format=rgb24[muni_rgb]",
        "[muni_a0]alphaextract[muni_alpha]",
        "[4:v]scale=520:600:flags=neighbor,format=gray[muni_mask]",
        "[muni_alpha][muni_mask]blend=all_mode=multiply[muni_dynamic_alpha]",
        "[muni_rgb][muni_dynamic_alpha]alphamerge[muni_glow]",
        "[wavebase][muni_glow]overlay=70:0:format=auto[with_muni]",
        "[3:v]format=rgba,split=2[lina_rgb0][lina_a0]",
        "[lina_rgb0]format=rgb24[lina_rgb]",
        "[lina_a0]alphaextract[lina_alpha]",
        "[5:v]scale=520:600:flags=neighbor,format=gray[lina_mask]",
        "[lina_alpha][lina_mask]blend=all_mode=multiply[lina_dynamic_alpha]",
        "[lina_rgb][lina_dynamic_alpha]alphamerge[lina_glow]",
        "[with_muni][lina_glow]overlay=1320:145:format=auto[with_lina]",
        "[with_lina]format=yuv420p[outv]",
    ])
    output = BUILD / ("interview-base-preview.mp4" if seconds else "interview-base.mp4")
    cmd += ["-filter_complex", graph, "-map", "[outv]", "-frames:v", str(frames), "-an"]
    cmd += ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "20", "-b:v", "0", "-g", "60", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)]
    print("Rendering", output)
    subprocess.run(cmd, check=True)
    print("Finished", output, "bytes", output.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview-seconds", type=float)
    args = parser.parse_args()
    render(args.preview_seconds)
