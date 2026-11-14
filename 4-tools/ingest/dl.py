"""Robustly download the faster-whisper large-v3 model using hf_transfer."""
import os
import sys
import time
import traceback

os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"
os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = "60"

WORKDIR = r"C:\Users\user\Documents\philosphy\wonderfulJanism"
LOG = os.path.join(WORKDIR, "dl.log")
try:
    open(LOG, "w", encoding="utf-8").close()
except Exception:
    pass


def log(m):
    print(m, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(str(m) + "\n")
    except Exception:
        pass


from huggingface_hub import snapshot_download

REPO = "Systran/faster-whisper-large-v3"
log(f"[dl] starting hf_transfer download of {REPO}")
t = time.time()
try:
    p = snapshot_download(REPO, max_workers=8)
    log(f"[dl] DONE in {time.time() - t:.1f}s -> {p}")
    log("[dl] DL_DONE")
except Exception:
    log("[dl] FAILED")
    log(traceback.format_exc())
    sys.exit(1)
