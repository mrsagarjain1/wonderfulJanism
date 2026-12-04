"""Voice bars for the ep09 video (same style as ep03 and ep04's gold bars).

A row of rounded gold bars that grow up and down from a middle line with the voice, the
lowest pitches in the middle and the highest at both ends. This script writes only the
grayscale shape of the bars (white = bar) as a lossless 24 fps video; the render paints it gold
and lays it over the panel that make_ep09_assets.py draws.

Geometry on the 1920x1080 frame:
  podcast screen  PANEL_BOX / MASK_BOX      in the lane between the two mic stands, over the marble floor
  slide screens   SLIDE_PANEL_BOX / SMALL_MASK_BOX  a compact copy at the left end of the caption band, because the
                  ep05 slides carry text at the bottom centre where the ep04 panel position would cover it

Run from the workspace root:  py -3.12 3-episodes\\ep09-what-feeds-the-fire\\build\\make_voice_bars.py
"""
import subprocess
from pathlib import Path

import numpy as np

from ep09_align import AUDIO

BUILD = Path(__file__).resolve().parent
ASSETS = BUILD / "video-assets"
ASSETS.mkdir(parents=True, exist_ok=True)
# Must be the SAME audio the render uses (render_ep09.py): the bars are pre-rendered from it and are not re-timed.
OUTPUT = ASSETS / "voice-bars-mask.mkv"

FPS = 24                 # the video's frame rate, so the render does no frame-rate conversion
RATE = 16000
WINDOW = 1024            # 64 ms of sound per video frame
LEAD = 0.02              # look 20 ms ahead so the bars do not trail the voice
# Pitch range of the bars. All three voices are strong from about 170 Hz up; below that only
# Muniraj's voice has energy, so a lower start left the middle bars flat while the hosts spoke.
LOW_HZ = 170
HIGH_HZ = 5000

# ep09 studio picture ("Temple Corridor Podcast Conversation", 1671x941): a bald Muniraj on the left on a carved seat, Harry on
# the right in an armchair with a small side table beside it, a mic stand in front of each man, and the marble floor of a long
# temple corridor between them. The panel sits in the lane between the two mic-stand poles: left pole x 838-855, right pole
# x 1109-1126 over the whole lower half (measured on base-frame.png with 4-tools\_logs\ep09_poles.py), so the free lane is
# x 856-1108, 253 px wide, centred on x 982.5. ep07's 192 px panel (16 bars, pitch 9.5) fits with 30 px to spare on each
# side. It sits at y 836-908 over the floor (the panel is opaque, so the floor pattern does not show through), so the
# two-line captions (which start at about y=941) keep about 33 px of clear space under it.
PANEL_BOX = (887, 836, 1079, 908)    # x0, y0, x1, y1 of the gold-bordered panel (podcast screen)
MASK_BOX = (897, 844, 172, 56)       # x, y, width, height of the bar layer (2 * 14.75 + 9.5 * 15 = 172; centre y=872)
SLIDE_PANEL_BOX = (44, 972, 194, 1040)   # compact panel in the caption band (slide screens)
SMALL_MASK_BOX = (59, 986, 120, 39)      # the bar layer scaled to 70 percent
BAR_COUNT = 16
BAR_PITCH = 9.5
FIRST_BAR = 14.75                    # centre of the first bar inside the bar layer
BAR_RADIUS = 3.2                     # about 6 px wide bars with round ends; at rest each bar is a dot
BAR_MAX_HALF = 23.0                  # longest bar: 2 * (23.0 + 3.2) = 52 px
BAR_COLOR = "0xEBC165"               # the same gold as ep03 and ep04
HALF = BAR_COUNT // 2


def load_audio():
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(AUDIO),
           "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def analyse(samples, frame_count):
    """Loudness per frame (dB) and energy in HALF pitch bands per frame (dB)."""
    window = np.hanning(WINDOW).astype(np.float32)
    padded = np.concatenate([np.zeros(WINDOW, np.float32), samples, np.zeros(WINDOW, np.float32)])
    centres = np.round((np.arange(frame_count) / FPS + LEAD) * RATE).astype(np.int64) + WINDOW
    starts = centres - WINDOW // 2
    freqs = np.fft.rfftfreq(WINDOW, 1 / RATE)
    band_of_bin = np.digitize(freqs, np.geomspace(LOW_HZ, HIGH_HZ, HALF + 1)) - 1
    bands = np.zeros((frame_count, HALF), np.float64)
    loud = np.zeros(frame_count, np.float64)
    step = 3000
    for a in range(0, frame_count, step):
        idx = np.clip(starts[a:a + step, None] + np.arange(WINDOW)[None, :], 0, len(padded) - 1)
        chunk = padded[idx]
        loud[a:a + step] = np.sqrt(np.mean(chunk.astype(np.float64) ** 2, axis=1))
        power = np.abs(np.fft.rfft(chunk * window, axis=1)) ** 2
        for b in range(HALF):
            bands[a:a + step, b] = power[:, band_of_bin == b].mean(axis=1)
    return 20 * np.log10(loud + 1e-9), 10 * np.log10(bands + 1e-12)


