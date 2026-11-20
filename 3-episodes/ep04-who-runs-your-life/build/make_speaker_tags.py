"""Speaker name tags for the ep04 video (podcast screen only, never over slides).

Left:  'JAIN MONK' / 'Muni Shri Samatva Sagar Ji'
Right: flag + 'HOST' / 'Lina'
Both tags show at full, equal opacity whenever the podcast screen is up. There is no
active-speaker highlight: the still base frame can't show who is talking, so the tags
stay neutral. Tags never cover slides: the concat track renders fully transparent
frames outside the podcast windows (the gaps between SCENES).

Speaker runs from the script<->ASR alignment (make_ep04_assets.make_alignment) are
still exported for the record, same convention as ep03, but they no longer drive tags.

Outputs:
  build\\video-assets\\tags-none.png / tags-both.png   full-frame state strips
  build\\video-assets\\tags-concat.txt      ffconcat still-track over the whole episode
  build\\ep04-speaker-intervals.json + ep04-speaker-runs.txt  (same convention as ep03)

Run from the workspace root:  py -3.12 3-episodes\\ep04-who-runs-your-life\\build\\make_speaker_tags.py
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from make_ep04_assets import DURATION, SCENES, make_alignment
from make_voice_bars import PANEL_BOX

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
ASSETS = BUILD / "video-assets"

GOLD = (235, 193, 101)          # #EBC165, same gold as the voice-bar panel
NAVY = (20, 11, 34, 235)        # same fill as the voice-bar panel
WHITE = (255, 255, 255, 255)

ROLE_FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 19)
NAME_FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 32)
TRACKING = 3                    # px between role letters, for the spaced-caps look
PAD_X, PAD_Y, LINE_GAP = 26, 13, 6
ROLE_LINE, NAME_LINE = 24, 38
PILL_H = PAD_Y + ROLE_LINE + LINE_GAP + NAME_LINE + PAD_Y
CENTRE_Y = (PANEL_BOX[1] + PANEL_BOX[3]) // 2   # 836, same row as the voice-bar panel
MARGIN_X = 48


def make_flag():
    """Simplified US flag, drawn 4x then downscaled (stars read as dots at this size)."""
    W, H = 120, 80
    img = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    for i in range(13):
        c = (178, 34, 52, 255) if i % 2 == 0 else (255, 255, 255, 255)
        d.rectangle((0, round(i * H / 13), W, round((i + 1) * H / 13)), fill=c)
    canton_h = round(7 * H / 13)
    d.rectangle((0, 0, 48, canton_h), fill=(60, 59, 110, 255))
    for r in range(4):
        for c in range(5):
            d.ellipse((5 + c * 9, 4 + r * 10, 8 + c * 9, 7 + r * 10), fill=(255, 255, 255, 255))
    return img.resize((30, 20), Image.LANCZOS)


FLAG = make_flag()


def draw_pill(role, name, with_flag, width):
    img = Image.new("RGBA", (width, PILL_H))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, width - 1, PILL_H - 1), 20, fill=NAVY, outline=GOLD + (255,), width=2)
    x = PAD_X
    if with_flag:
        img.alpha_composite(FLAG, (x, PAD_Y + 2))
        x += 36
    for ch in role:
        d.text((x, PAD_Y), ch, font=ROLE_FONT, fill=GOLD + (255,))
        x += d.textlength(ch, font=ROLE_FONT) + TRACKING
    d.text((PAD_X, PAD_Y + ROLE_LINE + LINE_GAP), name, font=NAME_FONT, fill=WHITE)
    return img


def natural_width(role, name, with_flag):
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    role_w = sum(probe.textlength(c, font=ROLE_FONT) for c in role) + TRACKING * (len(role) - 1)
    if with_flag:
        role_w += 36
    name_w = probe.textlength(name, font=NAME_FONT)
    return int(PAD_X + max(role_w, name_w) + PAD_X)


PILL_W = max(natural_width("JAIN MONK", "Muni Shri Samatva Sagar Ji", False),
             natural_width("HOST", "Lina", True))
MUNI_PILL = draw_pill("JAIN MONK", "Muni Shri Samatva Sagar Ji", False, PILL_W)
LINA_PILL = draw_pill("HOST", "Lina", True, PILL_W)


def state_strip():
    img = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    y = CENTRE_Y - PILL_H // 2
    img.alpha_composite(MUNI_PILL, (MARGIN_X, y))
    img.alpha_composite(LINA_PILL, (1920 - MARGIN_X - PILL_W, y))
    return img


def speaker_runs():
    words, _ratio = make_alignment()
    runs = []
    for w in words:
        if runs and runs[-1]["speaker"] == w["speaker"] and w["start"] - runs[-1]["end"] <= 0.7:
            runs[-1]["end"] = w["end"]
            runs[-1]["words"] += 1
        else:
            runs.append({"start": w["start"], "end": w["end"], "speaker": w["speaker"], "words": 1})
    i = 1
    while i < len(runs) - 1:
        if runs[i]["end"] - runs[i]["start"] < 0.45 and runs[i - 1]["speaker"] == runs[i + 1]["speaker"]:
            runs[i - 1]["end"] = runs[i + 1]["end"]
            runs[i - 1]["words"] += runs[i]["words"] + runs[i + 1]["words"]
            del runs[i:i + 2]
        else:
            i += 1
    return runs


def podcast_windows():
    scenes = sorted(SCENES, key=lambda s: s[1])
    windows, prev = [], 0.0
    for _n, a, b in scenes:
        if a - prev > 0.3:
            windows.append((prev, a))
        prev = max(prev, b)
    if DURATION - prev > 0.3:
        windows.append((prev, DURATION))
    return windows


def build_entries(windows):
    """(state, start, end) covering [0, DURATION]; state = none|both."""
    entries = []
    cursor = 0.0
    for wa, wb in windows:
        if wa > cursor:
            entries.append(["none", cursor, wa])
        entries.append(["both", wa, wb])
        cursor = wb
    if cursor < DURATION:
        entries.append(["none", cursor, DURATION])
    out = []
    for st, a, b in entries:
        if b - a < 0.04:
            continue
        if out and out[-1][0] == st:
            out[-1][2] = b
        else:
            out.append([st, a, b])
    return out


def write_concat(entries):
    names = {"none": "tags-none.png", "both": "tags-both.png"}
    lines = ["ffconcat version 1.0"]
    for st, a, b in entries:
        lines.append(f"file '{(ASSETS / names[st]).as_posix()}'")
        lines.append(f"duration {b - a:.3f}")
    # concat demuxer quirk: repeat the last file so the final duration is honoured
    lines.append(f"file '{(ASSETS / names[entries[-1][0]]).as_posix()}'")
    (ASSETS / "tags-concat.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    Image.new("RGBA", (1920, 1080), (0, 0, 0, 0)).save(ASSETS / "tags-none.png")
    state_strip().save(ASSETS / "tags-both.png")

    runs = speaker_runs()
    windows = podcast_windows()
    entries = build_entries(windows)
    write_concat(entries)

    (BUILD / "ep04-speaker-intervals.json").write_text(
        json.dumps(runs, ensure_ascii=False, indent=2), encoding="utf-8")
    with (BUILD / "ep04-speaker-runs.txt").open("w", encoding="utf-8") as f:
        for r in runs:
            f.write(f"{r['start']:8.2f}-{r['end']:8.2f} {r['speaker']:8s} words={r['words']}\n")

    print(f"runs={len(runs)} windows={len(windows)} entries={len(entries)} pill={PILL_W}x{PILL_H}")
    for wa, wb in windows:
        print(f"tags {wa:8.1f}-{wb:8.1f}")


if __name__ == "__main__":
    main()
