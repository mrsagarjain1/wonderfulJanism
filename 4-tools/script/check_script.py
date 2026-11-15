# -*- coding: utf-8 -*-
"""Style check of an episode script against 1-guide/style-guide.txt.

Usage:  py -3.12 check_script.py <episode>      (e.g. ep01, or a folder path)
Levels: FAIL = fix before rendering, WARN = look at it, NOTE = information only.
A copy of the report goes to 4-tools/_logs/check_script.log
The host label is read from the script (the first speaker who is not Muniraj): Harry in ep01 and ep02, Lina in ep03 and ep04.
"""
import re
import sys
from collections import Counter

from common import (LABEL, TAG, WORDS_PER_SECOND, find_episode, read_script, report,
                    speech_lines, spoken, use_utf8)

use_utf8()
GY = "ज्ञानी"
GUEST = "Muniraj"
ep = find_episode(sys.argv[1] if len(sys.argv) > 1 else None)
text = read_script(ep)
# the host is the other speaker: the first label that is not the guest (Harry in ep01 and ep02, Lina in ep03 and ep04)
HOST = next((m.group(1) for m in map(LABEL.match, text.splitlines()) if m and m.group(1) != GUEST), "Harry")
BASE = {
    HOST: ["natural conversational tone", "natural pace", "understated"],
    GUEST: ["melodious", "soulful", "expressive voice", "natural pace"],
}
MAX_MOODS = {HOST: 2, GUEST: 3}
STRONG = {
    HOST: {"excited", "amazed", "stunned", "moved", "sighing", "soft", "awed", "mischievous", "laughing",
           "gasping", "delighted", "thrilled", "shocked", "dramatic", "shouting", "whispering"},
    GUEST: {"laughing", "delighted", "sarcastic", "mocking", "angry", "annoyed", "shouting", "excited"},
}
BANNED = [
    (r"\bchild\b", "the word 'child' (say Harry or ज्ञानी)"),
    (r"\btoday\b", "'today' (scripts must work on any day)"),
    (r"\bha[ -]?ha\b", "a loud 'Ha ha' laugh (use a soft 'Heh.')"),
    (r"\bhee", "a 'Hee' laugh"),
    (r"\b(?:gyani|jnani|gnani)\b", "ज्ञानी spelled in Latin letters"),
]
# Hindi/Sanskrit words that must be written in Devanagari, never in Latin letters.
HINDI_LATIN = set("""jalebi dharma dharm muniraj raavan ravan ravana kshama kshamavani kashay kashaya samyam sanyam
tyag tap brahma brahmacharya atma atman moksha shraman shravak jinendra tirthankar mantra pravachan mahavir
vasupujya shil sheel mithya ahimsa hinsa swadhyay aparigraha akinchanya mardav arjav shauch satya
guru swami maharaj sagar samatva samatv paryushan paryushan mitthya michhami dukkadam""".split())
FILLER = re.compile(r"\b(?:um|uh|hmm|hm|ah|you know|i mean|you see|well)\b", re.I)
FORMAL = re.compile(r"\b(?:it is|that is|do not|does not|cannot|I will|you are|we are|there is|is not|are not|I am)\b", re.I)
PAUSE = re.compile(r"^\[pause [0-9.]+s\]$")
DIR_AT_START = re.compile(r"^[A-Za-z][\w-]*:\s*\(([^()]*)\)")

all_lines = text.splitlines()
fails, warns, info = [], [], []


def fail(n, msg, l=""):
    fails.append(f"FAIL line {n}: {msg}" if n else f"FAIL: {msg}")
    if l:
        fails[-1] += f"  | {l[:70]}"


def warn(n, msg, l=""):
    warns.append(f"WARN line {n}: {msg}" if n else f"WARN: {msg}")
    if l:
        warns[-1] += f"  | {l[:70]}"


# 1. title and layout
nonempty = [(i + 1, l) for i, l in enumerate(all_lines) if l.strip()]
if not nonempty or not nonempty[0][1].startswith("# "):
    fail(1, "the first line must be '# Title'")
elif len(all_lines) > 1 and all_lines[1].strip():
    fail(2, "a blank line must follow the title")

speech = []   # (line number, label, line)
for n, l in nonempty:
    if l.startswith("# "):
        continue
    m = LABEL.match(l)
    if not m:
        fail(n, "line is not 'Name: text'", l)
    elif m.group(1) not in (HOST, GUEST):
        fail(n, f"unknown speaker '{m.group(1)}'", l)
    else:
        speech.append((n, m.group(1), l))

labels = Counter(s[1] for s in speech)
info.append(f"speech lines: {len(speech)}  {dict(labels)}")

