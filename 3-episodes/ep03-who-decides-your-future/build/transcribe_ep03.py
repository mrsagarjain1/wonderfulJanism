import os, sys, json, time, subprocess
from pathlib import Path
site=Path(sys.executable).parent/'Lib'/'site-packages'
for sub in ('nvidia/cublas/bin','nvidia/cudnn/bin','nvidia/cuda_nvrtc/bin'):
    d=site/sub
    if d.exists():
        try:
            os.add_dll_directory(str(d)); os.environ['PATH']=str(d)+os.pathsep+os.environ.get('PATH','')
        except Exception: pass
import numpy as np
from faster_whisper import WhisperModel
root=Path(r'C:\Users\user\Documents\philosphy\wonderfulJanism\3-episodes\ep03-who-decides-your-future\build')
audio=Path(r'C:\Users\user\Documents\philosphy\podcast\rahasya-eng\ep03\ep03.mp3')
log=root/'transcribe_ep03.log'
def say(s):
    print(s,flush=True)
    with log.open('a',encoding='utf-8') as f: f.write(s+'\n')
root.mkdir(parents=True,exist_ok=True); log.write_text('',encoding='utf-8')
say('Decoding audio with ffmpeg to 16 kHz mono float32...')
cmd=['ffmpeg','-nostdin','-v','error','-i',str(audio),'-f','f32le','-ac','1','-ar','16000','-']
proc=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
if proc.returncode: raise RuntimeError(proc.stderr.decode('utf-8','ignore')[-1000:])
samples=np.frombuffer(proc.stdout,dtype=np.float32).copy()
say(f'Decoded {len(samples):,} samples ({len(samples)/16000:.1f}s). Loading faster-whisper large-v3 on CUDA...')
model=WhisperModel('large-v3',device='cuda',compute_type='float16')
say('Model ready. Transcribing audio with word timestamps.')
t0=time.time()
segments,info=model.transcribe(samples,language='en',task='transcribe',beam_size=4,vad_filter=True,vad_parameters={'min_silence_duration_ms':400},word_timestamps=True,initial_prompt='Inner Science, Lina, Muni Samatva Sagar Ji, Muniraj, Jain philosophy, karma, Kevali, Kshamavani, Purusharth, Karananuyog, Parshvanath, Kamath.')
out=[]; full=[]
for n,seg in enumerate(segments,1):
    rec={'start':float(seg.start),'end':float(seg.end),'text':seg.text.strip(),'words':[]}
    if seg.words: rec['words']=[{'start':float(w.start),'end':float(w.end),'text':w.word,'probability':float(w.probability)} for w in seg.words]
    out.append(rec); full.append(f'[{seg.start:08.2f}-{seg.end:08.2f}] {seg.text.strip()}')
    if n%50==0: say(f'Processed {n} segments through {seg.end:.1f}s')
(root/'ep03-whisper-words.json').write_text(json.dumps({'duration':float(info.duration),'language':info.language,'segments':out},ensure_ascii=False,indent=2),encoding='utf-8')
(root/'ep03-whisper-transcript.txt').write_text('\n'.join(full)+'\n',encoding='utf-8')
say(f'Done: {len(out)} segments, {info.duration:.1f}s audio in {time.time()-t0:.1f}s.')

