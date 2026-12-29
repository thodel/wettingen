"""merge.py WORKDIR: Rohlesungen (out.jsonl) + Zeilenlagen -> data/pages.jsonl. Koordinaten in 1/10000 der Bildbreite."""
import json,re,sys
from pathlib import Path
W=Path(sys.argv[1]); P=json.load(open(W/'pages.json')); raw={}
for f in ('out.jsonl','fix.jsonl','fix2.jsonl'):
    if (W/f).exists():
        for l in open(W/f): r=json.loads(l); raw[r['key']]=r
def thin(b,n=6): return b if len(b)<=n else [b[round(i*(len(b)-1)/(n-1))] for i in range(n)]
bad=[]; out=[]
for p in P:
    r=raw.get(p['key']); rows=[]; w,h=p['w'],p['h']; q=lambda x,y:[round(x*1e4/w),round(y*1e4/w)]
    if r and r['raw'].strip()!='LEER':
        gw,gh,sp,L=r['geo']; f=w/gw; used=set()
        for s in r['raw'].strip().split('\n'):
            m=re.fullmatch(r'\s*([\d+ ]+|[\d.]+,[\d.]+,[\d.]+,[\d.]+)\s*\|\s*([hstmfpz])\s*\|\s?(.*?)\s*',s)
            if not m:
                if s.strip(): bad.append((p['key'],s))
                continue
            a,k,t=m.groups(); g=[]
            if ',' in a:
                x0,y0,x1,y1=(lambda v:[z/(1 if max(v)<=1 else 1000) for z in v])([float(z) for z in a.split(',')]); g=[[*q(x0*w,y0*h),*q(x1*w,y0*h),*q(x1*w,y1*h),*q(x0*w,y1*h)]]
            else:
                for n in a.split('+'):
                    n=int(n)
                    if not 1<=n<=len(L): bad.append((p['key'],s)); continue
                    if n in used: bad.append((p['key'],'doppelt: '+s))
                    used.add(n); b=[(x*f,y*f) for x,y in thin(L[n-1]['base'])]; u=sp*f
                    g.append([v for x,y in b for v in q(x,max(0,y-.72*u))]+[v for x,y in b[::-1] for v in q(x,min(h,y+.28*u))])
            if k=='m': t=re.sub(r'^[Cc]oll(\([a-z]+\))?( ?[./])?$','coll(ationatum)',t)  # Prüfvermerk des Schreibers, Auflösung vereinheitlicht
            t=t.replace('(veredissi)','(verendissi)')
            rows.append(dict(k=k,t=t,g=g))
    out.append(dict(key=p['key'],label=p['label'],iiif=p['iiif'],canvas=p['canvas'],w=w,h=h,read=bool(r),lines=rows))
o=Path(__file__).parents[2]/'data/pages.jsonl'; o.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in out))
print(len(out),'Seiten,',sum(bool(x['lines']) for x in out),'mit Text,',sum(len(x['lines']) for x in out),'Zeilen,',sum(len(l['t']) for x in out for l in x['lines']),'Zeichen; Auffälliges:',len(bad))
for b in bad[:40]: print(b)
