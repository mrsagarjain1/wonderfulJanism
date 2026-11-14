# -*- coding: utf-8 -*-
"""Shared helpers for the script tools.

An 'episode' is a folder under 3-episodes that holds script.txt (see README.txt at the project root).
Every tool takes the episode as its first argument: a folder path, a folder name under
3-episodes, or a unique name prefix such as ep01.
"""
import re
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]      # 4-tools
ROOT = TOOLS.parent                              # project root
EPISODES = ROOT / "3-episodes"
LOGS = TOOLS / "_logs"

LABEL = re.compile(r"^([A-Za-z][\w-]*):\s")
DIRECTION = re.compile(r"^\([^)]*\)\s*")
TAG = re.compile(r"\[[^\]]*\]")
WORDS_PER_SECOND = 2.58      # measured on the Episode 1 render: 3,050 words + pauses = 1,184 s


def use_utf8():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def find_episode(arg=None):
    if arg:
        p = Path(arg)
        if p.is_dir():
            ep = p.resolve()
        else:
            names = sorted(d.name for d in EPISODES.iterdir() if d.is_dir()) if EPISODES.is_dir() else []
            hits = [n for n in names if n == arg or n.startswith(arg)]
            if len(hits) != 1:
                sys.exit(f"episode '{arg}' not found or not unique. Available: {', '.join(names)}")
            ep = EPISODES / hits[0]
    else:
        ep = Path.cwd()
    if not (ep / "script.txt").is_file():
        sys.exit(f"no script.txt in {ep}")
    return ep


def read_script(ep):
    return (ep / "script.txt").read_text(encoding="utf-8-sig")


def speech_lines(text):
    return [l for l in text.splitlines() if LABEL.match(l)]


def spoken(line):
    """The words that are voiced: no label, no (direction), no [tags]."""
    l = LABEL.sub("", line, count=1)
    l = DIRECTION.sub("", l, count=1)
    return TAG.sub(" ", l).strip()


def title_of(text):
    for l in text.splitlines():
        if l.startswith("# "):
            return l[2:].strip()
    return "Untitled"


def next_backup_path(ep, label):
    bdir = ep / "backups"
    bdir.mkdir(exist_ok=True)
    nums = []
    for p in bdir.glob("v*.txt"):
        m = re.match(r"v(\d+)", p.name)
        if m:
            nums.append(int(m.group(1)))
    n = (max(nums) + 1) if nums else 1
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", label).strip("-") or "backup"
    return bdir / f"v{n:02d}-{safe}.txt"


def report(name, lines, ep=None):
    """Print the report and keep a copy in 4-tools/_logs/<name>.log"""
    LOGS.mkdir(parents=True, exist_ok=True)
    head = f"[{name}] {ep.name}" if ep else f"[{name}]"
    body = "\n".join([head] + list(lines)) + "\n"
    (LOGS / f"{name}.log").write_text(body, encoding="utf-8")
    print(body, end="")
