# -*- coding: utf-8 -*-
"""Script <-> Whisper alignment for the ep09 video. Shared by the audit, the captions and the slide anchors.

script.txt holds Devanagari terms inside the English sentences. The voice speaks them in Hindi, and the
captions must show them in Roman letters, so every term goes through TERMS below first (an unknown
Devanagari character raises an error instead of slipping through). The spellings match the ep09 deck
(Parmatma, Kashay, Paap, Hinsa, Jhooth, Chori, Kushil, Parigraha, purusharth, Ashrav, Karma bandh, Moh, dharma, narak ...).

make_alignment() matches the script words (the caption text) to the Whisper words (the timing):
  equal    same word: the Whisper time
  replace  Whisper heard something else (Hindi terms, numbers): script words take the times of the same stretch
  delete   script word Whisper did not hear: a short run (up to 3 words) is squeezed between its neighbours,
           a longer run is left out and listed as 'missing' for the audit
  insert   Whisper word that is not in the script: dropped from the captions and listed for the audit

Afterwards snap_onsets() starts a word where the voice does when Whisper stretched it back over a pause.
"""
import difflib
import json
import re
import subprocess
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
SCRIPT_PATH = ROOT / "script.txt"
ASR_PATH = BUILD / "ep09-whisper-pieces.json"
PATCH_PATH = BUILD / "ep09-asr-patch.json"     # words the piece-wise pass left out (make_asr_patch.py)
AUDIO = Path(r"C:\Users\user\Documents\philosphy\podcast\rahasya-eng\ep09\ep09.mp3")  # the audio every video step reads

