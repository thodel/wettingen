"""Register der Personen, Orte und Körperschaften → data/register.json

    python scripts/pipeline/register.py places    # Orte bestimmen: Opus (Art, Lage) → ner/orte_opus.jsonl, swisstopo → ner/orte_cache.jsonl
    python scripts/pipeline/register.py build

Personen werden nur zusammengefasst, wo die Quelle es trägt:
  im selben Stück    gleicher Name (Vater und Sohn gleichen Namens bleiben getrennt, wenn die Verwandtschaft es sagt)
  über Stücke        gleicher voller Name, höchstens GAP Jahre auseinander (im Ganzen SPAN), kein widersprechender Rang und gleicher Ort oder gleiches Amt oder ein Beiname nach
                     einem Ort («von Klingen»); ohne Familiennamen: gleicher Name, gleiches Amt und gleicher Ort
Ein Name ohne Beinamen, Amt, Ort und Verwandtschaft bleibt im Text ohne Eintrag. Koordinaten kommen von swisstopo über den ganzen
Namen und den Kanton, den Opus nennt; Orte ausserhalb der Schweiz haben keine.
"""
import hashlib,html,json,re,sys,time,unicodedata,urllib.parse,urllib.request
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from ner import R,jsonl,plain,pieces,claude
GAP=25; CACHE=R/'ner/orte_cache.jsonl'; GEO=R/'ner/orte_opus.jsonl'
fold=lambda s:re.sub(r'[^a-z]+',' ',''.join(c for c in unicodedata.normalize('NFKD',(s or '').replace('ß','ss')) if not unicodedata.combining(c)).lower()).strip()
P=jsonl(R/'data/pages.jsonl'); PAGE={p['key']:p for p in P}; POS={(p['key'],n):(i,n) for i,p in enumerate(P) for n in range(len(p['lines']))}
def load():
    X=pieces(P); piece={(k,n):i for i,x in enumerate(X) for k,n,_ in x}; N=jsonl(R/'data/names.jsonl'); D=jsonl(R/'data/dates.jsonl'); by=defaultdict(list)
    for d in D:
        a,b=POS[tuple(d['a'])],POS[tuple(d['b'])]; by[piece.get(tuple(d['a']))].append((a,b,d['y']))
    for n in N:
        w=tuple(n['at'][0][:2]); n['piece']=piece.get(w,-1); ds=by.get(n['piece'],[]); q=POS[w]; ins=[d for d in ds if d[0]<=q<=d[1]]
        # die innerste Urkunde; Überschrift und Fortsetzung eines Stücks tragen das Jahr der ersten, die dort beginnt
        n['y']=min(ins,key=lambda d:(d[1][0]-d[0][0],d[1][1]-d[0][1]))[2] if ins else (min(ds)[2] if ds else None)
    return X,N,by
def key(s):
    """Schreibvarianten eines Namens: Wolman/Wolmann, Schmid/Schmidt, Meyer/Meier"""
    s=fold(s)
    for a,b in(('th','t'),('dt','d'),('ck','k'),('tz','z'),('y','i'),('ph','f'),('ae','a'),('oe','o'),('ue','u')): s=s.replace(a,b)
    return re.sub(r'(.)\1+',r'\1',s)
# Ränge, die sich bei Namensvettern eines Hauses ausschliessen: Graf Rudolf und König Rudolf von Habsburg bleiben zwei Einträge
RANK=dict(papst='papst',konig='konig',kaiser='konig',herzog='herzog',graf='graf',landgraf='graf',bischof='bischof',erzbischof='bischof',abt='abt',propst='propst',grafin='graf',herzogin='herzog',konigin='konig',abtissin='abt')
rank=lambda r:{RANK[w] for w in r if w in RANK}
SPAN=50   # so weit reicht ein Eintrag höchstens, damit Grossvater und Enkel sich nicht verketten
MODERN={'000e','000f','000g','000h'}   # Beilagen des 19. Jahrhunderts
# Kürzel, die Kanton und Staat bedeuten können (BE, FR, GR, LU), von Hand aufgelöst
LAND={'Antwerpen':'Belgien','Bistum Lüttich':'Belgien','Brabant':'Belgien','Flandern':'Belgien','Kea':'Griechenland','Luxemburg':'Luxemburg','Freiburg im Üechtland':'Kanton Freiburg','Humilimont':'Kanton Freiburg'}
STOP={'kloster','der','des','die','von','zu','in','und','altem','herr','bruder','ritter','burger','genannt'}
home=lambda n:re.sub(r'^(Kloster|Stadt) ','',(n.get('home') or '')).strip()
def role(n): return {w for w in fold(n.get('role')).split() if len(w)>2 and w not in STOP}
TOPO=re.compile(r'\b(von|vom|zu|zum|zur|ze|am|im|ab|auf|unter|an|aus|de)\b',re.I)
def best(v):
    c=Counter(x for x in v if x); return c.most_common(1)[0][0] if c else None
