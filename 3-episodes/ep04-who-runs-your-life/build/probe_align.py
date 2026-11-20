# -*- coding: utf-8 -*-
"""Probe: align script.txt words to the Whisper piece transcription and print phrase times.

Used once to choose slide anchor times for make_ep04_assets.py.
"""
import difflib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
ASR = json.loads((BUILD / "ep04-whisper-pieces.json").read_text(encoding="utf-8"))
SCRIPT = (ROOT / "script.txt").read_text(encoding="utf-8")


def norm(token):
    token = token.lower().replace("\u2019", "'")
    return re.sub(r"[^a-z0-9]+", "", token)


def parse_script():
    tokens = []
    for line in SCRIPT.splitlines():
        match = re.match(r"^\s*(Lina|Muniraj)\s*:\s*(.*)$", line)
        if not match:
            continue
        _speaker, body = match.groups()
        body = re.sub(r"^\([^)]*\)\s*", "", body)
        body = re.sub(r"\[[^]]*\]", " ", body)
        for token in re.findall(r"[A-Za-z0-9]+(?:['\u2019][A-Za-z0-9]+)*(?:[.,?!:;]+)?", body):
            if norm(token):
                tokens.append(token)
    return tokens


def parse_asr():
    words = []
    for piece in ASR["pieces"]:
        for seg in piece["segments"]:
            for w in seg.get("words", []):
                raw = w["word"].strip()
                if norm(raw):
                    words.append({"start": float(w["start"]), "end": float(w["end"]), "text": raw, "norm": norm(raw)})
    words.sort(key=lambda w: w["start"])
    return words


def main():
    source = parse_script()
    asr = parse_asr()
    sm = difflib.SequenceMatcher(None, [norm(x) for x in source], [x["norm"] for x in asr], autojunk=True)
    aligned = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(j2 - j1):
                aligned.append({"start": asr[j1 + k]["start"], "end": asr[j1 + k]["end"], "text": source[i1 + k]})
    print(f"script words={len(source)} asr words={len(asr)} ratio={sm.ratio():.4f} aligned={len(aligned)}")

    text = " ".join(w["text"] for w in aligned)
    phrases = [
        "Welcome back to Inner Science",
        "Last time we asked",
        "who is actually running my life",
        "let's start with something simple",
        "Take a letter",
        "behind every action there's a purpose",
        "picture this",
        "stay the doer",
        "whatever I do, I worship the Lord",
        "royalties",
        "his teaching forbids it",
        "What's a forged document",
        "do we put it all on the Lord's head",
        "the part of our scriptures",
        "give me zero",
        "the practicals",
        "liking some people and disliking others",
        "planets and stars",
        "please that god",
        "slip Him a little bribe",
        "there's a tender",
        "A PA, a personal assistant",
        "people come to us monks",
        "the pandemic",
        "fire and ice",
        "sour tamarind",
        "blacken my own face",
        "the mirror shows the soot",
        "the holy man as PA",
        "the theory of karma",
        "Stop blaming",
        "the headache",
        "He's a mirror",
        "the soot on my face",
        "Episode 5",
    ]
    for phrase in phrases:
        key = " ".join(norm(x) for x in phrase.split())
        hay = " ".join(norm(w["text"]) for w in aligned)
        # word-level search
        pwords = phrase.split()
        n = len(pwords)
        found = None
        for i in range(0, len(aligned) - n + 1):
            if all(norm(aligned[i + k]["text"]) == norm(pwords[k]) for k in range(n)):
                found = (aligned[i]["start"], aligned[i + n - 1]["end"])
                break
        if found:
            print(f"{found[0]:8.2f}-{found[1]:8.2f}  {phrase}")
        else:
            print(f"     --- not found: {phrase}  (in text: {key in hay})")


if __name__ == "__main__":
    main()
