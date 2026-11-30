"""Name tags for the ep08 video (podcast screen only; the slide screens cover them).

Two pills at the lower corners, raised above YouTube's time bar (user: names bottom-left and bottom-right):
  Muniraj (bottom-left)   'JAIN MONK' / 'Muni Shri Samatva Sagar Ji'
  Harry   (bottom-right)  US flag + 'HOST' / 'Harry'
Same pill style as ep04 (dark navy, gold border, spaced gold role line, white name). Both tags are always
shown at full opacity: the still base frame cannot show who is talking, so the tags stay neutral.

Writes build\\video-assets\\tags.png (full-frame, transparent). The render lays it over the base frame.

Run from the workspace root:  py -3.12 3-episodes\\ep08-who-keeps-the-wheel-turning\\build\\make_speaker_tags.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BUILD = Path(__file__).resolve().parent
ASSETS = BUILD / "video-assets"
ASSETS.mkdir(parents=True, exist_ok=True)

GOLD = (235, 193, 101)          # #EBC165, same gold as the voice-bar panel
NAVY = (20, 11, 34, 235)        # same fill as the voice-bar panel
WHITE = (255, 255, 255, 255)

ROLE_FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 19)
NAME_FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 32)
TRACKING = 3                    # px between role letters, for the spaced-caps look
PAD_X, PAD_Y, LINE_GAP = 26, 13, 6
ROLE_LINE, NAME_LINE = 24, 38
PILL_H = PAD_Y + ROLE_LINE + LINE_GAP + NAME_LINE + PAD_Y
# Raised for ep08: the pills used to sit at y=980 (bottom edge 1074), where YouTube's time bar and control row hide them
# (user: "host and jain monk name visible on yt it got hidden by time bar"). Now the bottom edge is 140 px (13 percent)
# above the frame's bottom: the bar covers the bottom 10 percent of a 480 px tall player and 13 percent of a 360 px one.
BOTTOM_Y = 846                  # top of the pills; they end at y=940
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


TAGS = [  # (role, name, flag): Muniraj on the left of the picture, Harry on the right
    ("JAIN MONK", "Muni Shri Samatva Sagar Ji", False),
    ("HOST", "Harry", True),
]
PILL_W = max(natural_width(*t) for t in TAGS)


def main():
    muni, harry = (draw_pill(role, name, flag, PILL_W) for role, name, flag in TAGS)
    strip = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    muni_x = MARGIN_X
    harry_x = 1920 - MARGIN_X - PILL_W
    strip.alpha_composite(muni, (muni_x, BOTTOM_Y))
    strip.alpha_composite(harry, (harry_x, BOTTOM_Y))
    strip.save(ASSETS / "tags.png")
    print(f"pill={PILL_W}x{PILL_H}; tags at y={BOTTOM_Y}: Muniraj x={muni_x}, Harry x={harry_x}")


if __name__ == "__main__":
    main()