def persons(N):
    M=[n for n in N if n['t']=='PER' and n.get('n') and n['at'][0][0] not in MODERN]; doc=defaultdict(list)
    for n in M:
        nm=n['n']; full=len(fold(nm).split())>1; pope=bool(re.search(r'\b[IVX]+\.$',nm)) or 'papst' in role(n)
        m=re.match(r'(Sohn|Tochter) (des|der) (.+?)(?: und|$)',n.get('kin') or ''); jun=bool(m and fold(m[3])==fold(nm))
        n['full']=full; n['pope']=pope; doc[n['piece'],n['y'],key(nm),jun].append(n)
    G=[]
    for (pi,y,f,jun),ms in doc.items():
        # Namen ohne Beinamen («Heinrich»): innerhalb eines Stücks nach Amt trennen
        if ms[0]['full']: G.append(ms); continue
        parts=defaultdict(list); bare=[]
        for n in ms: (parts[min(role(n)) if role(n) else fold(n.get('kin'))] if role(n) or n.get('kin') else bare).append(n)
        if len(parts)==1: next(iter(parts.values())).extend(bare); bare=[]
        G+=list(parts.values()); [n.__setitem__('of',None) for n in bare]
    E=[dict(ms=ms,y=ms[0]['y'],f=key(ms[0]['n']),full=ms[0]['full'],pope=ms[0]['pope'],h={fold(home(n)) for n in ms}-{''},r=set().union(*(role(n) for n in ms)),topo=bool(TOPO.search(ms[0]['n'])),kin={fold(n.get('kin')) for n in ms}-{''}) for ms in G]
    par=list(range(len(E)))
    def find(i):
        while par[i]!=i: par[i]=par[par[i]]; i=par[i]
        return i
    lo=[e['y'] or 9999 for e in E]; hi=[e['y'] or 0 for e in E]; rk=[rank(e['r']) for e in E]; block=defaultdict(list)
    for i,e in enumerate(E): block[e['f']].append(i)
    def same(a,b):
        if a['y'] and b['y'] and abs(a['y']-b['y'])>(60 if a['pope'] else GAP): return False
        if a['pope'] and b['pope']: return True
        ra,rb=rank(a['r']),rank(b['r'])
        if ra and rb and not ra&rb: return False
        known=a['y'] and b['y']
        if a['full'] and b['full']: return bool(a['h']&b['h'] or a['r']&b['r'] or a['topo']) if known else bool(a['h']&b['h'] and a['r']&b['r'] or a['topo'])
        return bool(a['r']&b['r'] and a['h']&b['h'])
    for ix in block.values():
        ix.sort(key=lambda i:(E[i]['y'] is None,E[i]['y'] or 0))
        for x,i in enumerate(ix):
            for j in ix[x+1:]:
                if same(E[i],E[j]) and find(i)!=find(j):
                    if E[j]['y'] is None and len({find(q) for q in ix if q!=j and E[q]['y'] and same(E[q],E[j])})>1: continue   # ohne Jahr und mehrdeutig
                    a,b=find(i),find(j)
                    if max(hi[a],hi[b])-min(lo[a],lo[b])>(60 if E[i]['pope'] else SPAN if E[i]['full'] else 40) and max(hi[a],hi[b]): continue
                    if rk[a] and rk[b] and not rk[a]&rk[b]: continue
                    par[b]=a; lo[a]=min(lo[a],lo[b]); hi[a]=max(hi[a],hi[b]); rk[a]=rk[a]|rk[b]
    groups=defaultdict(list)
    for i,e in enumerate(E): groups[find(i)].append(e)
    out=[]
    for g in groups.values():
        ms=[n for e in g for n in e['ms']]
        if not any(e['full'] or e['r'] or e['h'] or e['kin'] for e in g): continue
        name=best(n['n'] for n in ms); ys=[n['y'] for n in ms if n['y']]; top=lambda k,m:[v for v,_ in Counter(n[k] for n in ms if n.get(k)).most_common(m)]
        roles,homes,kin=top('role',4),[h for h,_ in Counter(home(n) for n in ms if home(n)).most_common(4)],top('kin',4)
        roles=list(dict.fromkeys(y.strip() for x in roles for y in x.split(',') if y.strip()))[:4]   # «Ratsherr, Ritter» und «Ritter» nennen ein Amt nur einmal
        lab=name if ms[0]['full'] else f"{name} ({', '.join(filter(None,[roles[0] if roles else '',homes[0] if homes else '']))or kin[0]})" if roles or homes or kin else name
        out.append(dict(name=lab,n=len(ms),pieces=len({n['piece'] for n in ms}),y=[min(ys),max(ys)] if ys else None,sex=best(n.get('sex') for n in ms),roles=roles,homes=homes,kin=kin,part=[x for x in top('part',5) if x!='genannt'],full=ms[0]['full'],ms=ms,norm=name))
    return out