# 2. directions, tags, banned words, Latin Hindi, address words
no_dir = []
mood_lines_empty = 0
for n, lab, l in speech:
    m = DIR_AT_START.match(l)
    rest = LABEL.sub("", l, count=1)
    if m is None:
        if rest.startswith("("):
            fail(n, "direction is not one clean (...) group", l)
        else:
            no_dir.append((n, l))
    else:
        tokens = [t.strip() for t in m.group(1).split(",")]
        base = BASE[lab]
        if tokens[: len(base)] != base:
            fail(n, f"direction does not start with the {lab} baseline: ({', '.join(base)})", l)
        moods = tokens[len(base):]
        if not moods:
            mood_lines_empty += 1
        if len(moods) > MAX_MOODS[lab]:
            warn(n, f"{len(moods)} moods (max {MAX_MOODS[lab]} for {lab})", l)
        for md in moods:
            if set(re.findall(r"[a-z]+", md.lower())) & STRONG[lab]:
                fail(n, f"mood '{md}' is too strong for {lab}", l)

    tags = TAG.findall(l)
    for t in tags:
        if not PAUSE.match(t):
            fail(n, f"bracket tag {t} (only [pause 0.4s] is allowed; the engine reads others aloud)", l)
    if tags and (not l.rstrip().endswith(tags[-1]) or len(tags) > 1):
        fail(n, "[pause] must appear once, at the very end of the line", l)

    body = spoken(l)
    if "(" in body or ")" in body:
        warn(n, "parentheses inside the spoken text", l)
    if lab == HOST and "!" in body:
        warn(n, f"exclamation mark in a {HOST} line (the host stays understated)", l)
    if len(l) >= 800:
        fail(n, f"line is {len(l)} characters (limit 800)", l)
    for pat, what in BANNED:
        if re.search(pat, body, flags=re.I):
            fail(n, f"contains {what}", l)
    latin = [w for w in re.findall(r"[A-Za-z][A-Za-z'-]*", body) if w.lower() in HINDI_LATIN]
    if latin:
        warn(n, f"Hindi word(s) in Latin letters, write them in Devanagari: {sorted(set(latin))}", l)

    if lab == GUEST:
        for mm in re.finditer(GY, body):
            i, j = mm.start(), mm.end()
            prev = body[i - 1] if i > 0 else " "
            nxt = body[j] if j < len(body) else ""
            after = body[j:].strip()
            if not (prev == " " and nxt == " " and after and after[0].isalpha()):
                fail(n, "ज्ञानी must sit inside the sentence: a word after it, no punctuation next to it", l)
        for mm in re.finditer(r"\b" + re.escape(HOST) + r"\b", body):
            i, j = mm.start(), mm.end()
            if "," in body[max(0, i - 2):i] or body[j:j + 1] == ",":
                fail(n, f"comma next to '{HOST}' (the name must flow without a break)", l)

for n, l in no_dir:
    info.append(f"line {n} has no direction (fine only when deliberate): {l[:60]}")
if mood_lines_empty:
    info.append(f"{mood_lines_empty} lines carry only the baseline direction (no extra mood)")

# 3. consecutive duplicates, runs of one speaker
for k in range(1, len(speech)):
    if speech[k][2] == speech[k - 1][2]:
        fail(speech[k][0], "same line twice in a row", speech[k][2])
runs = []   # (first line number, speaker, length)
for k, (n, lab, l) in enumerate(speech):
    if k and lab == speech[k - 1][1]:
        runs[-1][2] += 1
    else:
        runs.append([n, lab, 1])
for k, (n, lab, length) in enumerate(runs):
    limit = 10 if k == 0 else 4      # the guest introduction at the top may run long
    if length > limit:
        warn(n, f"{length} lines in a row from {lab} (limit {limit})")

# 4. numbers
def words_of(lab):
    return [len(spoken(l).split()) for _, lb, l in speech if lb == lab]

wh, wg = words_of(HOST), words_of(GUEST)
if wh:
    info.append(f"{HOST}: {len(wh)} lines | {sum(wh)} words | avg {sum(wh) / len(wh):.1f} | longest {max(wh)}")
if wg:
    avg_g = sum(wg) / len(wg)
    info.append(f"{GUEST}: {len(wg)} lines | {sum(wg)} words | avg {avg_g:.1f} | longest {max(wg)}")
    if not 15 <= avg_g <= 25:
        warn(0, f"{GUEST} averages {avg_g:.1f} words per line (target about 20)")
    for n, lb, l in speech:
        w = len(spoken(l).split())
        if lb == GUEST and w > 48:
            warn(n, f"{w} words in one {GUEST} line (target at most about 47): split it", l)
        if lb == HOST and w > 45:
            warn(n, f"{w} words in one {HOST} line (his lines stay short): split it", l)
    g_text = [spoken(l) for _, lb, l in speech if lb == GUEST]
    filler_lines = sum(1 for t in g_text if FILLER.search(t))
    ratio = filler_lines / len(g_text)
    info.append(f"{GUEST} fillers on {filler_lines} of {len(g_text)} lines ({ratio:.0%}); soft laughs 'Heh': {sum(t.count('Heh') for t in g_text)}")
    if not 0.25 <= ratio <= 0.50:
        warn(0, f"fillers on {ratio:.0%} of {GUEST}'s lines (target about a third)")
    joined = " ".join(g_text)
    contr = len(re.findall(r"\b\w+'(?:s|t|re|ll|ve|d|m)\b", joined))
    formal = len(FORMAL.findall(joined))
    info.append(f"{GUEST} contractions: {contr} | formal forms: {formal}")
    if contr and formal / contr > 0.25:
        warn(0, f"{formal} formal forms against {contr} contractions: the speech will sound stiff")

g_count = sum(l.count(GY) for _, lb, l in speech if lb == GUEST)
h_count = sum(len(re.findall(r"\b" + re.escape(HOST) + r"\b", spoken(l))) for _, lb, l in speech if lb == GUEST)
info.append(f"{GUEST} addresses the host: {HOST} {h_count} times, {GY} {g_count} times")

total_words = sum(wh) + sum(wg)
pauses = sum(float(x) for x in re.findall(r"\[pause\s*([0-9.]+)s", text))
est_min = (total_words / WORDS_PER_SECOND + pauses) / 60
info.append(f"TOTAL {total_words} words | pauses {pauses:.1f}s | about {est_min:.1f} min of audio (target 19-21 min, about 3,000 words)")
if not 2850 <= total_words <= 3150:
    warn(0, f"{total_words} words is outside 2,850-3,150 (about 20 minutes)")

out = info + [""] + fails + warns + ["", f"RESULT: {len(fails)} FAIL, {len(warns)} WARN"]
report("check_script", out, ep)
