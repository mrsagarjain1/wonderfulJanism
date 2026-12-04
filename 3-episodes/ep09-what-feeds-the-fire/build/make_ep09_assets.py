# -*- coding: utf-8 -*-
"""Captions, overlay panel, slide layouts, slide times and render config for the ep09 video.

Captions are XL like ep04: Arial Bold 64 (libass), white with a solid black outline, centred low on the frame.
The words come from script.txt (Devanagari terms in Roman letters, see ep09_align.TERMS) and the times from the
Whisper words, so the spelling is the script's and the timing is the voice's (ep09_align.make_alignment()).

Slides follow what is being said. SCENE_LINES names, for each slide, the first script line spoken on it and the first
line after it (numbers as in build\\ep09-timeline.txt); the times come from the alignment, so they follow the real
audio. A slide may return later (slide 2 does). Scenes that touch (the slide changes while the talk
goes on) dissolve straight into each other; the others dissolve in from, and out to, the podcast screen.

Run from the workspace root:  py -3.12 3-episodes\\ep09-what-feeds-the-fire\\build\\make_ep09_assets.py
Order: transcribe_ep09.py -> probe_gaps_ep09.py + make_asr_patch.py -> audit_ep09.py -> remove_slide_logo.py ->
make_base_frame.py -> make_voice_bars.py -> make_speaker_tags.py -> make_ep09_assets.py -> check_cue_speakers.py +
check_cue_onsets.py -> render_ep09.py

A caption never mixes two speakers (make_cues splits at every change of voice), and a word that Whisper stretched back
over a pause starts where the voice does (ep09_align.snap_onsets); check_cue_speakers.py and check_cue_onsets.py
confirm both on the finished cues.
"""
import json
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ep09_align import AUDIO, BUILD, HOP, ROOT, make_alignment, speech_frames
from make_voice_bars import PANEL_BOX, SLIDE_PANEL_BOX

SLIDES = BUILD / "slides-clean"
ASSETS = BUILD / "video-assets"
ASSETS.mkdir(parents=True, exist_ok=True)

SLIDE_COUNT = 19
LEAD = 0.12              # seconds: a slide starts to dissolve in this long before its first line

# (slide, first script line on it, first script line after it); lines are 1-based, as in ep09-timeline.txt.
# The deck (The_Wheel_Within.pptx, 19 pictures) is in the talk's order: 1 title "What Feeds the Fire?", 2 "Who Winds the Key?",
# 3 "The Blind Man on the Branch", 4 "Free, Yet Asleep", 5 "The Crooked Ledger", 6 "Four Threads of Life", 7 "Five Doors and a
# Restless Mind", 8 "When the Senses Want More", 9 "The Wheel Within", 10 "The Threefold Knot", 11 "The Seed Law", 12 "The Mixed
# Harvest", 13 "The Sceptic's Mango", 14 "Stopping the Inflow", 15 "The Unseen Binding", 16 "The Bill Delivered Later", 17 "The
# Wheel of Hinsa", 18 "Hell Right Here", 19 "The Three Roots". The deck has no closing slide, so slide 2 (his knowing is a mirror,
# not a hand) comes back for the last teaching about blaming God. The list is in TIME order, which scene_times() checks.
# The podcast picture shows in the gaps: line 3 (Harry's question), 28-30 (Harry sums up, "let's open it", the recap line),
# 111-113 (each thing stays free; the words are for the living) and 118-120 (Harry holds the heart of it, the tease, the jaikara).
SCENE_LINES = [
    (1, 1, 3),         # title card during the welcome and the recap ("the wheel is mine")
    (2, 4, 12),        # the old song (the toy runs as far as its key is wound); the Parmatma is free, his knowing a mirror, not a hand
    (3, 12, 18),       # the real reason is my own not-knowing; the glass on the floor; the blind man sawing his own branch
    (4, 18, 21),       # "when the time is right it will happen"; we roam so free and use the freedom to stay asleep
    (5, 21, 28),       # the child born in a house he never chose; good is mine, bad is God's; "I am only the witness"
    (6, 31, 38),       # nothing lives without four threads: the senses, a lifespan, strength, the breath; science hunts for life
    (7, 38, 49),       # five doors, a restless mind, moving since the womb; "I keep my own wheel turning"
    (8, 49, 54),       # the senses want more and the four passions rise; sulking is anger too
    (9, 54, 58),       # the five wrongs; senses, passions and wrongs feed each other; "they are the middle"
    (10, 58, 63),      # the threefold knot: I do it, I taste it, fresh karma gathers; always adding new
    (11, 63, 68),      # the seed law: the farmer knows the cut day, the mango takes years, the kundali is written when you sow
    (12, 68, 71),      # a good person, and still the hard days: a few wrong seeds were mixed in with the wheat
    (13, 71, 77),      # the sinner cutting an old sweet crop; the sceptic's mango pit; the neighbour who prospered
    (14, 77, 81),      # ashrav, the inflow; we keep winding, waiting for someone to pull the karma away; stop winding the key
    (15, 81, 86),      # the astrologer; karma bandh never happens on its own; I tie it myself, so there is a path
    (16, 86, 92),      # food becomes blood and bone; the bill comes years later; as the food, so the mind
    (17, 92, 100),     # the five wrongs again: hinsa is not only killing a man; the wheel where he eats now and is eaten next
    (18, 100, 105),    # narak, the hells: the street dog, the cow on three legs, tasting her own crop
    (19, 105, 111),    # the three roots (not-knowing, clinging, delusion); "turning the wheel was never God's work"
    (2, 114, 118),     # slide 2 returns: blaming a man or God; the effort shows up in his knowing; nothing is taken from it
]

