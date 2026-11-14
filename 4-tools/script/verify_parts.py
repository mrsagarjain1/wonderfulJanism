# -*- coding: utf-8 -*-
"""Confirm the render parts are exactly the script's speech lines, in order.

Usage:  py -3.12 verify_parts.py <episode>
"""
import re
import sys
import time

from common import find_episode, read_script, report, speech_lines, use_utf8

use_utf8()
ep = find_episode(sys.argv[1] if len(sys.argv) > 1 else None)
master = speech_lines(read_script(ep))
files = sorted((ep / "render-parts").glob("part*.txt"), key=lambda p: int(re.search(r"(\d+)", p.stem).group(1)))
out, joined = [], []
if not files:
    out.append("no part files in render-parts (run split_parts.py first)")
for p in files:
    s = speech_lines(p.read_text(encoding="utf-8-sig"))
    joined.extend(s)
    out.append(f"{p.name}: {len(s)} speech lines | written {(time.time() - p.stat().st_mtime) / 60:.1f} min ago")
out.append(f"script: {len(master)} speech lines | parts joined: {len(joined)}")
out.append(f"PARTS MATCH SCRIPT EXACTLY: {master == joined}")
out.append(f"script.txt last written {(time.time() - (ep / 'script.txt').stat().st_mtime) / 60:.1f} min ago")
report("verify_parts", out, ep)
