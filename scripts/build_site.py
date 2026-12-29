"""Baut site/data/ aus data/pages.jsonl. Nur Standardbibliothek."""
import json,re,shutil
from collections import Counter
from pathlib import Path
R=Path(__file__).resolve().parents[1]; D=R/'site/data'; shutil.rmtree(D,ignore_errors=True); (D/'p').mkdir(parents=True)
P=[json.loads(l) for l in open(R/'data/pages.jsonl')]
plain=lambda t: re.sub(r'\s*\[\?\]','',re.sub(r'~~.*?~~','',t)).replace('(','').replace(')','').replace('^','').strip()
def join(ts):
    s=''
    for t in ts: s=s[:-1]+t if re.search(r'\w-$',s) else (s+' '+t).strip()
    return re.sub(r'\s+',' ',s)
RV=dict(i=1,j=1,v=5,x=10,l=50,c=100)
def val(s):
    a=[RV[c] for c in s.lower() if c in RV]; return sum(-x if i+1<len(a) and x<a[i+1] else x for i,x in enumerate(a))
def rom(n):
    o=''
    for v,z in ((100,'c'),(90,'lxxxx'),(50,'l'),(40,'xxxx'),(10,'x'),(9,'ix'),(5,'v'),(4,'iiij'),(1,'i')):
        while n>=v: o+=z; n-=v
    return o
# alte Blattzahl: der Abstand zur modernen Zählung, den die gelesenen Zahlen der Nachbarblätter mehrheitlich ergeben
off={}
for p in P:
    m=re.fullmatch(r'(\d+)r',p['label'])
    if m:
        for l in p['lines']:
            t=plain(l['t']).strip(' .').lower()
            if l['k']=='f' and re.fullmatch(r'[ivxlcj ]+',t): off[int(m[1])]=val(t)-int(m[1]); break
FEST={113:110,321:357,322:358,323:360}  # am Rand beschnitten; am Bild und nach dem Katalog von 2009
def old_nr(label):
    m=re.fullmatch(r'(\d+)[rv]',label)
    if not m: return 0
    n=int(m[1]); c=Counter()
    if n in FEST: return FEST[n]
    for k,o in off.items():
        if abs(k-n)<=4: c[o]+=3 if k==n else 1/(1+abs(k-n)/4)
    if not c: return 0
    o,w=c.most_common(1)[0]
    # die eigene Zahl gilt nur, wenn ein Nachbar sie stützt
    own=off.get(n); near=[off[k] for k in range(n-4,n+5) if k!=n and k in off]
    if own is not None and own in near: o=own
    elif near: o=Counter(near).most_common(1)[0][0]
    return max(0,n+o)
pages=[]; docs=[]; cur=None; txt=[]
# Namen: je Zeile [von, bis, Klasse, Eintrag im Register]
rows=lambda f:[json.loads(l) for l in open(R/'data'/f)]
NAMES=rows('names.jsonl'); REG=json.load(open(R/'data/register.json')); at={}
assert len(NAMES)==len(REG['mentions']),'register.json passt nicht zu names.jsonl'
for n,i in zip(NAMES,REG['mentions']):
    for k,l,a,b in n['at']: at.setdefault((k,l),[]).append([a,b,n['t'][0].lower(),i or ''])
YEAR={}
for d in rows('dates.jsonl'): YEAR.setdefault(d['a'][0],[]).append(d)
for i,p in enumerate(P):
    L=p['lines']; old=rom(old_nr(p['label']))
    prev=None
    for n,l in enumerate(L):
        if l['k'] in 'hs' and not(l['k']=='h' and prev=='h'):
            cur=dict(p=i,l=n,h=[],t=[]); docs.append(cur)
        if cur is not None:
            if l['k']=='h': cur['h'].append(plain(l['t']))
            elif l['k'] in 'st' and len(cur['t'])<4: cur['t'].append(plain(l['t']))
        if l['k'] in 'hst': prev=l['k']
    ink=[l for l in L if l['k'] not in 'fp']
    pages.append(dict(k=p['key'],l=p['label'],i=p['iiif'],o=old,n=len(ink)))
    (D/'p'/(p['key']+'.json')).write_text(json.dumps([[l['k'],l['t'],l['g'],*([sorted(at[p['key'],n])] if (p['key'],n) in at else [])] for n,l in enumerate(L)],ensure_ascii=False,separators=(',',':')))
    body=join([plain(l['t']) for l in L if l['k'] in 'hst']); rest=[plain(l['t']) for l in L if l['k'] in 'mz']
    txt.append(' · '.join([x for x in [body,*rest] if x]))
def short(s,n): return s if len(s)<=n else s[:n].rsplit(' ',1)[0]+' …'
PI={p['key']:i for i,p in enumerate(P)}; end=[(d['p'],d['l']) for d in docs[1:]]+[(len(P),0)]
def year(i,d):
    a=(d['p'],d['l']); z=[x for k in range(d['p'],min(end[i][0]+1,len(P))) for x in YEAR.get(P[k]['key'],[]) if a<=(k,x['a'][1])<end[i]]
    return dict(y=z[0]['y']) if z else {}
out=[dict(p=d['p'],l=d['l'],h=join(d['h']),t=short(join(d['t']),230),**year(i,d)) for i,d in enumerate(docs)]
J=lambda f,x:(D/f).write_text(json.dumps(x,ensure_ascii=False,separators=(',',':')))
LB={p['label']:i for i,p in enumerate(P)}
# von Hand geführte Bezüge zu anderen Editionen
refs=[dict(p=[LB[x] for x in r['seiten']],z=[LB[r['von'][0]],r['von'][1]],h=r['titel'],t=r['text'],a=r['link'],u=r['url']) for r in json.load(open(R/'data/bezuege.json'))]
J('book.json',dict(pages=pages,docs=out,refs=refs)); J('text.json',txt)
VV=json.load(open(R/'data/vv.json')) if (R/'data/vv.json').exists() else {}
for k in('persons','places','orgs'):
    for x in REG[k]:
        x['at']=[[PI[a],l] for a,l in x['at']]
        if x['id'] in VV: x['vv']=VV[x['id']]
J('register.json',{k:REG[k] for k in('persons','places','orgs')})
for f in('names.jsonl','dates.jsonl'): shutil.copy(R/'data'/f,D/f)
T=[]
for p in P:
    if p['lines']: T.append(f"=== {p['label']} ===\n"+'\n'.join(l['t'] for l in p['lines'] if l['k']!='p'))
(D/'diplomatarium-wettingense.txt').write_text('\n\n'.join(T)+'\n'); shutil.copy(R/'data/pages.jsonl',D/'pages.jsonl')
print(len(pages),'Seiten,',sum(p['n']>0 for p in pages),'beschrieben,',len(out),'Stücke')
