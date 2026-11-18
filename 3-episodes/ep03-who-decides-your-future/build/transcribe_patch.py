"""Word timings for speech the first Whisper pass skipped (so it had no captions).

The first pass (transcribe_ep03.py, vad_filter=True, default thresholds) left out two stretches of
clear speech. Transcribing a window that starts right at each stretch, with the thresholds off,
recognises them cleanly. Times are in the ORIGINAL audio, like ep03-whisper-words.json.
  37.55-58.50     Muniraj: "Well, let me begin with the ten virtues ... Because deep down,"
  1594.15-1609.65 Lina: "Let me say it back. My future isn't decided by the Lord ..."
  1638.20-1641.68 Lina: "I think I know who my first one is" (the first pass ran "for" into a long
                  "Bhagawan"; this window drops that word. "for" itself is added in make_ep03_assets.py)
Writes ep03-whisper-patch.json, which make_ep03_assets.py merges into the first pass.

Run from the workspace root:  py -3.12 3-episodes\\ep03-who-decides-your-future\\build\\transcribe_patch.py
"""
import json
import os
import subprocess
import sys
from pathlib import Path

site = Path(sys.executable).parent / "Lib" / "site-packages"
for sub in ("nvidia/cublas/bin", "nvidia/cudnn/bin", "nvidia/cuda_nvrtc/bin"):
    d = site / sub
    if d.exists():
        os.add_dll_directory(str(d))
        os.environ["PATH"] = str(d) + os.pathsep + os.environ.get("PATH", "")
import numpy as np  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402

BUILD = Path(__file__).resolve().parent
AUDIO = Path(r"C:\Users\user\Documents\philosphy\podcast\rahasya-eng\ep03\ep03.mp3")
WINDOWS = [(37.55, 58.50), (1594.15, 1609.65), (1638.20, 1641.68)]
PROMPT = "Inner Science, Lina, Muniraj, Jain philosophy, karma, Kevali, Kshamavani, the ten virtues."


def main():
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(AUDIO), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         stdout=subprocess.PIPE, check=True).stdout
    samples = np.frombuffer(raw, dtype=np.float32).copy()
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    words = []
    for a, b in WINDOWS:
        clip = samples[int(a * 16000):int(b * 16000)]
        segments, _ = model.transcribe(clip, language="en", beam_size=5, vad_filter=False, word_timestamps=True,
                                       condition_on_previous_text=False, initial_prompt=PROMPT,
                                       no_speech_threshold=None, log_prob_threshold=None, compression_ratio_threshold=None)
        for seg in segments:
            for w in seg.words or []:
                words.append({"start": round(a + w.start, 3), "end": round(a + w.end, 3), "text": w.word,
                              "probability": round(float(w.probability), 3)})
    (BUILD / "ep03-whisper-patch.json").write_text(json.dumps({"windows": WINDOWS, "words": words}, ensure_ascii=False, indent=1),
                                                   encoding="utf-8")
    print(len(words), "words:", " ".join(w["text"].strip() for w in words))


if __name__ == "__main__":
    main()
