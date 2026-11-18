"""Captions, name plates, slide layouts, slide times and the render graph for the ep03 video.

v2 (18 Nov 2026): the audio is ep03-audio-v2.wav (make_audio_v2.py cut out two VoiceStudio babble
stretches). Word timings still come from the first Whisper pass on the original audio, plus
ep03-whisper-patch.json for two stretches that pass skipped; every time is moved past the cuts
with map_time(). Captions sit between the two name plates; slides follow the spoken topics.
"""
import difflib
import json
import re
import subprocess
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from make_audio_v2 import AUDIO_V2, CUTS, map_time
from make_voice_bars import BAR_COLOR, MASK_BOX, PANEL_BOX


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
SLIDES = BUILD / "slides"
ASSETS = BUILD / "video-assets"
ASSETS.mkdir(parents=True, exist_ok=True)

ASR = json.loads((BUILD / "ep03-whisper-words.json").read_text(encoding="utf-8"))
PATCH = json.loads((BUILD / "ep03-whisper-patch.json").read_text(encoding="utf-8"))
SCRIPT = (ROOT / "script.txt").read_text(encoding="utf-8")
with wave.open(str(AUDIO_V2), "rb") as _audio:
    DURATION = _audio.getnframes() / _audio.getframerate()

# Script lines that are not in the edited audio (their take was babble and was cut out).
CUT_SCRIPT_LINES = ["That's a terrifying way to sell an apology."]

# Whisper cannot spell the Jain sign-off; its words there are replaced by SIGN_OFF_CUES (original times).
SIGN_OFF = (1641.68, 1648.05)
SIGN_OFF_CUES = [
    (1642.10, 1643.40, "Bhagwan Mahavir Swami ki Jai."),      # his clip starts at 1642.07 (digital silence before it)
    (1644.64, 1647.12, "Acharya Shri Vishuddha Sagar Ji Maharaj ki Jai."),
]
# Words that both Whisper passes drop; the timing is read from the loudness of the audio.
MISSED_WORDS = [
    {"start": 1641.26, "end": 1641.52, "text": "for."},       # Lina: "I think I know who my first one is for."
]

# Slides follow the spoken topics. Times are in the ORIGINAL audio; SCENES moves them past the cuts.
# No slide during the intro: the first one comes when Muniraj names the subject.
SCENES_ORIGINAL = [
    (1, 51.6, 65.0),       # "So now we take up a subject that shapes your life and your future"
    (2, 65.0, 88.2),       # the astrologer; Lina's morning routine
    (4, 117.0, 200.0),     # write your future with the present: mind, words, body; the face reacts
    (3, 282.0, 341.0),     # not the Lord, the planets or the Kevali: the decider and the informer, the book
    (6, 545.0, 576.0),     # the remedies: rituals, gods
    (6, 660.0, 697.0),     # devotion: believing is easy, conviction is rare
    (4, 797.0, 843.0),     # it is karma, done three ways: mind, speech, body
    (6, 847.0, 880.0),     # fasting
    (14, 950.0, 971.0),    # no tears about the future
    (5, 975.0, 1037.0),    # the little boy who falls
    (8, 1098.0, 1149.3),   # postcards, handwritten letters, printed cards
    (9, 1149.3, 1186.5),   # who is in the diary: the wedding-card list
    (8, 1186.5, 1240.2),   # messages, forwards, the status
    (7, 1262.5, 1324.5),   # Parshvanath and Kamath
    (12, 1340.6, 1365.5),  # "you tied the knot, you also have the way to untie it"
    (10, 1365.5, 1447.7),  # start at home: mothers, the closest become the farthest, the ghost joke
    (11, 1476.1, 1504.5),  # touch her feet; the words to say
    (9, 1504.5, 1545.2),   # not the easy ones: real forgiveness is with the enemy
    (13, 1545.2, 1594.1),  # one thing can't wait: write a letter
    (14, 1594.1, 1609.6),  # Lina says it back: not the Lord, not the planets; the Kevali only sees
    (12, 1609.6, 1627.4),  # karma, the invisible power; untying a knot I tied
]
SCENES = [(n, round(map_time(a), 3), round(map_time(b), 3)) for n, a, b in SCENES_ORIGINAL]

# Captions sit in the gap between the two name plates (x 610-1332, y 925-1025), also while a slide shows.
CAPTION_POS = (971, 975)
CAPTION_FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 36)   # PIL 36 px = libass Arial Bold 40
MAX_LINE_PX = 630

REPLACEMENTS = {
    "karam": "Karma",
    "karman": "Karma",
    "chamavani": "Kshamavani",
    "chhamavani": "Kshamavani",
    "chhamma": "Kshama",
    "chhamma.": "Kshama.",
    "kamat": "Kamath",
    "kamath's": "Kamath's",
    "pashwanaths": "Parshvanath",
    "pashwanath": "Parshvanath",
    "pashwanath's": "Parshvanath's",
    "kivali's": "Kevali's",
    "kituvan": "Ketu",
    "up": "up",
    "sarg": "sarg",
    "viandar": "Vyantar",
    "vyantar": "Vyantar",
    "shamavani": "Kshamavani",
    "shama": "Kshama",
    "uttam": "Uttam",
}