def things(N,t):
    g=defaultdict(list)
    for n in N:
        if n['t']==t and n.get('n'): g[fold(n['n'])].append(n)
    out=[]
    for k,ms in g.items():
        ys=[n['y'] for n in ms if n['y']]
        if k: out.append(dict(name=best(n['n'] for n in ms),n=len(ms),pieces=len({n['piece'] for n in ms}),y=[min(ys),max(ys)] if ys else None,ms=ms))
    return out
raw=lambda n:' '.join(plain(PAGE[k]['lines'][l]['t'][a:b])[0] for k,l,a,b in n['at']).replace('- ','')
# ---------------------------------------------------------------- Orte
ASK='''Place names from the cartulary of the abbey of Wettingen near Baden (Aargau, Switzerland; charters 13th-16th century). The property lay in the Limmat valley, Zurich, Baden, the Aargau, Uri, and around Basel and Riehen, Lörrach and the Wiesental. For each name (with spellings and other places named in the same pieces) say what is meant.
One line each, tab-separated: number<tab>kind (Siedlung, Flur, Gewässer, Gebäude, Region, Bistum, Land, unklar)<tab>modern official name of the settlement or thing (if a lost or tiny field, repeat the name)<tab>today's municipality it lies in (the settlement itself, if it is one; empty if unsure)<tab>Swiss canton (two letters) or country code (DE, FR, IT, AT …), empty if unsure<tab>sicher | wahrscheinlich | unsicher
No other text.'''
def ask_places():
    X,N,_=load(); L=things(N,'LOC'); done={r['q'] for r in jsonl(GEO)}; T=[x for x in L if x['name'] not in done]; at=defaultdict(Counter)
    for n in N:
        if n['t']=='LOC' and n.get('n'): at[n['piece']][n['n']]+=1
    def row(i,x):
        near=Counter(); [near.update(at[p].keys()) for p in {n['piece'] for n in x['ms']}]; near.pop(x['name'],None)
        return f"{i} {x['name']} | {', '.join(s for s,_ in Counter(raw(n) for n in x['ms']).most_common(3))} | {', '.join(s for s,_ in near.most_common(6))}"
    B=[T[i:i+70] for i in range(0,len(T),70)]; print(len(T),'Orte',len(B),'Aufrufe',flush=True)
    def work(b):
        d,ok=claude(ASK+'\n\n'+'\n'.join(row(i,x) for i,x in enumerate(b,1)),'You identify historical Swiss and Upper Rhine place names.')
        out=[]
        for l in (d['result'].splitlines() if ok else []):
            w=[y.strip() for y in l.split('\t')]+['']*6
            if w[0].isdigit() and 1<=int(w[0])<=len(b): out.append(dict(q=b[int(w[0])-1]['name'],kind=w[1],name=w[2],gde=w[3],land=w[4],grade=w[5]))
        return out
    with ThreadPoolExecutor(8) as ex, GEO.open('a') as f:
        for r in ex.map(work,B): f.writelines(json.dumps(x,ensure_ascii=False)+'\n' for x in r); f.flush()
    have={r['q'] for r in jsonl(CACHE)}; q=sorted({v for r in jsonl(GEO) if r['kind']=='Siedlung' and re.fullmatch('[A-Z]{2}',r['land']) and r['land'] not in('DE','FR','IT','AT') for v in(r['name'],r['gde']) if v}-have); print(len(q),'Abfragen bei swisstopo',flush=True)
    with CACHE.open('a') as f, ThreadPoolExecutor(4) as ex:
        for a,r in zip(q,ex.map(search,q)): f.write(json.dumps(dict(q=a,r=r),ensure_ascii=False)+'\n')
def search(name):
    u='https://api3.geo.admin.ch/rest/services/api/SearchServer?'+urllib.parse.urlencode(dict(searchText=name,type='locations',origins='gg25,gazetteer',sr='4326',limit='30'))
    for t in range(4):
        try: res=json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'wettingen-places'}),timeout=30).read()).get('results') or []; break
        except OSError:
            if t==3: raise
            time.sleep(3*(t+1))
    out=[]
    for a in (x['attrs'] for x in res):
        l=html.unescape(a.get('label') or ''); b,c=re.search(r'<b>(.*?)</b>',l),re.search(r'\(([A-Z]{2})\)',l)
        if a.get('origin')=='gazetteer' and a.get('objectclass')!='TLM_SIEDLUNGSNAME': continue
        out.append(dict(o=a['origin'],name=re.sub(r'\s*\([A-Z]{2}\)\s*$','',b[1] if b else '').strip(),canton=c[1] if c else '',lat=a.get('lat'),lon=a.get('lon'),id=a.get('featureId')))
    return out