# XL captions, centred low; PIL 58 px measures what libass draws at Arial Bold 64.
CAPTION_POS = (960, 1005)
CAPTION_FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 58)
MAX_LINE_PX = 820       # fit the gap between the name pills (each 474 px wide at x48 and x1398, y 846-940, just above the captions)


def probe_duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         check=True, capture_output=True, text=True).stdout.strip()
    return float(out)


DURATION = probe_duration(AUDIO)


def scene_times(items, line_count):
    starts = {}
    for it in items:
        starts.setdefault(it["line"], it["start"])

    def at(line):                       # 1-based line -> seconds
        if line - 1 >= line_count:
            return DURATION
        return max(0.0, starts[line - 1] - LEAD)

    scenes = [(slide, round(at(a), 3), round(at(b), 3)) for slide, a, b in SCENE_LINES]
    for (_s1, a1, b1), (_s2, a2, b2) in zip(scenes, scenes[1:]):
        if b1 > a2 + 0.001:
            raise SystemExit(f"scenes overlap: {a1}-{b1} and {a2}-{b2}")
    for slide, a, b in scenes:
        if not 1 <= slide <= SLIDE_COUNT or b - a < 1.0:
            raise SystemExit(f"bad scene {slide} {a}-{b}")
    return scenes


FUNCTION_WORDS = {"a", "an", "the", "and", "or", "to", "of", "in", "for", "with", "on", "from", "by"}


def line_px(text):
    return CAPTION_FONT.getlength(text)


def wrap_words(words):
    text = " ".join(words)
    if line_px(text) <= MAX_LINE_PX:
        return [text]
    candidates = []
    for i in range(1, len(words)):
        left = " ".join(words[:i])
        right = " ".join(words[i:])
        wl, wr = line_px(left), line_px(right)
        if wl > MAX_LINE_PX or wr > MAX_LINE_PX:
            continue
        cost = abs(wl - wr) / 18
        if words[i - 1].strip(".,?!:;\"'").lower() in FUNCTION_WORDS:
            cost += 8
        if words[i].strip(".,?!:;\"'").lower() in FUNCTION_WORDS:
            cost += 3
        candidates.append((cost, left, right))
    if not candidates:
        return None
    _, left, right = min(candidates, key=lambda x: x[0])
    return [left, right]


