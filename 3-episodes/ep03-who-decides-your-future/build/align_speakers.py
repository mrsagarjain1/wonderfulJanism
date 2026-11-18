import json,re,difflib
from pathlib import Path
root=Path(r'C:\Users\user\Documents\philosphy\wonderfulJanism\3-episodes\ep03-who-decides-your-future\build')
script=Path(r'C:\Users\user\Documents\philosphy\wonderfulJanism\3-episodes\ep03-who-decides-your-future\script.txt')
raw=json.loads((root/'ep03-whisper-words.json').read_text(encoding='utf-8'))
def norm(s):
    s=s.lower().replace('’',"'")
    return re.sub(r'[^a-z0-9]+','',s)
script_words=[]; script_speakers=[]
for line in script.read_text(encoding='utf-8').splitlines():
    m=re.match(r'^\s*(Lina|Muniraj)\s*:\s*(.*)$',line)
    if not m: continue
    speaker=m.group(1)
    text=re.sub(r'^\([^)]*\)\s*','',m.group(2))
    text=re.sub(r'\[[^\]]*\]',' ',text)
    for token in re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*",text):
        n=norm(token)
        if n: script_words.append(n); script_speakers.append(speaker)
asr_words=[]; asr_times=[]
for seg in raw['segments']:
  for w in seg['words']:
    n=norm(w['text'])
    if n:
      asr_words.append(n); asr_times.append((w['start'],w['end'],w['text']))
sm=difflib.SequenceMatcher(None,script_words,asr_words,autojunk=True)
labels=[None]*len(asr_words)
for tag,i1,i2,j1,j2 in sm.get_opcodes():
    if tag=='equal':
      for k in range(j2-j1): labels[j1+k]=script_speakers[i1+k]
    elif tag=='replace' and j2>j1 and i2>i1:
      span=j2-j1; src=i2-i1
      for k in range(span): labels[j1+k]=script_speakers[min(i2-1,i1+(k*src//span))]
    elif tag=='insert' and j2>j1:
      # Inserted transcript words stay with the surrounding voice until the next aligned turn.
      prev=next((labels[q] for q in range(j1-1,-1,-1) if labels[q]),None)
      foll=next((script_speakers[q] for q in range(i1,len(script_speakers))),None)
      val=prev or foll or 'Muniraj'
      for q in range(j1,j2): labels[q]=val
# Fill any remaining unmatched words from the nearest labeled word.
for i,v in enumerate(labels):
  if v is None:
    left=next((labels[j] for j in range(i-1,-1,-1) if labels[j]),None)
    right=next((labels[j] for j in range(i+1,len(labels)) if labels[j]),None)
    labels[i]=left or right or 'Muniraj'
# Runs of active speaker by timestamp; merge micro-pauses under 350 ms and discard runs shorter than 280 ms.
runs=[]
for i,(lab,(st,en,txt)) in enumerate(zip(labels,asr_times)):
  if not runs or runs[-1]['speaker']!=lab or st-runs[-1]['end']>0.7:
    runs.append({'start':st,'end':en,'speaker':lab,'words':1})
  else:
    runs[-1]['end']=en; runs[-1]['words']+=1
for i in range(1,len(runs)-1):
  if runs[i]['end']-runs[i]['start']<0.45 and runs[i-1]['speaker']==runs[i+1]['speaker']:
    runs[i-1]['end']=runs[i+1]['end']; runs[i-1]['words']+=runs[i]['words']+runs[i+1]['words']; runs[i+1]['drop']=True
runs=[r for r in runs if not r.get('drop')]
(root/'ep03-speaker-intervals.json').write_text(json.dumps(runs,ensure_ascii=False,indent=2),encoding='utf-8')
with (root/'ep03-speaker-runs.txt').open('w',encoding='utf-8') as f:
  for r in runs: f.write(f"{r['start']:8.2f}-{r['end']:8.2f} {r['speaker']:8s} words={r['words']}\n")
print('script words',len(script_words),'asr words',len(asr_words),'ratio',round(sm.ratio(),4),'matched equal tokens',sum(1 for x in labels if x))
print('runs',len(runs),'first runs:')
print('\n'.join((root/'ep03-speaker-runs.txt').read_text(encoding='utf-8').splitlines()[:25]))
print('late runs:')
print('\n'.join((root/'ep03-speaker-runs.txt').read_text(encoding='utf-8').splitlines()[-20:]))
