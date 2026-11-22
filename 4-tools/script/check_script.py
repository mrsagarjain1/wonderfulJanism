# -*- coding: utf-8 -*-
"""Style check of an episode script against 1-guide/style-guide.txt.

Usage:  py -3.12 check_script.py <episode>      (e.g. ep01, or a folder path)
Levels: FAIL = fix before rendering, WARN = look at it, NOTE = information only.
A copy of the report goes to 4-tools/_logs/check_script.log
The approved host labels (Harry, Lina and Adam) are read from the script, so one-host and two-host episodes both work.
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
# Recognize the approved hosts in first-seen order; any other label remains an error rather than silently becoming a host.
KNOWN_HOSTS = {"Harry", "Lina", "Adam"}
script_labels = [m.group(1) for m in map(LABEL.match, text.splitlines()) if m]
HOSTS = list(dict.fromkeys(label for label in script_labels if label in KNOWN_HOSTS)) or ["Harry"]
SPEAKERS = set(HOSTS) | {GUEST}
BASE = {GUEST: ["melodious", "soulful", "expressive voice", "natural pace"]}
MAX_MOODS = {GUEST: 3}
STRONG = {
    GUEST: {"laughing", "delighted", "sarcastic", "mocking", "angry", "annoyed", "shouting", "excited"},
}
for host in HOSTS:
    BASE[host] = ["natural conversational tone", "natural pace", "understated"]
    MAX_MOODS[host] = 2
    STRONG[host] = {"excited", "amazed", "stunned", "moved", "sighing", "soft", "awed", "mischievous", "laughing",
                    "gasping", "delighted", "thrilled", "shocked", "dramatic", "shouting", "whispering"}
BANNED = [
    (r"\bchild\b", "the word 'child' (use a permitted address such as ज्ञानी)"),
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
    elif m.group(1) not in SPEAKERS:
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
    if lab in HOSTS and "!" in body:
        warn(n, f"exclamation mark in a {lab} line (the host stays understated)", l)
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
        for host in HOSTS:
            for mm in re.finditer(r"\b" + re.escape(host) + r"\b", body):
                i, j = mm.start(), mm.end()
                if "," in body[max(0, i - 2):i] or body[j:j + 1] == ",":
                    fail(n, f"comma next to '{host}' (the name must flow without a break)", l)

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

host_words = {host: words_of(host) for host in HOSTS}
wh = [w for words in host_words.values() for w in words]
wg = words_of(GUEST)
for host, words in host_words.items():
    if words:
        info.append(f"{host}: {len(words)} lines | {sum(words)} words | avg {sum(words) / len(words):.1f} | longest {max(words)}")
if wg:
    avg_g = sum(wg) / len(wg)
    info.append(f"{GUEST}: {len(wg)} lines | {sum(wg)} words | avg {avg_g:.1f} | longest {max(wg)}")
    if not 15 <= avg_g <= 25:
        warn(0, f"{GUEST} averages {avg_g:.1f} words per line (preferred about 20 words for natural delivery)")
    for n, lb, l in speech:
        w = len(spoken(l).split())
        if lb == GUEST and w > 48:
            warn(n, f"{w} words in one {GUEST} line (target at most about 47): split it", l)
        if lb in HOSTS and w > 45:
            warn(n, f"{w} words in one {lb} line (host lines stay short): split it", l)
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
host_counts = {
    host: sum(len(re.findall(r"\b" + re.escape(host) + r"\b", spoken(l)))
              for _, lb, l in speech if lb == GUEST)
    for host in HOSTS
}
addresses = ", ".join(f"{host} {count} times" for host, count in host_counts.items())
info.append(f"{GUEST} addresses the hosts: {addresses}, {GY} {g_count} times")

total_words = sum(wh) + sum(wg)
pauses = sum(float(x) for x in re.findall(r"\[pause\s*([0-9.]+)s", text))
est_min = (total_words / WORDS_PER_SECOND + pauses) / 60
info.append(f"TOTAL {total_words} words | pauses {pauses:.1f}s | about {est_min:.1f} min of audio (no fixed duration target)")

out = info + [""] + fails + warns + ["", f"RESULT: {len(fails)} FAIL, {len(warns)} WARN"]
report("check_script", out, ep)
