"""Textvergleich Diplomatarium Wettingense <-> Königsfelden-Edition: seltene gemeinsame Wortfolgen (Schreibung geglättet)."""
import json,re,unicodedata,math,glob,os
import xml.etree.ElementTree as ET
from collections import defaultdict,Counter
T='{http://www.tei-c.org/ns/1.0}'
def sk(s):
    s=re.sub(r'\[\?\]|[()^~¬✳]','',s); s=unicodedata.normalize('NFKD',s); s=''.join(c for c in s if not unicodedata.combining(c)).lower().replace('ß','ss')
    s=re.sub(r'[jy]','i',s); s=re.sub(r'[vw]','u',s)
    for a,b in (('ck','k'),('th','t'),('dt','t'),('cz','z'),('tz','z'),('ph','f'),('gk','k'),('ci','ti'),('ae','e'),('oe','o'),('ue','u')): s=s.replace(a,b)
    s=re.sub(r'(.)\1+',r'\1',s); return re.findall(r'[a-z]+',s)
def txt(e,o):
    t=e.tag.replace(T,'')
    if t in('abbr','note','fw'): o.append(e.tail or ''); return
    if t=='reg' and e.get('type') in('star','lb'): o.append(e.tail or ''); return
    o.append(e.text or '')
    for c in e: txt(c,o)
    if t!='body': o.append(e.tail or '')
K={}
for f in glob.glob('../kf-unread/edition/data/data/docs/*.xml'):
    try: r=ET.parse(f).getroot()
    except ET.ParseError: continue
    b=r.find(f'.//{T}body'); 
    if b is None: continue
    o=[]; txt(b,o); s=re.sub(r'\s*\n\s*',' ',''.join(o)); su=r.find(f'.//{T}summary'); d=r.find(f'.//{T}origDate'); 
    K[os.path.basename(f)[:-4]]=dict(w=sk(s),t=s,sum=re.sub(r'\s+',' ',''.join(su.itertext())) if su is not None else '',d=(d.attrib if d is not None else {}))
P=[json.loads(l) for l in open('/Users/TH_1/Repos/wettingen/data/pages.jsonl')]
def pg(p):
    s=''
    for l in p['lines']:
        if l['k'] in 'hst': s=(s[:-1] if re.search(r'\w-$',s) else s+' ')+l['t']
    return sk(s)
W={p['label']:pg(p) for p in P if p['lines']}
G=lambda w:{tuple(w[i:i+4]) for i in range(len(w)-3) if sum(map(len,w[i:i+4]))>=14}
ks={k:G(v['w']) for k,v in K.items()}; ws={k:G(v) for k,v in W.items()}
df=Counter(g for s in ks.values() for g in s); dw=Counter(g for s in ws.values() for g in s); inv=defaultdict(list)
for k,s in ks.items():
    for g in s: inv[g].append(k)
sc=defaultdict(list)
for w,s in ws.items():
    for g in s:
        if g in inv and df[g]<=6 and dw[g]<=4:
            for k in inv[g]: sc[w,k].append(g)
if __name__=='__main__':
    R=sorted(sc.items(),key=lambda x:-len(x[1])); print(len(K),'Editionsstücke',len(W),'Seiten')
    for (w,k),g in R[:45]: print(w,k,len(g),f'{len(g)/max(1,len(ks[k])):.0%}',K[k]['d'].get('when') or K[k]['d'],K[k]['sum'][:150],'|',' '.join(g[0]))
