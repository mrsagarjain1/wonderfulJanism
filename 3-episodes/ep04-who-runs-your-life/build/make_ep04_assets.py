"""Captions, overlay panel, slide layouts, slide times and render config for the ep04 video.

Audio is ep04-fixed.mp3: one VoxCPM2 runaway clip (line 97, "Look at the worries we carry...",
28.8 s of fluent nonsense) was cut out of ep04.mp3, losing that one spoken line (same call as ep03).
The cut is defined once in cut_config.py; make_fixed_audio.py makes the audio from it, and here
every time is mapped through cut_config.map_time():
  - build\\ep04-whisper-pieces.json stays on the ORIGINAL timeline (transcribe_ep04.py reads ep04.mp3
    and nothing edits the file); words inside the cut are dropped, the rest are shifted.
  - SCENES_ORIGINAL holds the slide anchors in original time (probe_align.py) and is mapped here.
Captions are XL: Arial Bold 64 (libass), white with a solid black outline, centred low on the frame.

Run from the workspace root:  py -3.12 3-episodes\\ep04-who-runs-your-life\\build\\make_ep04_assets.py
Order after a cut change: make_fixed_audio.py -> make_ep04_assets.py -> make_speaker_tags.py ->
make_voice_bars.py -> render_ep04.py (the bars are rendered from the audio, so they must be redone).
"""
import difflib
import json
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from cut_config import map_time, overlaps_cut
from make_voice_bars import BAR_COLOR, MASK_BOX, PANEL_BOX


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
SLIDES = BUILD / "slides-clean"
ASSETS = BUILD / "video-assets"
ASSETS.mkdir(parents=True, exist_ok=True)

ASR = json.loads((BUILD / "ep04-whisper-pieces.json").read_text(encoding="utf-8"))
SCRIPT = (ROOT / "script.txt").read_text(encoding="utf-8")


def _probe_duration(path):
    if not path.exists():
        raise SystemExit(f"{path.name} is missing: run make_fixed_audio.py first")
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         check=True, capture_output=True, text=True).stdout.strip()
    return float(out)


DURATION = _probe_duration(ROOT / "ep04-fixed.mp3")   # the audio the render uses

# Slides follow the spoken topics. Times are seconds in the ORIGINAL ep04.mp3 (anchors from
# probe_align.py) and are mapped below onto ep04-fixed.mp3. Scene 11 runs into the cut, so
# it ends at the join. No slide order is forced: slide 9 (Karananuyog) is spoken before
# slide 8 (forgery), so it shows first; slides 9 and 12 return at the end with their topics.
SCENES_ORIGINAL = [
    (1, 0.0, 14.0),        # title, during the welcome
    (2, 14.0, 33.5),       # recap: the true decider
    (3, 33.5, 39.8),       # who is running my life?
    (4, 62.5, 92.5),       # the letter: Karta, Karma, Karan
    (5, 92.5, 135.5),      # every action has a result
    (6, 135.5, 188.8),     # another name on your paper
    (7, 188.8, 232.0),     # spiritual ghostwriting
    (9, 283.5, 310.5),     # Karananuyog: cause, process, result
    (8, 310.5, 360.0),     # forgery: Kootlekh Kriya
    (10, 402.0, 566.0),    # the unfair teacher
    (11, 566.0, 640.0),    # Raga and Dvesha (ends at the cut)
    (12, 648.0, 702.0),    # horoscopes and remedies
    (14, 852.0, 975.0),    # the tender and the bribe
    (13, 975.0, 1045.0),   # worship as a transaction
    (15, 1045.0, 1136.0),  # agents and PAs
    (16, 1136.0, 1173.0),  # the Jain view of creation
    (17, 1173.0, 1226.0),  # three difficult claims
    (18, 1226.0, 1363.0),  # what infinite power means
    (20, 1363.0, 1475.0),  # the sparrow and the closed fists
    (21, 1475.0, 1555.0),  # illusion versus reality
    (19, 1618.0, 1830.0),  # the mirror and the soot
    (9, 1876.0, 1933.0),   # Karananuyog again, in the recap of principles
    (12, 1933.0, 1974.5),  # horoscopes again, in the recap
]
SCENES = [(n, round(map_time(a), 3), round(map_time(b), 3)) for n, a, b in SCENES_ORIGINAL
          if map_time(b) - map_time(a) > 0.05]

# XL captions, centred low; PIL 58 px measures what libass draws at Arial Bold 64.
CAPTION_POS = (960, 1005)
CAPTION_FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 58)
MAX_LINE_PX = 1150


def norm(token: str) -> str:
    token = token.lower().replace("\u2019", "'")
    return re.sub(r"[^a-z0-9]+", "", token)


# Script line 97 was never spoken: its clip was the 28 s runaway babble that was cut
# from the audio. It must stay out of the alignment, or difflib interpolates its words
# onto neighbouring real words and invents captions for it.
CUT_LINE_START = "Look at the worries we carry"


