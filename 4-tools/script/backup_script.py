# -*- coding: utf-8 -*-
"""Copy an episode's script.txt to backups\\vNN-<label>.txt (NN = next free number).

Usage:  py -3.12 backup_script.py <episode> <label>
"""
import shutil
import sys

from common import find_episode, next_backup_path, use_utf8

use_utf8()
if len(sys.argv) < 3:
    sys.exit(__doc__)
ep = find_episode(sys.argv[1])
dst = next_backup_path(ep, sys.argv[2])
shutil.copy2(ep / "script.txt", dst)
print("backup written:", dst)
