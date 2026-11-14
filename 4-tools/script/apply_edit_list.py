# -*- coding: utf-8 -*-
"""Apply a list of text edits to an episode's script.txt.

Usage:  py -3.12 apply_edit_list.py <episode> <edits file> <log file>
Edit line formats (lines starting with # are comments):
    old ==> new          the old text must occur exactly once
    ALL: old ==> new     every occurrence is replaced (at least one must exist)
In `old` and `new`, <<NL>> becomes a line break; in `new`, {HOST} becomes the host label (the label of the first speech line).
To delete a line, put <<NL>> and the whole line in `old` and leave `new` empty.
An edit that is already applied is skipped. The file keeps its line endings (CRLF or LF); nothing is written if
the endings would become mixed. Before anything is written, the old script is copied to backups\\vNN-before-<edits name>.txt
"""
import re
import shutil
import sys

from pathlib import Path

from common import find_episode, next_backup_path, use_utf8

use_utf8()
if len(sys.argv) < 4:
    sys.exit(__doc__)
ep = find_episode(sys.argv[1])
SRC = ep / "script.txt"
edits_path, log_path = sys.argv[2], sys.argv[3]
out = []

text = open(SRC, encoding="utf-8", newline="").read()
m = re.search(r"^([A-Za-z][\w-]*):\s", text, flags=re.M)
host = m.group(1) if m else "Host"
out.append("episode: %s | host label: %s | lines before: %d" % (ep.name, host, text.count("\n")))
original = text
nl = "\r\n" if "\r\n" in text else "\n"      # keep whatever line ending the file already uses

applied = skipped = failed = 0
for raw in open(edits_path, encoding="utf-8-sig").read().splitlines():
    if not raw.strip() or raw.startswith("#"):
        continue
    mode = "ONE"
    if raw.startswith("ALL: "):
        mode, raw = "ALL", raw[5:]
    if " ==> " not in raw:
        out.append("BAD EDIT LINE: " + raw[:70])
        failed += 1
        continue
    old, new = raw.split(" ==> ", 1)
    old = old.replace("<<NL>>", nl)
    new = new.replace("<<NL>>", nl).replace("{HOST}", host)
    done = (new in text) if old in new else (old not in text and new in text)
    if done:
        skipped += 1
        out.append("already applied: " + new[:60].replace("\r\n", " / "))
        continue
    n = text.count(old)
    if (mode == "ONE" and n != 1) or (mode == "ALL" and n < 1):
        failed += 1
        out.append("FAILED (%d matches): %s" % (n, old[:80]))
        continue
    text = text.replace(old, new) if mode == "ALL" else text.replace(old, new, 1)
    applied += 1
    out.append("ok (%s, %d): %s" % (mode, n, new[:70].replace("\r\n", " / ")))

stray = (text.count("\n") - text.count("\r\n")) if nl == "\r\n" else text.count("\r")
if stray:
    out.append("ABORTED: %d stray line-ending characters would be written; file not changed" % stray)
elif text == original:
    out.append("nothing to write (no change)")
else:
    bk = next_backup_path(ep, "before-" + Path(edits_path).stem)
    shutil.copy2(SRC, bk)
    out.append("backup: " + bk.name)
    open(SRC, "w", encoding="utf-8", newline="").write(text)
    out.append("written | lines after: %d" % text.count("\n"))
out.append("applied=%d skipped=%d failed=%d" % (applied, skipped, failed))
open(log_path, "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out))