def bar_lengths(loud_db, band_db):
    """Half-length of every bar for every frame, smoothed so the bars rise fast and settle softly."""
    peak = np.percentile(loud_db, 98)
    gate = np.clip((loud_db - (peak - 36)) / 22, 0, 1)            # 0 in silence, 1 in clear speech
    voiced = gate > 0.5
    low = np.percentile(band_db[voiced], 20, axis=0)
    high = np.percentile(band_db[voiced], 99, axis=0)
    pitch = np.clip((band_db - low) / (high - low), 0, 1)
    quiet, loudest = np.percentile(loud_db[voiced], [20, 99])
    volume = np.clip((loud_db - quiet) / (loudest - quiet), 0, 1)
    # Mostly overall loudness, partly pitch content: for every voice the bars stay a hill, not a comb.
    target = (0.6 * volume[:, None] + 0.4 * pitch) * np.sqrt(gate)[:, None]
    target = target ** 0.85

    # The ep04 smoothing was tuned at 30 fps (rate 0.6 up, 0.16 down per frame); keep the same time constants at 24 fps.
    up = 1 - (1 - 0.6) ** (30 / FPS)
    down = 1 - (1 - 0.16) ** (30 / FPS)
    level = np.zeros_like(target)
    current = np.zeros(HALF)
    for i in range(len(target)):
        rate = np.where(target[i] > current, up, down)              # about 50 ms up, 200 ms down
        current = current + (target[i] - current) * rate
        level[i] = current
    padded = np.pad(level, ((0, 0), (2, 2)), mode="edge")
    level = (padded[:, :-4] + 2 * padded[:, 1:-3] + 3 * padded[:, 2:-2] + 2 * padded[:, 3:-1] + padded[:, 4:]) / 9

    k = np.arange(HALF)
    profile = 0.38 + 0.62 * np.exp(-0.5 * (k / (0.5 * HALF)) ** 2)  # taller in the middle
    half = level * profile[None, :] * BAR_MAX_HALF
    # Left side runs from the highest band at the edge to the lowest in the middle; the right mirrors it.
    return np.concatenate([half[:, ::-1], half], axis=1), gate, voiced


def draw_frames(lengths):
    """Bar shapes (0-255) for a block of frames: lengths is (frames, BAR_COUNT) half-lengths in px."""
    width, height = MASK_BOX[2], MASK_BOX[3]
    px = np.arange(width, dtype=np.float32) + 0.5
    centres = FIRST_BAR + BAR_PITCH * np.arange(BAR_COUNT, dtype=np.float32)
    column_bar = np.clip(np.round((px - FIRST_BAR) / BAR_PITCH).astype(int), 0, BAR_COUNT - 1)
    dx2 = (px - centres[column_bar]) ** 2
    dy = np.abs(np.arange(height, dtype=np.float32) + 0.5 - height / 2)
    seg = lengths[:, column_bar].astype(np.float32)                           # (n, width)
    over = np.maximum(0, dy[None, :, None] - seg[:, None, :])                 # (n, height, width)
    dist = np.sqrt(dx2[None, None, :] + over * over)
    alpha = np.clip(BAR_RADIUS + 0.5 - dist, 0, 1)                             # soft 1 px edge
    return (alpha * 255 + 0.5).astype(np.uint8)


def write_mask_video(lengths):
    width, height = MASK_BOX[2], MASK_BOX[3]
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-",
           "-c:v", "ffv1", "-level", "3", "-g", "1", "-pix_fmt", "gray", str(OUTPUT)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    step = 300
    for a in range(0, len(lengths), step):
        proc.stdin.write(draw_frames(lengths[a:a + step]).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("ffmpeg failed while writing the voice-bar video")


def main():
    samples = load_audio()
    duration = len(samples) / RATE
    frame_count = int(np.ceil(duration * FPS))
    loud_db, band_db = analyse(samples, frame_count)
    lengths, gate, voiced = bar_lengths(loud_db, band_db)
    write_mask_video(lengths)
    middle = lengths[:, HALF - 4:HALF + 4]
    print(f"duration={duration:.3f} frames={frame_count} speech_frames={voiced.mean():.1%}")
    print(f"middle bars in speech: median {np.median(middle[voiced]) / BAR_MAX_HALF:.0%} of full, "
          f"95th percentile {np.percentile(middle[voiced], 95) / BAR_MAX_HALF:.0%}")
    print(f"bars at rest in silence: {(lengths[gate == 0].max(axis=1) < 0.5).mean():.1%} of silent frames")
    print(OUTPUT, OUTPUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
