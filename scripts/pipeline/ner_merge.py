"""Opus und der eigene Tagger zusammen → data/names.jsonl, data/dates.jsonl, ner/vergleich.json

    python scripts/pipeline/ner_merge.py compare | ask | build

Opus ist die Grundlage. ``by``: beide (überlappen, gleiche Klasse), opus, tagger (nur der Tagger, vom zweiten Blick bestätigt).
Der zweite Blick (Opus mit Umgebung → ner/zweiter_blick.jsonl) gilt den Namen, die nur der Tagger mit Wert ≥ MIN hat.
"""
import json,re,sys
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from ner import R,jsonl,plain,batches,claude
MIN=.8; SECOND=R/'ner/zweiter_blick.jsonl'
ASK='''Each numbered passage comes from the cartulary of the abbey of Wettingen (charters 13th-16th century, Latin and German, machine-read). Decide what the words in [[ ]] are there:
PER (a named person; not a bare office or kinship word, not God, biblical persons or saints as patrons or feast days), LOC (a named settlement, farm, field, wood, water, house, region), ORG (a named monastery, chapter, church, order, council, court), NONE (none of these, or only part of a common phrase or of a longer name).
One line per passage: number<tab>class<tab>normalised form (PER: «Given name Family name», modern spelling; LOC, ORG: modern name; empty for NONE or if unsure)<tab>m or f for PER<tab>office or rank for PER, in German. No other text.'''
P=jsonl(R/'data/pages.jsonl'); RAW={(p['key'],n):l['t'] for p in P for n,l in enumerate(p['lines'])}; KIND={(p['key'],n):l['k'] for p in P for n,l in enumerate(p['lines'])}; ORD={k:i for i,k in enumerate(RAW)}
def cover(at): return {(k,l,c) for k,l,a,b in at for c in range(a,b)}
def repair(r,b):
    """Zweiter Versuch für ``lost``: Zwischen den zwei Teilen eines umbrochenen Namens steht oft eine Randnotiz."""
    L=[(k,n,*plain(t)) for _,k,n,t in b['lines']]; kind=lambda j:KIND[L[j][0],L[j][1]]; used=set().union(*(cover(n['at']) for n in r['names'])) if r['names'] else set(); left=[]
    for w in r.get('lost',[]):
        ok=False
        if len(w)>2 and w[0].isdigit() and w[1] in('PER','LOC','ORG'):
            parts=[x.strip() for x in w[2].split('|') if x.strip()]; k=int(w[0])-1
            for j0 in sorted(range(max(0,k-3),min(len(L),k+4)),key=lambda j:abs(j-k)):
                at=[]; j=j0
                for i,x in enumerate(parts):
                    while i and j<len(L) and kind(j)=='m' and kind(j0)!='m': j+=1
                    c=next((m.start() for m in re.finditer(re.escape(x),L[j][2]) if not {(L[j][0],L[j][1],y) for y in range(L[j][3][m.start()],L[j][3][m.end()-1]+1)}&used),-1) if j<len(L) else -1
                    if c<0: break
                    at.append([L[j][0],L[j][1],L[j][3][c],L[j][3][c+len(x)-1]+1]); j+=1
                if parts and len(at)==len(parts):
                    w=w+['']*9; r['names'].append({'at':at,'t':w[1],'n':w[3],**{f:v for f,v in zip(('sex','role','home','part','kin'),w[4:9]) if v}}); used|=cover(at); ok=True; break
        if not ok: left.append(w)
    return len(r.get('lost',[]))-len(left),len(left)
def load():
    now={(b['key'],b['digest']):b for b in batches(P)}; O=[r for r in jsonl(R/'ner/opus.jsonl') if (r['key'],r['digest']) in now]
    g=[repair(r,now[r['key'],r['digest']]) for r in O]; print(len(O),'von',len(now),'Aufrufen; nicht verortet, davon gefunden:',sum(a for a,_ in g),'verloren:',sum(b for _,b in g))
    F=[x for i in range(3) for x in jsonl(R/f'ner/flair-{i}.jsonl')] or jsonl(R/'ner/flair.jsonl')
    return [n for r in O for n in r['names']],F,[d for r in O for d in r['docs']]
def only(N,F):
    c=set().union(*(cover(n['at']) for n in N)); return [f for f in F if f['s']>=MIN and not cover(f['at'])&c]
