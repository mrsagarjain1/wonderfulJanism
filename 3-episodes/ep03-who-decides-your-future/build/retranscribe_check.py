import subprocess, numpy as np, sys
from faster_whisper import WhisperModel
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
p=Path(r"C:\Users\user\Documents\philosphy\podcast\rahasya-eng\ep03\ep03.mp3")
model=WhisperModel("large-v3",device="cuda",compute_type="float16")
for start,dur,lang in [(1428,64,"en"),(1636,36,"hi")]:
    cmd=["ffmpeg","-hide_banner","-loglevel","error","-ss",str(start),"-t",str(dur),"-i",str(p),"-f","f32le","-acodec","pcm_f32le","-ac","1","-ar","16000","-"]
    x=np.frombuffer(subprocess.check_output(cmd),dtype=np.float32)
    segs,info=model.transcribe(x,language=lang,word_timestamps=True,condition_on_previous_text=False,beam_size=5,vad_filter=False)
    print("\nCLIP",start,lang)
    for s in segs: print(f"{start+s.start:.2f}-{start+s.end:.2f}: {s.text}")