# (Devanagari, Roman, proper).  proper=True keeps its capitals; otherwise the term is lower case inside a
# sentence and capitalised at the start of one.
TERMS = [
    ("भगवान महावीर स्वामी की जय", "Bhagwan Mahavir Swami ki jai", True),
    ("आचार्य श्री विशुद्ध सागर जी महाराज की जय", "Acharya Shri Vishuddh Sagar Ji Maharaj ki jai", True),
    ("तत्त्वार्थ सूत्र", "Tattvartha Sutra", True),
    ("धर्म and अधर्म", "Dharm and Adharm", True),
    ("अधर्म द्रव्य", "Adharm Dravya", True),
    ("धर्म द्रव्य", "Dharm Dravya", True),
    ("संसार चक्र", "Sansar Chakra", True),
    ("परम उपकार", "param upkar", False),
    ("सर्वज्ञ प्रभु", "sarvagya prabhu", False),
    ("केवली प्रभु", "kevali prabhu", False),
    ("भरत क्षेत्र", "Bharat Kshetra", True),
    ("जम्बूद्वीप", "Jambudvip", True),
    ("मध्यलोक", "Madhyalok", True),
    ("मुनिराज", "Muniraj", True),
    ("सागर", "Sagar", True),
    ("अधर्म", "Adharm", True),
    ("जीव", "Jiv", True),
    ("पुद्गल", "Pudgal", True),
    ("आकाश", "Akash", True),
    ("काल", "Kaal", True),
    ("संसार", "sansar", False),
    ("परमात्मा", "parmatma", False),     # the ep09 deck writes Parmatma on slide 2 (slide 14 has Paramatma); earlier episodes' captions say parmatma
    ("परमाणु", "paramanu", False),
    ("राग", "raag", False),
    ("द्वेष", "dvesh", False),
    ("अरिहंत", "arihant", False),
    ("केवलज्ञान", "kevalgyan", False),
    ("केवली", "kevali", False),
    ("ज्ञानी", "gyani", False),
    ("परिणमन", "parinaman", False),
    ("मुक्ति", "mukti", False),
    ("कर्म", "karma", False),
    ("पर्याय", "paryay", False),
    ("तिर्यंच", "tiryanch", False),
    ("गति", "gati", False),
    ("धर्म", "dharma", False),            # ep09's deck writes dharma (slide 12); the ep06 phrases above keep Dharm for the dravya
    ("आगम", "agam", False),
    ("जिनागम", "jinagam", False),
    ("सर्वज्ञ", "sarvagya", False),
    ("जिनेंद्र", "jinendra", False),
    ("सूत्र", "sutra", False),
    ("देव", "dev", False),
    # --- ep06 additions (Where Do We Live) ---
    ("महावीर भगवान की जय", "Mahavir Bhagwan ki jai", True),
    ("उत्पादव्ययध्रौव्ययुक्तं सत्", "Utpada Vyaya Dhrauvya Yuktam Sat", True),
    ("आकाशस्यावगाहः", "Akashasyavagahah", True),
    ("तीर्थ क्षेत्र", "tirth kshetra", False),
    ("तीन लोक", "teen lok", False),
    ("घनोदधिवात", "ghanodadhivata", False),
    ("घनवात", "ghanavata", False),
    ("तनुवात", "tanuvata", False),
    ("वातवलय", "vatavalaya", False),
    ("कुंडली", "kundali", False),
    ("महाराज", "Maharaj", True),
    ("बोलिए", "Boliye", True),
    ("भगवान", "Bhagwan", True),
    ("गर्भ", "garbha", False),
    ("भाव", "bhav", False),
    # --- ep07 additions (Who Writes Your Future?); spelled as the deck spells them (Swatantra, Purusharth, Hinsa, Jhooth,
    # Chori, Kushil, Parigraha, Mahavir) and as earlier episodes spell paramatma and kevalgyan ---
    ("केवल ज्ञान", "kevalgyan", False),
    ("महावीर", "Mahavir", True),
    ("ईश्वर", "Ishwar", True),
    ("करुणा", "karuna", False),
    ("भक्त", "bhakt", False),
    ("वात्सल्य", "vatsalya", False),
    ("प्रारब्ध", "prarabdh", False),
    ("पुण्य", "punya", False),
    ("पाप", "paap", False),
    ("दर्पणवत", "darpanvat", False),
    ("अंश", "ansh", False),
    ("स्वतंत्र", "swatantra", False),
    ("दर्शन", "darshan", False),
    ("हिंसा", "hinsa", False),
    ("झूठ", "jhooth", False),
    ("चोरी", "chori", False),
    ("कुशील", "kushil", False),
    ("परिग्रह", "parigraha", False),
    ("आत्मा", "atma", False),
    ("पुरुषार्थ", "purusharth", False),
    ("सत्य", "satya", False),
    ("प्रवचन", "pravachan", False),
    # --- ep08 additions (Who Keeps the Wheel Turning?); the deck wrote Sangati, Guru, Siddha Shila and the four births as
    # Dev, Narak, Tiryanch and Manushya; a sentence-initial term is capitalised by _term_sub ---
    ("सिद्ध शिला", "Siddha Shila", True),
    ("संगति", "sangati", False),
    ("गुरु", "guru", False),
    ("नरक", "narak", False),
    ("मनुष्य", "manushya", False),
    ("कषाय", "kashay", False),
    # --- ep09 additions (What Feeds the Fire?); spelled as the deck spells them (Kashay, Paap, Hinsa, Jhooth, Chori, Kushil,
    # Parigraha, Ashrav, Karma bandh, Moh, narak). The deck has no Roman spelling for the senses or for moksha, so they take
    # the usual ones ---
    ("इंद्रियां", "indriyan", False),
    ("मोक्ष", "moksha", False),
    ("आश्रव", "ashrav", False),
    ("कर्म बंध", "karma bandh", False),
    ("बंध", "bandh", False),
    ("मोह", "moh", False),
]
_LOOKUP = {dev: (roman, proper) for dev, roman, proper in TERMS}
_TERM_RE = re.compile("|".join(re.escape(dev) for dev, _r, _p in sorted(TERMS, key=lambda t: -len(t[0]))))
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_OPENERS = " \"'\u201c\u2018(["


def _term_sub(match):
    roman, proper = _LOOKUP[match.group(0)]
    if proper:
        return roman
    before = match.string[:match.start()].rstrip(_OPENERS)
    starts_sentence = (not before) or before[-1] in ".?!"
    return (roman[0].upper() if starts_sentence else roman[0].lower()) + roman[1:]


def romanize(text):
    """Devanagari terms -> Roman letters. Raises if a Devanagari character is left over."""
    text = text.replace("\u0964", ".").replace("\u0965", ".")
    text = _TERM_RE.sub(_term_sub, text)
    left = _DEVANAGARI.search(text)
    if left:
        raise ValueError("Devanagari not in TERMS near: " + text[max(0, left.start() - 30):left.start() + 30])
    return text


def norm(token):
    token = token.lower().replace("\u2019", "'")
    return re.sub(r"[^a-z0-9]+", "", token)


TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:['\u2019\-][A-Za-z0-9]+)*(?:[.,?!:;]+)?")
LINE_RE = re.compile(r"^\s*(Harry|Muniraj)\s*:\s*(.*)$")


def parse_script():
    """-> {'lines': [...], 'tokens': [...], 'speakers': [...], 'line_of': [...]}"""
    lines, tokens, speakers, line_of = [], [], [], []
    for file_line, raw in enumerate(SCRIPT_PATH.read_text(encoding="utf-8").splitlines(), 1):
        match = LINE_RE.match(raw)
        if not match:
            continue
        speaker, body = match.groups()
        body = re.sub(r"^\([^)]*\)\s*", "", body)
        body = re.sub(r"\[[^]]*\]", " ", body)
        body = romanize(body)
        first = len(tokens)
        found = [t for t in TOKEN_RE.findall(body) if norm(t)]
        if found and found[-1][-1].isalnum():
            # a spoken line that ends without punctuation (the Hindi sign-off) still ends a sentence on screen
            found[-1] += "."
            body = body.rstrip() + "."
        for token in found:
            tokens.append(token)
            speakers.append(speaker)
            line_of.append(len(lines))
        lines.append({"n": len(lines), "file_line": file_line, "speaker": speaker, "text": " ".join(body.split()),
                      "first": first, "count": len(tokens) - first})
    return {"lines": lines, "tokens": tokens, "speakers": speakers, "line_of": line_of}


def parse_asr(drop=None):
    """-> (words, segments). words: start, end, text, norm, sorted by start. drop(start, end) -> True removes a word."""
    data = json.loads(ASR_PATH.read_text(encoding="utf-8"))
    patch = json.loads(PATCH_PATH.read_text(encoding="utf-8")) if PATCH_PATH.exists() else {"remove": [], "add": []}
    removed = [(float(lo), float(hi)) for lo, hi in patch["remove"]]
    words, segments = [], []
    for piece in data["pieces"]:
        for seg in piece["segments"]:
            segments.append(seg)
            for w in seg.get("words", []):
                raw = w["word"].strip()
                if not norm(raw):
                    continue
                start, end = float(w["start"]), float(w["end"])
                if any(lo <= start < hi for lo, hi in removed):
                    continue
                if drop and drop(start, end):
                    continue
                words.append({"start": start, "end": end, "text": raw, "norm": norm(raw)})
    for w in patch["add"]:
        raw = w["word"].strip()
        if norm(raw):
            words.append({"start": float(w["start"]), "end": float(w["end"]), "text": raw, "norm": norm(raw)})
    words.sort(key=lambda w: w["start"])
    return words, segments


HOP = 0.02                # seconds per frame of speech_frames()
SPEECH_DB = -45.0         # a frame above this level (dBFS) is voice; the pauses between lines sit below -55 dB
_VOICE = None


def speech_frames():
    """-> bool array with one entry per 20 ms of AUDIO: True where the voice is on (4 frames in a row above -45 dBFS)."""
    global _VOICE
    if _VOICE is None:
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(AUDIO), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"]
        x = np.frombuffer(subprocess.run(cmd, stdout=subprocess.PIPE, check=True).stdout, dtype=np.float32)
        n = int(HOP * 16000)
        frames = len(x) // n
        rms = np.sqrt((x[:frames * n].reshape(frames, n) ** 2).mean(axis=1))
        loud = 20 * np.log10(rms + 1e-9) > SPEECH_DB
        voice = np.zeros(frames, dtype=bool)
        for i in np.flatnonzero(np.lib.stride_tricks.sliding_window_view(loud, 4).all(axis=1)):
            voice[i:i + 4] = True
        _VOICE = voice
    return _VOICE


def snap_onsets(items):
    """Start a word where the voice does, if Whisper put its start earlier. -> number of words moved.

    After a pause Whisper stretches the first word back over the silence ("And" is 804.04-805.08 s, the voice comes
    in at 804.95 s), so its caption shows up to a second before the speech. A word that starts in silence, with the
    voice coming in inside the word's own span (or within 0.1 s after it), now starts 40 ms ahead of that onset. A
    word that starts while the voice is on, or whose span holds no voice, keeps Whisper's time (so nothing is ever
    moved to a later sentence).
    """
    voice = speech_frames()
    moved = 0
    for it in items:
        i0 = int(it["start"] / HOP)
        if voice[i0:i0 + 4].any():
            continue
        # Whisper often ends the stretched word right where the voice comes in, so the onset may sit a few
        # hundredths past the word's end; 0.1 s is the most that counts as "inside the word"
        last = min(len(voice), int((it["end"] + 0.1) / HOP))
        j = i0
        while j < last and not voice[j]:
            j += 1
        onset = j * HOP
        if j < last and onset - it["start"] > 0.08:
            it["start"] = onset - 0.04
            it["end"] = max(it["end"], it["start"] + 0.12)
            moved += 1
    # The mirror case: Whisper puts the first word of a line LATE ("Now," at 448.04 s, the voice comes in at 447.70 s and
    # the next word only after a 0.9 s pause). A word that starts inside a stretch of voice that began 0.2-1.0 s before it,
    # when no earlier word reaches back into that stretch, starts where the voice does.
    prev_end = 0.0
    for it in items:
        i0 = int(it["start"] / HOP)
        if 0 <= i0 < len(voice) and voice[i0]:
            j = i0
            while j > 0 and voice[j - 1]:
                j -= 1
            onset = j * HOP
            if 0.2 < it["start"] - onset < 1.0 and onset > prev_end + 0.1:
                it["start"] = onset - 0.04
                moved += 1
        prev_end = max(prev_end, it["end"])
    # The tail case: Whisper puts the first word of a line on the tail of the previous line's voice ("And" at 362.60 s, the
    # voice of the line before stops at 362.68 s and the new line comes in at 363.40 s), so the caption shows up early and
    # overlaps the one before. A line's first word that starts inside a stretch of voice which began before the previous
    # word ended, where that stretch stops before the word does and the voice comes in again within 0.1 s after the word's
    # end, starts at that next onset.
    before = None
    for it in items:
        if before is not None and it["line"] != before["line"]:
            i0 = int(it["start"] / HOP)
            if 0 <= i0 < len(voice) and voice[i0]:
                j = i0
                while j > 0 and voice[j - 1]:
                    j -= 1
                k = i0
                while k < len(voice) and voice[k]:
                    k += 1
                if j * HOP <= before["end"] + 0.02 and k * HOP < it["end"]:
                    last = min(len(voice), int((it["end"] + 0.1) / HOP))
                    m = k
                    while m < last and not voice[m]:
                        m += 1
                    onset = m * HOP
                    if m < last and onset - it["start"] > 0.08:
                        it["start"] = onset - 0.04
                        it["end"] = max(it["end"], it["start"] + 0.12)
                        moved += 1
        before = it
    return moved


def make_alignment(drop=None, snap=True):
    """-> dict(items, ratio, inserts, missing, script, asr, segments, snapped)

    items: one per script word kept, in script order: start, end, text, speaker, line (script line number), kind.
    snap=False keeps Whisper's start times as they are (no onset snapping against the audio).
    """
    script = parse_script()
    asr, segments = parse_asr(drop)
    a = [norm(t) for t in script["tokens"]]
    b = [w["norm"] for w in asr]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=True)

    items, inserts, missing = [], [], []

    def add(i, start, end, kind):
        items.append({"start": start, "end": end, "text": script["tokens"][i], "speaker": script["speakers"][i],
                      "line": script["line_of"][i], "kind": kind, "token": i})

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                w = asr[j1 + k]
                add(i1 + k, w["start"], w["end"], "equal")
        elif tag == "replace":
            n_src, n_asr = i2 - i1, j2 - j1
            if n_asr >= n_src:
                picks = [round(k * (n_asr - 1) / max(1, n_src - 1)) for k in range(n_src)]
                for k, p in enumerate(picks):
                    w = asr[j1 + p]
                    add(i1 + k, w["start"], w["end"], "replace")
            else:
                first, last = asr[j1], asr[j2 - 1]
                span = max(0.01, last["end"] - first["start"])
                for k in range(n_src):
                    add(i1 + k, first["start"] + span * k / n_src, first["start"] + span * (k + 1) / n_src, "replace")
        elif tag == "delete":
            n_src = i2 - i1
            if n_src <= 3 and items and j1 < len(asr):
                lo = items[-1]["end"]
                hi = max(lo + 0.03 * n_src, asr[j1]["start"])
                for k in range(n_src):
                    add(i1 + k, lo + (hi - lo) * k / n_src, lo + (hi - lo) * (k + 1) / n_src, "interp")
            else:
                for i in range(i1, i2):
                    missing.append(i)
        elif tag == "insert":
            inserts.append((j1, j2))

    snapped = snap_onsets(items) if snap else 0

    # script order is the caption order; times must never run backwards
    prev = 0.0
    for it in items:
        it["start"] = max(it["start"], prev)
        it["end"] = max(it["end"], it["start"] + 0.01)
        prev = it["start"]
    return {"items": items, "ratio": sm.ratio(), "inserts": inserts, "missing": missing,
            "script": script, "asr": asr, "segments": segments, "snapped": snapped}