def compare():
    N,F,_=load(); at=defaultdict(list)
    for f in F:
        for x in cover(f['at']): at[x].append(f['t'])
    st=defaultdict(Counter)
    for n in N:
        h={t for x in cover(n['at']) for t in at.get(x,[])}; st[n['t']]['Opus']+=1; st[n['t']]['auch Tagger' if n['t'] in h else 'andere Klasse' if h else 'nur Opus']+=1
    c=set().union(*(cover(n['at']) for n in N))
    for f in F:
        st[f['t']]['Tagger']+=1
        if not cover(f['at'])&c: st[f['t']]['nur Tagger']+=1; st[f['t']]['nur Tagger, sicher']+=f['s']>=MIN
    out={k:dict(v) for k,v in st.items()}; (R/'ner/vergleich.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)); print(json.dumps(out,ensure_ascii=False))
def ctx(f):
    k,l,a,_=f['at'][0]; k2,l2,_,b=f['at'][-1]; g=lambda n:RAW.get((k,n),'')
    s=(g(l-1)+' / '+RAW[k,l][:a]+'[['+' / '.join(RAW[x,y][p:q] for x,y,p,q in f['at'])+']]'+RAW[k2,l2][b:]+' / '+RAW.get((k2,l2+1),'')); return s.replace('(','').replace(')','')
def ask():
    N,F,_=load(); done={json.dumps(r['at']) for r in jsonl(SECOND)}; T=[f for f in only(N,F) if json.dumps(f['at']) not in done]; B=[T[i:i+80] for i in range(0,len(T),80)]; print(len(T),'Stellen',len(B),'Aufrufe',flush=True); lock=Lock(); st=Counter()
    def work(b):
        d,ok=claude(ASK+'\n\n'+'\n'.join(f'{i} {ctx(f)}' for i,f in enumerate(b,1)))
        with lock,SECOND.open('a') as fh:
            if not ok: st['fail']+=1; return
            st['cent']+=round(100*d['total_cost_usd'])
            for x in d['result'].splitlines():
                w=[y.strip() for y in x.split('\t')]+['']*4
                if w[0].isdigit() and 1<=int(w[0])<=len(b) and w[1] in('PER','LOC','ORG','NONE'): fh.write(json.dumps(dict(at=b[int(w[0])-1]['at'],tagger=b[int(w[0])-1]['t'],t=w[1],n=w[2],sex=w[3],role=w[4]),ensure_ascii=False)+'\n'); st[w[1]]+=1
    with ThreadPoolExecutor(8) as ex: list(ex.map(work,B))
    print(dict(st))
def tidy(at):
    """Das Ende einer Auflösung gehört zum Namen: «Cost(antiensis)», nicht «Cost(antiensis»"""
    out=[]
    for k,l,a,b in at:
        t=RAW[k,l]; s=t[a:b]
        while b<len(t) and ((t[b]==')' and s.count('(')>s.count(')')) or (t[b]=='^' and s.count('^')%2)): b+=1; s=t[a:b]
        out.append([k,l,a,b])
    return out
def build():
    N,F,D=load(); hit=defaultdict(set)
    for f in F:
        for x in cover(f['at']): hit[x].add(f['t'])
    st=Counter(); out=[]; used=set()
    for n in sorted(N,key=lambda n:-sum(b-a for *_,a,b in n['at'])):   # ein Name in einem Namen: der längere gilt
        c=cover(n['at'])
        if c&used: st['in einem anderen']+=1; continue
        used|=c; by='beide' if any(n['t'] in hit.get(x,()) for x in c) else 'opus'; st[by]+=1; out.append({**n,'by':by})
    for r in jsonl(SECOND):
        c=cover(r['at'])
        if r['t']=='NONE' or c&used: st['Tagger, verworfen']+=1; continue
        used|=c; st['tagger']+=1; out.append({**{k:v for k,v in r.items() if k!='tagger' and v},'by':'tagger'})
    for n in out:
        n['at']=tidy(n['at'])
        for k in('n','role','home','kin'):
            if k in n: n[k]=n[k].replace('ß','ss')
    out.sort(key=lambda n:(ORD[tuple(n['at'][0][:2])],n['at'][0][2]))
    (R/'data/names.jsonl').write_text(''.join(json.dumps(n,ensure_ascii=False)+'\n' for n in out)); D.sort(key=lambda d:ORD[tuple(d['a'])])
    (R/'data/dates.jsonl').write_text(''.join(json.dumps(d,ensure_ascii=False)+'\n' for d in D)); print(dict(st),len(out),'Namen',len(D),'Datierungen')
if __name__=='__main__': dict(compare=compare,ask=ask,build=build)[sys.argv[1]]()