def norm(token: str) -> str:
    token = token.lower().replace("’", "'")
    return re.sub(r"[^a-z0-9]+", "", token)


def correct_word(token: str) -> str:
    key = token.strip(".,?!:;\"'()[]").lower().replace("’", "'")
    replacement = REPLACEMENTS.get(key)
    if not replacement:
        return token
    # Keep trailing punctuation from the original token.
    suffix = token[len(token.rstrip(".,?!:;\"'()[]")):]
    return replacement + suffix


def keep(start, end):
    """False for words in the cut babble and for Whisper's attempt at the sign-off.

    Whisper's word times can sit a little early: the first real word after a cut ("So" at 1476.47,
    "Let's" at 1670.08) starts inside it, and the first babble word ("Give", 1448.01) starts just
    before it. So a word is dropped when it ENDS inside a cut; map_time() moves an early start
    to the join.
    """
    if any(a + 0.05 <= end < b for a, b, _ in CUTS):
        return False
    return not (SIGN_OFF[0] <= start < SIGN_OFF[1])


def parse_script():
    tokens = []
    speakers = []
    for line in SCRIPT.splitlines():
        match = re.match(r"^\s*(Lina|Muniraj)\s*:\s*(.*)$", line)
        if not match:
            continue
        speaker, body = match.groups()
        body = re.sub(r"^\([^)]*\)\s*", "", body)
        body = re.sub(r"\[[^]]*\]", " ", body)
        if any(cut in body for cut in CUT_SCRIPT_LINES):
            continue
        # English word timings come from the ASR; Hindi inserts are retained from the ASR.
        for token in re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*(?:[.,?!:;]+)?", body):
            if norm(token):
                tokens.append(correct_word(token))
                speakers.append(speaker)
    return tokens, speakers


def parse_asr():
    items = [item for segment in ASR["segments"] for item in segment.get("words", [])]
    # The patch replaces the first pass inside its windows (that pass had skipped them).
    items = [w for w in items if not any(a <= float(w["start"]) < b for a, b in PATCH["windows"])]
    items += PATCH["words"] + MISSED_WORDS
    words = []
    for item in sorted(items, key=lambda w: float(w["start"])):
        raw = item["text"].strip()
        if norm(raw) and keep(float(item["start"]), float(item["end"])):
            words.append({
                "start": float(item["start"]),
                "end": float(item["end"]),
                "text": correct_word(raw),
                "norm": norm(raw),
            })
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
                # Use each scripted word once when ASR expands a phrase into repeated noise.
                selected = [round(k * (count - 1) / max(1, src_count - 1)) for k in range(src_count)]
                for k, target_idx in enumerate(selected):
                    a = asr[j1 + target_idx]
                    output.append({"start": a["start"], "end": a["end"], "text": source[i1 + k], "speaker": source_speakers[i1 + k]})
            elif src_count:
                # When ASR compresses words, spread the script words across its observed time span.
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
    output = [x for x in output if keep(x["start"], x["end"])]
    output.sort(key=lambda x: (x["start"], x["end"]))
    for item in output:
        item["text"] = correct_word(item["text"])
        # From here on, every time is on the edited audio's timeline.
        item["start"], item["end"] = map_time(item["start"]), map_time(item["end"])
    return output, sm.ratio()


FUNCTION_WORDS = {"a", "an", "the", "and", "or", "to", "of", "in", "for", "with", "on", "from", "by"}


def line_px(text):
    return CAPTION_FONT.getlength(text)


def wrap_words(words):
    """One line, or two balanced lines, each at most MAX_LINE_PX wide; None if two lines are not enough."""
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
        cost = abs(wl - wr) / 18  # about one character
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
    # A cue should not open with the last word of the previous sentence ("it. Is the future ...").
    for prev, cur in zip(cues, cues[1:]):
        if (len(cur) > 1 and re.search(r"[.!?][\"']?$", cur[0]["text"])
                and not re.search(r"[.!?][\"']?$", prev[-1]["text"])
                and cur[0]["start"] - prev[-1]["end"] < 0.3
                and wrap_words([x["text"] for x in prev + cur[:1]]) is not None):
            prev.append(cur.pop(0))
    # No orphans: a one- or two-word tail of a sentence joins the cue before it when the two still fit.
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
        # Extend very short cues for reading, without running into the next caption.
        if end - start < 1.0:
            end = start + 1.0
        result.append({"start": start, "end": end, "text": "\n".join(lines)})
    # The recognizer cannot reliably decode the Jain devotional close; use the script's wording.
    for start, end, text in SIGN_OFF_CUES:
        result.append({"start": map_time(start), "end": map_time(end), "text": "\n".join(wrap_words(text.split()))})
    result.sort(key=lambda x: x["start"])
    # Prevent collisions after extending very short cues.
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
        # White words with a solid black outline and a half-strength black shadow.
        "Style: Caption,Arial,40,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.5,1.5,5,0,0,0,1", "",
        "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for idx, cue in enumerate(cues, 1):
        txt = cue["text"]
        srt.append(f"{idx}\n{timestamp(cue['start'], True)} --> {timestamp(cue['end'], True)}\n{txt}\n")
        ass_text = txt.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", r"\N")
        ass_text = "{\\an5\\pos(%d,%d)\\fad(100,100)}" % (x, y) + ass_text
        ass.append(f"Dialogue: 0,{timestamp(cue['start'])},{timestamp(cue['end'])},Caption,,0,0,0,,{ass_text}")
    # The first video keeps ep03-captions.srt; this one matches ep03-inner-science-video-v2.mp4.
    (ROOT / "ep03-captions-v2.srt").write_text("\n".join(srt), encoding="utf-8-sig")
    (ASSETS / "ep03-captions.ass").write_text("\n".join(ass) + "\n", encoding="utf-8")