def make_cues(words):
    cues = []
    group = []
    for item in words:
        if group:
            gap = item["start"] - group[-1]["end"]
            dur = item["end"] - group[0]["start"]
            terminal = bool(re.search(r"[.!?][\"']?$", group[-1]["text"]))
            should_split = (
                item["speaker"] != group[-1]["speaker"]        # a new voice always starts a new caption
                or gap > 0.68
                or len(group) >= 11
                or wrap_words([x["text"] for x in group] + [item["text"]]) is None
                or dur > 5.2
                or (terminal and len(group) >= 4)
                or (terminal and gap > 0.35)
            )
            if should_split:
                cues.append(group)
                group = []
        group.append(item)
    if group:
        cues.append(group)
    for prev, cur in zip(cues, cues[1:]):
        if (len(cur) > 1 and re.search(r"[.!?][\"']?$", cur[0]["text"])
                and cur[0]["speaker"] == prev[-1]["speaker"]
                and not re.search(r"[.!?][\"']?$", prev[-1]["text"])
                and cur[0]["start"] - prev[-1]["end"] < 0.3
                and wrap_words([x["text"] for x in prev + cur[:1]]) is not None):
            prev.append(cur.pop(0))
    joined = []
    for group in cues:
        if joined:
            prev = joined[-1]
            open_sentence = not re.search(r"[.!?][\"']?$", prev[-1]["text"])
            combined = prev + group
            if (len(group) <= 2 and open_sentence and group[0]["speaker"] == prev[-1]["speaker"]
                    and group[0]["start"] - prev[-1]["end"] < 0.3
                    and combined[-1]["end"] - combined[0]["start"] <= 7.0
                    and wrap_words([x["text"] for x in combined]) is not None):
                joined[-1] = combined
                continue
        joined.append(group)
    cues = joined

    result = []
    for group in cues:
        lines = wrap_words([x["text"] for x in group])
        start = max(0.0, group[0]["start"])
        end = max(start + 0.8, group[-1]["end"])
        if end - start < 1.0:
            end = start + 1.0
        result.append({"start": start, "end": end, "text": "\n".join(lines)})
    result.sort(key=lambda x: x["start"])
    for i in range(len(result) - 1):
        if result[i]["end"] > result[i + 1]["start"]:
            result[i]["end"] = max(result[i]["start"] + 0.55, result[i + 1]["start"] - 0.03)
    hold_until_voice_ends(result)
    return [c for c in result if c["end"] > c["start"]]


def hold_until_voice_ends(cues):
    """Whisper often ends the last word of a line 0.3-0.9 s before the voice does ("non-conscious." at 24:02), so the
    caption vanished while the speaker was still saying it. If the voice is still on when a cue ends, keep the cue up
    until that stretch of voice stops (gaps under 0.1 s do not count as a stop). Never past the next cue's start, and
    never more than 0.9 s."""
    voice = speech_frames()
    for i, cue in enumerate(cues):
        limit = cues[i + 1]["start"] - 0.03 if i + 1 < len(cues) else DURATION
        j = int(cue["end"] / HOP)
        if j >= len(voice) or not voice[max(0, j - 5):j + 2].any():
            continue
        k = j
        while k < len(voice) and k * HOP < cue["end"] + 0.9 and (voice[k] or voice[k:k + 5].any()):
            k += 1
        cue["end"] = max(cue["end"], min(limit, k * HOP + 0.06))


def timestamp(value, comma=False):
    ms = max(0, round(value * 1000))
    hh, rem = divmod(ms, 3600_000)
    mm, rem = divmod(rem, 60_000)
    ss, ms = divmod(rem, 1000)
    if comma:
        return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"
    centiseconds = round(ms / 10)
    if centiseconds == 100:
        ss += 1
        centiseconds = 0
        if ss == 60:
            mm += 1
            ss = 0
            if mm == 60:
                hh += 1
                mm = 0
    return f"{hh}:{mm:02d}:{ss:02d}.{centiseconds:02d}"


def write_subtitles(cues):
    srt = []
    x, y = CAPTION_POS
    ass = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1920", "PlayResY: 1080", "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]", "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        # XL: white Arial Bold 64 with a solid 5 px black outline and a soft shadow.
        "Style: Caption,Arial,64,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,5,2,5,0,0,0,1", "",
        "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for idx, cue in enumerate(cues, 1):
        txt = cue["text"]
        srt.append(f"{idx}\n{timestamp(cue['start'], True)} --> {timestamp(cue['end'], True)}\n{txt}\n")
        ass_text = txt.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", r"\N")
        ass_text = "{\\an5\\pos(%d,%d)\\fad(100,100)}" % (x, y) + ass_text
        ass.append(f"Dialogue: 0,{timestamp(cue['start'])},{timestamp(cue['end'])},Caption,,0,0,0,,{ass_text}")
    (ROOT / "ep09-captions.srt").write_text("\n".join(srt), encoding="utf-8-sig")
    (ASSETS / "ep09-captions.ass").write_text("\n".join(ass) + "\n", encoding="utf-8")


