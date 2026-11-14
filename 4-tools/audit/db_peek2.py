# -*- coding: utf-8 -*-
"""Read-only: which sampling settings did VoiceStudio use? (settings table, newest generation_history rows, jobs)
Output: build\\db_peek2.log (UTF-8). Skips anything that looks like a key or token."""
import json
import os
import re
import shutil
import sqlite3
import tempfile

SRC = r"C:\Users\user\AppData\Roaming\OmniVoice\omnivoice.db"
LOG = r"C:\Users\user\Documents\philosphy\wonderfulJanism\build\db_peek2.log"
out = []


def log(m=""):
    out.append(str(m))


tmp = tempfile.mkdtemp()
dst = os.path.join(tmp, "ov.db")
shutil.copy2(SRC, dst)
for ext in ("-wal", "-shm"):
    if os.path.exists(SRC + ext):
        shutil.copy2(SRC + ext, dst + ext)
con = sqlite3.connect(dst)


def cols(t):
    return [r[1] for r in con.execute("pragma table_info(%s)" % t)]


log("SETTINGS rows that mention sampling")
c = cols("settings")
log("settings columns: " + ", ".join(c))
for row in con.execute("select * from settings"):
    d = dict(zip(c, row))
    blob = json.dumps(d, ensure_ascii=False)
    if re.search(r"key|token|secret|password", blob.split(":")[0], re.I):
        continue
    if re.search(r"step|guid|cfg|seed|temperature|speed|gap|trim|engine|voxcpm|sampling|normal", blob, re.I):
        k = str(d.get(c[0], ""))
        if re.search(r"key|token|secret|password", k, re.I):
            continue
        log("  " + blob[:260])

log("")
log("GENERATION_HISTORY newest 4 rows (columns and short values)")
c = cols("generation_history")
log("columns: " + ", ".join(c))
for row in con.execute("select * from generation_history order by rowid desc limit 4"):
    d = dict(zip(c, row))
    short = {}
    for k, v in d.items():
        if re.search(r"key|token|secret|password", k, re.I):
            continue
        s = str(v)
        short[k] = s if len(s) < 140 else s[:140] + "..."
    log("  " + json.dumps(short, ensure_ascii=False))

log("")
log("JOBS newest 3 rows")
c = cols("jobs")
log("columns: " + ", ".join(c))
for row in con.execute("select * from jobs order by rowid desc limit 3"):
    d = dict(zip(c, row))
    short = {}
    for k, v in d.items():
        if re.search(r"key|token|secret|password", k, re.I):
            continue
        s = str(v)
        short[k] = s if len(s) < 300 else s[:300] + "..."
    log("  " + json.dumps(short, ensure_ascii=False))
open(LOG, "w", encoding="utf-8").write("\n".join(out) + "\n")