def rounded_label_image():
    canvas = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    serif = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 22)
    sans = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 38)
    sans_bold = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 38)
    gold = (233, 192, 105, 255)
    cream = (250, 241, 225, 255)
    purple = (20, 11, 34, 232)
    outline = (235, 193, 101, 235)
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    x0, y0, x1, y1 = PANEL_BOX
    sd.rounded_rectangle((x0 + 4, y0 + 8, x1 + 4, y1 + 8), 30, fill=(0, 0, 0, 120))
    sd.rounded_rectangle((64, 936, 615, 1036), 30, fill=(0, 0, 0, 150))
    sd.rounded_rectangle((1339, 936, 1858, 1036), 30, fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(12))
    canvas.alpha_composite(shadow)
    draw = ImageDraw.Draw(canvas)
    # The voice-bar panel matches the name plates; the gold bars are laid over it in the render.
    draw.rounded_rectangle(PANEL_BOX, 30, fill=purple, outline=outline, width=3)
    draw.rounded_rectangle((60, 925, 610, 1025), 30, fill=purple, outline=outline, width=3)
    draw.rounded_rectangle((1332, 925, 1860, 1025), 30, fill=purple, outline=outline, width=3)
    draw.text((94, 941), "JAIN MONK", font=serif, fill=gold)
    draw.text((94, 971), "Muni Samatva Sagar Ji", font=sans, fill=cream)
    flag = Image.open(BUILD / "us-flag-crop.png").convert("RGBA").resize((66, 42), Image.Resampling.LANCZOS)
    canvas.alpha_composite(flag, (1364, 955))
    draw.text((1450, 941), "HOST", font=serif, fill=gold)
    draw.text((1450, 970), "Lina", font=sans_bold, fill=cream)
    canvas.save(ASSETS / "lower-thirds.png")


def call_ffmpeg(args):
    print(" ".join(str(x) for x in args))
    subprocess.run(args, check=True)


def make_slide_layouts():
    for num in range(1, 15):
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
            "drawbox=x=0:y=910:w=iw:h=170:color=0x0B0716@0.97:t=fill,"
            "drawbox=x=0:y=906:w=iw:h=3:color=0xD5AA62@0.82:t=fill,format=rgba[out]"
        )
        call_ffmpeg(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), "-filter_complex", graph, "-map", "[out]", "-frames:v", "1", str(target)])


def build_filtergraph():
    # Inputs: 0 audio, 1 interview frame (still), 2 voice-bar shape (make_voice_bars.py), 3 slide track and its mask.
    subtitle_path = str(ASSETS / "ep03-captions.ass").replace("\\", "/").replace(":", r"\:")
    bx, by, bw, bh = MASK_BOX
    graph = [
        "[1:v]fps=30,format=rgba[base]",
        f"color=c={BAR_COLOR}:s={bw}x{bh}:r=30,format=rgba[gold]",
        "[2:v]fps=30,format=gray[barshape]",
        "[gold][barshape]alphamerge[bars]",
        f"[base][bars]overlay={bx}:{by}:format=auto[withbars]",
        "[3:v:0]fps=30,format=rgba[slides]",
        "[3:v:1]fps=30,format=gray[mask]",
        "[slides][mask]alphamerge[slide_rgba]",
        "[withbars][slide_rgba]overlay=shortest=1:format=auto[composite]",
        f"[composite]subtitles='{subtitle_path}'[subbed]",
        f"[subbed]fade=t=out:st={DURATION-1.4:.3f}:d=1.4,format=yuv420p[outv]",
    ]
    return ";\n".join(graph), []


def main():
    words, ratio = make_alignment()
    cues = make_cues(words)
    write_subtitles(cues)
    rounded_label_image()
    make_slide_layouts()
    graph, _ = build_filtergraph()
    graph_path = ASSETS / "ep03-filtergraph.txt"
    graph_path.write_text(graph + "\n", encoding="utf-8")
    (ASSETS / "ep03-render-config.json").write_text(json.dumps({"duration": DURATION, "aligned_words": len(words), "script_match_ratio": ratio, "caption_count": len(cues), "scenes": SCENES}, indent=2), encoding="utf-8")
    print(f"duration={DURATION:.3f} words={len(words)} ratio={ratio:.4f} cues={len(cues)}")
    print(graph_path)


if __name__ == "__main__":
    main()
