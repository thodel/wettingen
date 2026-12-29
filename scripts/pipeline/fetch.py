"""Bilder von AA/3116 über IIIF holen (volle Grösse), wiederaufnehmbar."""
import json,subprocess,time,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
m=json.load(open('src/manifest.json')); P=[]
for i,c in enumerate(m['sequences'][0]['canvases']):
    s=c['images'][0]['resource']['service']['@id']; k=s.split('saa-AA3116_')[-1][:-4]
    P.append(dict(n=i+1,key=k,label=c['label'],w=c['width'],h=c['height'],iiif=s,canvas=c['@id']))
json.dump(P,open('pages.json','w'),indent=0)
def one(p):
    f=Path('img')/(p['key']+'.jpg')
    if f.exists(): return 0
    t=f.with_suffix('.part')
    for a in range(8):
        r=subprocess.run(['curl','-sSfL','--http1.1','-A','Mozilla/5.0','-m','300','-o',str(t),p['iiif']+'/full/full/0/default.jpg'],capture_output=True,text=True)
        if r.returncode==0 and t.stat().st_size>50000 and t.read_bytes()[-2:]==b'\xff\xd9': t.rename(f); return 0
        time.sleep(3*(a+1))
    print('FAIL',p['key'],r.stderr.strip(),flush=True); return 1
sel=P if len(sys.argv)<2 else [p for p in P if p['label'] in sys.argv[1:]]
with ThreadPoolExecutor(3) as ex: print('fehlend:',sum(ex.map(one,sel)))