def parse_script():
    tokens, speakers = [], []
    for line in SCRIPT.splitlines():
        match = re.match(r"^\s*(Lina|Muniraj)\s*:\s*(.*)$", line)
        if not match:
            continue
        speaker, body = match.groups()
        if CUT_LINE_START in body:
            continue
        body = re.sub(r"^\([^)]*\)\s*", "", body)
        body = re.sub(r"\[[^]]*\]", " ", body)
        for token in re.findall(r"[A-Za-z0-9]+(?:['\u2019][A-Za-z0-9]+)*(?:[.,?!:;]+)?", body):
            if norm(token):
                tokens.append(token)
                speakers.append(speaker)
    return tokens, speakers


def parse_asr():
    words = []
    for piece in ASR["pieces"]:
        for seg in piece["segments"]:
            for w in seg.get("words", []):
                raw = w["word"].strip()
                if not norm(raw):
                    continue
                start, end = float(w["start"]), float(w["end"])
                if overlaps_cut(start, end):
                    continue      # inside the removed babble clip: Whisper's words there are hallucinations
                words.append({
                    "start": map_time(start), "end": map_time(end),
                    "text": raw, "norm": norm(raw),
                })
    words.sort(key=lambda w: w["start"])
    return words


def make_alignment():
    source, source_speakers = parse_script()
    asr = parse_asr()
    sm = difflib.SequenceMatcher(None, [norm(x) for x in source], [x["norm"] for x in asr], autojunk=True)
    output = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(j2 - j1):
                a = asr[j1 + k]
                output.append({"start": a["start"], "end": a["end"], "text": source[i1 + k], "speaker": source_speakers[i1 + k]})
        elif tag == "replace" and j2 > j1:
            count = j2 - j1
            src_count = i2 - i1
            if src_count and count >= src_count:
                selected = [round(k * (count - 1) / max(1, src_count - 1)) for k in range(src_count)]
                for k, target_idx in enumerate(selected):
                    a = asr[j1 + target_idx]
                    output.append({"start": a["start"], "end": a["end"], "text": source[i1 + k], "speaker": source_speakers[i1 + k]})
            elif src_count:
                first, last = asr[j1], asr[j2 - 1]
                span = max(0.01, last["end"] - first["start"])
                for k in range(src_count):
                    st = first["start"] + span * k / src_count
                    en = first["start"] + span * (k + 1) / src_count
                    output.append({"start": st, "end": en, "text": source[i1 + k], "speaker": source_speakers[i1 + k]})
            else:
                for a in asr[j1:j2]:
                    output.append({"start": a["start"], "end": a["end"], "text": a["text"], "speaker": "Muniraj"})
        elif tag == "insert":
            for a in asr[j1:j2]:
                output.append({"start": a["start"], "end": a["end"], "text": a["text"], "speaker": "Muniraj"})
    output.sort(key=lambda x: (x["start"], x["end"]))
    return output, sm.ratio()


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
                gap > 0.68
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
            if (len(group) <= 2 and open_sentence and group[0]["start"] - prev[-1]["end"] < 0.3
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
    return [c for c in result if c["end"] > c["start"]]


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
    (ROOT / "ep04-captions.srt").write_text("\n".join(srt), encoding="utf-8-sig")
    (ASSETS / "ep04-captions.ass").write_text("\n".join(ass) + "\n", encoding="utf-8")


def overlay_image():
    """Bottom gradient for caption contrast plus the voice-bar panel."""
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
    print(" ".join(str(x) for x in args))
    subprocess.run(args, check=True)


def make_slide_layouts():
    """ep03 layout: blurred backdrop, the slide in a gold frame, dark bottom band for captions."""
    for num in range(1, 22):
        source = SLIDES / f"slide-{num:02d}.png"
        target = ASSETS / f"slide-{num:02d}-layout.png"
        graph = (
            "[0:v]split=2[bg0][fg0];"
            "[bg0]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
            "gblur=sigma=30,eq=brightness=-0.32:saturation=0.72[bg];"
            "[fg0]crop=iw:ih-20:0:0,scale=1550:865:force_original_aspect_ratio=decrease,"
            "pad=1550:865:(ow-iw)/2:(oh-ih)/2:color=0x090615,"
            "drawbox=x=0:y=0:w=iw:h=ih:color=0xDDBB74:t=3[fg];"
            "[bg][fg]overlay=(W-w)/2:40,"
            "drawbox=x=0:y=906:w=iw:h=174:color=0x0B0716@0.97:t=fill,"
            "drawbox=x=0:y=902:w=iw:h=3:color=0xD5AA62@0.82:t=fill,format=rgba[out]"
        )
        call_ffmpeg(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), "-filter_complex", graph, "-map", "[out]", "-frames:v", "1", str(target)])


def main():
    words, ratio = make_alignment()
    cues = make_cues(words)
    write_subtitles(cues)
    overlay_image()
    make_slide_layouts()
    config = {
        "duration": DURATION,
        "aligned_words": len(words),
        "script_match_ratio": ratio,
        "caption_count": len(cues),
        "scenes": SCENES,
    }
    (ASSETS / "ep04-render-config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"duration={DURATION:.3f} words={len(words)} ratio={ratio:.4f} cues={len(cues)}")


if __name__ == "__main__":
    main()