def overlay_image():
    """Bottom gradient for caption contrast plus the voice-bar panel of the podcast screen."""
    canvas = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    # Soft black gradient from y=870 to the bottom, so XL white captions read on any background.
    grad = Image.new("L", (1, 210), 0)
    for i in range(210):
        grad.putpixel((0, i), int(120 * (i / 209) ** 1.4))
    band = Image.new("RGBA", (1920, 210), (4, 3, 10, 0))
    band.putalpha(grad.resize((1920, 210)))
    canvas.alpha_composite(band, (0, 870))
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    x0, y0, x1, y1 = PANEL_BOX
    sd.rounded_rectangle((x0 + 4, y0 + 8, x1 + 4, y1 + 8), 30, fill=(0, 0, 0, 140))
    shadow = shadow.filter(ImageFilter.GaussianBlur(12))
    canvas.alpha_composite(shadow)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(PANEL_BOX, 30, fill=(20, 11, 34, 232), outline=(235, 193, 101, 235), width=3)
    canvas.save(ASSETS / "lower-overlay.png")


def call_ffmpeg(args):
    subprocess.run(args, check=True)


def make_slide_layouts():
    """ep03 and ep04 layout: blurred backdrop, the slide in a gold frame, dark bottom band for captions.
    The band also holds the compact voice-bar panel at its left end (the bars are laid over it by the render)."""
    for num in range(1, SLIDE_COUNT + 1):
        source = SLIDES / f"slide-{num:02d}.png"
        target = ASSETS / f"slide-{num:02d}-layout.png"
        # The export is 1920x1080 but the picture is 1920x1070.7: rows 0-4 are white, row 5 is half white and rows 1076-1079
        # are white. Keep rows 6-1075 only (ep05 to ep07 cropped 20 rows off the bottom and left a white sliver on top).
        graph = (
            "[0:v]crop=1920:1070:0:6,split=2[bg0][fg0];"
            "[bg0]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
            "gblur=sigma=30,eq=brightness=-0.32:saturation=0.72[bg];"
            "[fg0]scale=1550:865:force_original_aspect_ratio=decrease,"
            "pad=1550:865:(ow-iw)/2:(oh-ih)/2:color=0x090615,"
            "drawbox=x=0:y=0:w=iw:h=ih:color=0xDDBB74:t=3[fg];"
            "[bg][fg]overlay=(W-w)/2:40,"
            "drawbox=x=0:y=906:w=iw:h=174:color=0x0B0716:t=fill,"
            "drawbox=x=0:y=902:w=iw:h=3:color=0xD5AA62@0.82:t=fill,format=rgba[out]"
        )
        call_ffmpeg(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), "-filter_complex", graph,
                     "-map", "[out]", "-frames:v", "1", str(target)])
        layout = Image.open(target).convert("RGBA")
        # PIL draws RGBA values onto the pixels instead of blending them, so an alpha below 255 here leaves holes in the
        # opaque layout and the podcast screen's bottom-left name pill shows through the panel (a faint ghost on slides).
        ImageDraw.Draw(layout).rounded_rectangle(SLIDE_PANEL_BOX, 22, fill=(20, 11, 34, 255),
                                                 outline=(235, 193, 101, 255), width=3)
        layout.putalpha(255)            # a slide layout is a full-frame opaque picture; it must never be see-through
        layout.save(target)


def mmss(t):
    return f"{int(t // 60):d}:{t % 60:04.1f}"


def main():
    result = make_alignment()
    items, script = result["items"], result["script"]
    if result["missing"]:
        raise SystemExit(f"{len(result['missing'])} script words have no timing: run audit_ep09.py and fix the transcript first")
    cues = make_cues(items)
    write_subtitles(cues)
    overlay_image()
    make_slide_layouts()

    scenes = scene_times(items, len(script["lines"]))
    table = [f"{mmss(a)} - {mmss(b)}  slide {s:2d}  ({b - a:5.1f} s)" for s, a, b in scenes]
    (BUILD / "ep09-scenes.txt").write_text("\n".join(table) + "\n", encoding="utf-8")
    shown = sum(b - a for _s, a, b in scenes)
    config = {
        "duration": DURATION,
        "aligned_words": len(items),
        "script_match_ratio": result["ratio"],
        "caption_count": len(cues),
        "scenes": scenes,
    }
    (ASSETS / "ep09-render-config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"duration={DURATION:.3f} words={len(items)} ratio={result['ratio']:.4f} cues={len(cues)} "
          f"scenes={len(scenes)} slides on screen {shown:.0f} s ({shown / DURATION:.0%})")


if __name__ == "__main__":
    main()