def geo(o,cache):
    """Koordinaten nur, wenn genau eine Siedlung oder Gemeinde des ganzen Namens im genannten Kanton liegt."""
    if not o or o['kind']!='Siedlung' or o['grade'] not in('sicher','wahrscheinlich'): return None
    bare=lambda s:fold(re.sub(r'\s*\(.*\)$| b\. .*$| [A-Z]{2}$','',s)); pick=lambda q:[c for c in cache.get(q,[]) if fold(q) in(fold(c['name']),bare(c['name'])) and c['canton']==o['land'] and c['lat'] and not str(c['id'] or '').startswith('9')]
    c=pick(o['name']); t=[x for x in c if x['o']=='gg25']; f=[x for x in c if x['o']!='gg25']
    if len(t)==1: return t[0],'Gemeinde'
    if o['gde'] and o['gde']!=o['name'] and len(f)>1:
        g=[x for x in pick(o['gde']) if x['o']=='gg25']; f=[x for x in f if g and abs(x['lat']-g[0]['lat'])<.05 and abs(x['lon']-g[0]['lon'])<.07]
    if f and all(abs(x['lat']-f[0]['lat'])<.006 and abs(x['lon']-f[0]['lon'])<.009 for x in f): return f[0],'Siedlung'
    return None
def build():
    X,N,by=load(); A=persons(N); L=things(N,'LOC'); O=things(N,'ORG'); G={r['q']:r for r in jsonl(GEO)}; cache={r['q']:r['r'] for r in jsonl(CACHE)}; seen=Counter(); reg={}
    idx={id(n):i for i,n in enumerate(N)}; link=[None]*len(N)
    # Orte, die Opus demselben heutigen Ort zuweist, sind einer
    merged={}
    for x in L:
        o=G.get(x['name']); k=(fold(o['name']),fold(o['gde']),o['land']) if o and o['kind']=='Siedlung' and o['grade']=='sicher' and o['name'] else ('',x['name'])
        if k in merged:
            m=merged[k]; m['ms']+=x['ms']; m['n']+=x['n']; m['pieces']=len({n['piece'] for n in m['ms']}); ys=[n['y'] for n in m['ms'] if n['y']]; m['y']=[min(ys),max(ys)] if ys else None
        else: merged[k]=x; x['o']=o; x['name']=o['name'] if k[0] else x['name']
    L=list(merged.values())
    for kind,pre,rows in(('persons','p',A),('places','o',L),('orgs','k',O)):
        out=[]
        for x in rows:
            first=min(x['ms'],key=lambda n:POS[tuple(n['at'][0][:2])]); b=pre+hashlib.sha1(f"{fold(x['name'])}|{first['at'][0][0]}".encode()).hexdigest()[:8]; seen[b]+=1; i=b+(f'-{seen[b]}' if seen[b]>1 else '')
            for n in x['ms']: link[idx[id(n)]]=i
            r=dict(id=i,name=x['name'],f=[s for s,_ in Counter(raw(n) for n in x['ms']).most_common(8)],n=x['n'],pieces=x['pieces'],y=x['y'],at=sorted({tuple(n['at'][0][:2]) for n in x['ms']},key=POS.get))
            r['at']=[list(a) for a in r['at']]
            if kind=='persons': r.update({k:x[k] for k in('norm','sex','roles','homes','kin','part','full') if x[k]})
            if kind=='places':
                o=x['o']; g=geo(o,cache)
                if o: r.update({k:o[k] for k in('kind','gde','land','grade') if o[k]})
                if x['name'] in LAND: r['land']=LAND[x['name']]
                if g: r.update(lat=round(g[0]['lat'],5),lon=round(g[0]['lon'],5),rule=g[1])
            out.append({k:v for k,v in r.items() if v not in(None,[],'')})
        out.sort(key=lambda r:fold(r['name'])); reg[kind]=out
    reg['mentions']=link; json.dump(reg,open(R/'data/register.json','w'),ensure_ascii=False,separators=(',',':'))
    n=Counter(x['t'] for x in N); print({k:len(v) for k,v in reg.items()},dict(n),'mit Eintrag',Counter(N[i]['t'] for i,l in enumerate(link) if l),'Orte mit Koordinaten',sum('lat' in o for o in reg['places']),'ohne Jahr',sum(p.get('y') is None for p in reg['persons']))
if __name__=='__main__': dict(places=ask_places,build=build)[sys.argv[1]]()
