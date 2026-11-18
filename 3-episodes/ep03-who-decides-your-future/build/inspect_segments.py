import json
p=r"3-episodes/ep03-who-decides-your-future/build/ep03-whisper-words.json"
d=json.load(open(p,encoding='utf-8'))
for s in d['segments']:
    if s['start']>450:
        print(f"{s['start']:7.1f}-{s['end']:7.1f} {s['text']}")
