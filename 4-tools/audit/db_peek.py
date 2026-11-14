# -*- coding: utf-8 -*-
"""Read-only peek at the two voice profiles (seed, instruct, engine) and the sampling preferences.
Prints no API keys. Output: build\\db_peek.log (UTF-8)."""
import json
import os
import re
import shutil
import sqlite3
import tempfile

SRC = r"C:\Users\user\AppData\Roaming\OmniVoice\omnivoice.db"
PREFS = r"C:\Users\user\AppData\Roaming\OmniVoice\prefs.json"
LOG = r"C:\Users\user\Documents\philosphy\wonderfulJanism\build\db_peek.log"
out = []


def log(m=""):
    out.append(str(m))


tmpdir = tempfile.mkdtemp()
dst = os.path.join(tmpdir, "ov.db")
shutil.copy2(SRC, dst)
for ext in ("-wal", "-shm"):
    if os.path.exists(SRC + ext):
        shutil.copy2(SRC + ext, dst + ext)
con = sqlite3.connect(dst)
tables = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
log("tables: " + ", ".join(tables))
for t in tables:
    if "voice" in t.lower() or "profile" in t.lower():
        cols = [r[1] for r in con.execute("pragma table_info(%s)" % t)]
        log("")
        log("TABLE %s columns: %s" % (t, ", ".join(cols)))
        for row in con.execute("select * from %s" % t):
            d = dict(zip(cols, row))
            idv = str(d.get("id", d.get("voice_id", "")))
            if idv.startswith("f739bf0b") or idv.startswith("3d2843f9"):
                keep = {}
                for k, v in d.items():
                    if re.search(r"key|token|secret|password", k, re.I):
                        continue
                    s = str(v)
                    keep[k] = s if len(s) < 160 else s[:160] + "..."
                log("  ROW " + json.dumps(keep, ensure_ascii=False))
log("")
if os.path.exists(PREFS):
    try:
        p = json.load(open(PREFS, encoding="utf-8"))
        def walk(o, path=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    walk(v, path + "." + k)
            else:
                if re.search(r"step|seed|cfg|guid|engine|voxcpm|speed|sampling|gap|trim|temperature|normal", path, re.I) and not re.search(r"key|token|secret|password", path, re.I):
                    log("  prefs%s = %s" % (path, str(o)[:100]))
        walk(p)
    except Exception as e:
        log("prefs unreadable: %r" % (e,))
open(LOG, "w", encoding="utf-8").write("\n".join(out) + "\n")
