# -*- coding: utf-8 -*-
"""Split an episode script into text-only render parts, so a crash costs one part and not the whole render.

Usage:
  py -3.12 split_parts.py <episode>                         4 parts of about equal length, cut where Harry starts a turn
  py -3.12 split_parts.py <episode> --parts 3
  py -3.12 split_parts.py <episode> --markers "phrase one|phrase two|phrase three"
      each phrase is text from the FIRST line of a new part (use it to cut at a natural section break)
Writes <episode>\\render-parts\\part1.txt ... partN.txt  (script.txt is not changed).
"""
import argparse
import sys

from common import (WORDS_PER_SECOND, find_episode, read_script, report, speech_lines, spoken,
                    title_of, use_utf8)

use_utf8()
ap = argparse.ArgumentParser()
ap.add_argument("episode")
ap.add_argument("--parts", type=int, default=4)
ap.add_argument("--markers", default="")
args = ap.parse_args()

ep = find_episode(args.episode)
text = read_script(ep)
lines = speech_lines(text)
title = title_of(text)
words = [len(spoken(l).split()) for l in lines]
total = sum(words)

if args.markers:
    starts = [0]
    for ph in [p.strip() for p in args.markers.split("|") if p.strip()]:
        idx = next((i for i, l in enumerate(lines) if ph in l), None)
        if idx is None:
            sys.exit(f"marker not found in any speech line: {ph}")
        starts.append(idx)
    if starts != sorted(set(starts)):
        sys.exit("markers must appear in script order, one per new part")
else:
    n = max(1, args.parts)
    cum = [0]
    for w in words:
        cum.append(cum[-1] + w)
    starts = [0]
    for k in range(1, n):
        ideal = total * k / n
        best = min((i for i in range(starts[-1] + 1, len(lines))),
                   key=lambda i: abs(cum[i] - ideal) + (0 if lines[i].startswith("Harry:") else 40))
        starts.append(best)
starts.append(len(lines))

parts_dir = ep / "render-parts"
parts_dir.mkdir(exist_ok=True)
count = len(starts) - 1
stale = [p.name for p in parts_dir.glob("part*.txt") if p.stem[4:].isdigit() and int(p.stem[4:]) > count]
if stale:
    sys.exit(f"render-parts already holds {stale}; move them to backups first, then run again")

out = [f"title: {title} | speech lines: {len(lines)} | words: {total}"]
for k in range(count):
    chunk = lines[starts[k]:starts[k + 1]]
    w = sum(words[starts[k]:starts[k + 1]])
    head = f"# {title} (part {k + 1} of {count})"
    (parts_dir / f"part{k + 1}.txt").write_text(head + "\n\n" + "\n".join(chunk) + "\n", encoding="utf-8")
    out.append(f"part{k + 1}: {len(chunk)} lines | {w} words | about {w / WORDS_PER_SECOND / 60:.1f} min")
    out.append(f"    starts: {spoken(chunk[0])[:70]}")
    out.append(f"    ends:   {spoken(chunk[-1])[-70:]}")
report("split_parts", out, ep)
