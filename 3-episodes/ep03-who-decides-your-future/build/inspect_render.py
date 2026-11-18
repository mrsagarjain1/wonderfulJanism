from pathlib import Path
import re,json
p=Path(r"3-episodes/ep03-who-decides-your-future/ep03-captions.srt")
s=p.read_text(encoding='utf-8-sig')
for b in re.split(r'\n\s*\n',s):
 m=re.search(r'(\d{2}:\d{2}:\d{2},\d{3}) -->',b)
 if not m: continue
 t=m.group(1); parts=t.split(':'); sec=int(parts[0])*3600+int(parts[1])*60+float(parts[2].replace(',','.'))
 if 1450<=sec<=1485 or 1635<=sec<=1693: print(b.replace('\n',' | '))
g=Path(r"3-episodes/ep03-who-decides-your-future/build/video-assets/ep03-filtergraph.txt").read_text(encoding='utf-8')
print('graph length',len(g),'lines',len(g.splitlines()))
for i,line in enumerate(g.splitlines()): print(i,len(line),line[:200])
