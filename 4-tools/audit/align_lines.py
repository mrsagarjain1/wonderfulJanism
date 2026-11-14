# -*- coding: utf-8 -*-
"""Align Whisper's word list with the script, line by line, and report lines that were not recognised
or that run far longer than their text should. Reads build\\analyze_full_words.json.
Output: build\\align_lines.log (UTF-8)."""
import difflib
import json
import re

BASE = r"C:\Users\user\Documents\philosphy\wonderfulJanism"
SCRIPT = BASE + r"\rahasy-1-podcast-script-20min.txt"
WORDS = BASE + r"\build\analyze_full_words.json"
LOG = BASE + r"\build\align_lines.log"
out = []


def log(m=""):
    out.append(str(m))


lab = re.compile(r"^([A-Za-z][\w-]*):\s")
lines = []
for raw in open(SCRIPT, encoding="utf-8").read().splitlines():
    m = lab.match(raw)
    if not m:
        continue
    body = raw[m.end():]
    d = re.match(r"^\(([^)]*)\)\s*", body)
    direction = d.group(1) if d else ""
    if d:
        body = body[d.end():]
    pause = sum(float(x) for x in re.findall(r"\[pause\s*([0-9.]+)s\]", body))
    body = re.sub(r"\[[^\]]*\]", " ", body)
    lines.append({"label": m.group(1), "dir": direction, "text": body.strip(), "pause": pause})

tok = lambda s: re.findall(r"[a-z']+", s.lower().replace("\u2019", "'"))
st, sl = [], []
for i, ln in enumerate(lines):
    t = tok(ln["text"])
    ln["ntok"] = len(t)
    st += t
    sl += [i] * len(t)

data = json.load(open(WORDS, encoding="utf-8"))
wt, wtime = [], []
for (s, e, p, w) in data["words"]:
    for t in tok(w):
        wt.append(t)
        wtime.append((s, e))

sm = difflib.SequenceMatcher(None, st, wt, autojunk=False)
first = [None] * len(lines)
last = [None] * len(lines)
hit = [0] * len(lines)
for a, b, n in sm.get_matching_blocks():
    for k in range(n):
        li = sl[a + k]
        s, e = wtime[b + k]
        hit[li] += 1
        first[li] = s if first[li] is None else min(first[li], s)
        last[li] = e if last[li] is None else max(last[li], e)

log("script lines: %d | script tokens: %d | recognised tokens: %d | matched: %d" % (len(lines), len(st), len(wt), sum(hit)))
log("")
log("PER-LINE REPORT for lines that look wrong. 'coverage' = share of the line's English words Whisper found in order.")
log("'span' = seconds from the first to the last recognised word; 'expect' = seconds the text should take at 2.6 words/s.")
log("A line with low coverage and a long gap around it is audio Whisper could not read (gibberish or a failed render).")
log("")
flag = []
for i, ln in enumerate(lines):
    n = max(1, ln["ntok"])
    cov = hit[i] / n if ln["ntok"] else 1.0
    expect = ln["ntok"] / 2.6 + 0.4
    span = (last[i] - first[i]) if first[i] is not None else None
    # window this line occupies = from previous recognised word to next recognised word
    j = i - 1
    while j >= 0 and last[j] is None:
        j -= 1
    k = i + 1
    while k < len(lines) and first[k] is None:
        k += 1
    w0 = last[j] if j >= 0 else 0.0
    w1 = first[k] if k < len(lines) else data["words"][-1][1]
    window = w1 - w0
    bad = (ln["ntok"] >= 4 and cov < 0.6)
    long_ = (span is not None and ln["ntok"] >= 4 and span > expect * 2.0 + 1.5)
    fast = (span is not None and ln["ntok"] >= 6 and span < ln["ntok"] / 4.5)
    if bad or long_ or fast:
        flag.append(i)
        log("line %3d %-8s coverage %3.0f%%  span %s  expect %4.1f s  window %5.1f s (%.1f-%.1f) %s%s%s" % (
            i + 1, ln["label"], cov * 100, ("%5.1f s" % span) if span is not None else "  none ",
            expect, window, w0, w1, "[UNREAD] " if bad else "", "[TOO LONG] " if long_ else "", "[TOO FAST] " if fast else ""))
        log("          direction: (%s)" % ln["dir"])
        log("          text: %s" % ln["text"][:150])
log("")
log("flagged lines: %s" % [f + 1 for f in flag])

# line durations overall: biggest overshoots
log("")
log("TEN LONGEST LINES BY SPAN vs EXPECTED (any line, recognised or not)")
rows = []
for i, ln in enumerate(lines):
    if first[i] is not None and ln["ntok"] >= 3:
        rows.append(((last[i] - first[i]) / (ln["ntok"] / 2.6 + 0.4), i))
for ratio, i in sorted(rows, reverse=True)[:10]:
    log("  line %3d %-8s ratio %.2f  span %.1f s  | %s" % (i + 1, lines[i]["label"], ratio, last[i] - first[i], lines[i]["text"][:80]))

open(LOG, "w", encoding="utf-8").write("\n".join(out) + "\n")
