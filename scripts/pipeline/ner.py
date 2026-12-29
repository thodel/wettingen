"""Personen, Orte, Körperschaften und Datierungen mit Claude Opus 5.6 (nur Text, kein Bild) → ner/opus.jsonl

    python scripts/pipeline/ner.py [--limit N] [--shuffle]     # was noch fehlt; kann jederzeit abgebrochen werden

Die Stücke des Bandes gehen in Reihenfolge in Aufrufe von höchstens SIZE Zeichen. Das Modell kopiert die Wörter des Textes; ein
Name zählt nur, wo diese Wörter in der genannten Zeile (oder der daneben) stehen, die anderen bleiben in ``lost``. Eine Antwort
ohne END am Schluss wird verworfen. Stellen: [[Seite, Zeile, von, bis], …] im Rohtext von data/pages.jsonl; ein Name über den
Zeilenumbruch hat zwei Teile. Vorgehen wie bei den Berner Turmbüchern und den Zürcher Stillstandsprotokollen.
"""
import argparse,hashlib,json,random,re,subprocess,tempfile,threading,time
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
R=Path(__file__).resolve().parents[2]; OUT=R/'ner/opus.jsonl'; MODEL='claude-opus-5-6'; SIZE=9000
SYS='You annotate named entities in the cartulary of the Cistercian abbey of Wettingen near Zurich (Diplomatarium Wettingense, charters of the 13th-16th centuries in Latin and Early New High German, copied about 1490).'
RULE='''Below are numbered lines of consecutive pieces of the volume (charters with headings, registers, notes). The text was read by a machine and has some reading errors. A new piece starts at «##»; a piece may go on from the previous part.

First, for every charter or letter whose date stands in the lines: one line
D<tab>first line<tab>last line<tab>year (four digits, from the dating clause)<tab>the date in the words of the text<tab>place of issue (modern name, empty if not named)<tab>issuer (modern form, as below; several: "; ")
A charter inserted in another one (vidimus, confirmation) gets its own D line; so has the outer one, over its whole length. No D line without a year in the text.

Then every occurrence of every named entity, in the order of the text:
line<tab>class<tab>exact text as printed<tab>normalised form<tab>(PER only) m/f<tab>office, rank or trade in modern German<tab>place of residence or origin<tab>part in the charter<tab>kinship named in the text
Classes:
PER  a named person: given name, family name, byname, with "von X" where it belongs to the name. Leave out title, office and kinship words. A bare office or kinship word without a name is no PER; nor are God, Christ, Mary, biblical persons, nor saints as patrons or in feast days.
LOC  a named settlement, farm, field, wood, water, house, region, country. The place in a person's name («Rudolf von Habsburg») is part of the PER, not a LOC of its own; the place after an office («Schultheiss zu Baden», «abbas de Wettingen») is a LOC unless it belongs to an ORG.
ORG  a named monastery, chapter, church, order, council, town as a corporation, court. «monasterium de Wettingen», «gotzhus ze Wettingen» is ORG; the bare «monasterium nostrum», «conventus» is none.
If a name runs over a line break, give the number of its first line and join the parts with "|", as they stand («Wet-|tingen»).
Normalised form: PER as «Given name Family name» in modern German spelling («Rudolf von Habsburg», «Heinrich Müller», «Burkhard Biberli»; Latin given names in German: Rudolfus = Rudolf, Chuonradus = Konrad, Uolricus = Ulrich, Johannes stays Johannes in Latin and Hans where the text has Hans); popes as «Innozenz IV.»; emperors and kings with the house, without number («Rudolf von Habsburg», «Friedrich von Staufen», «Sigmund von Luxemburg»), only if you are sure who is meant; a single name alone as it is («Albrecht»). LOC and ORG as the modern name («Dietikon», «Kloster Wettingen», «Fraumünster Zürich»); empty if unsure. Same person, same form.
Part in the charter, one word: Aussteller, Empfänger, Verkäufer, Käufer, Stifter, Zeuge, Siegler, Schiedsrichter, Lehensmann, genannt.
Kinship: short, in German, with the name («Sohn des Rudolf Müller», «Frau des Ulrich Meier»); empty if none.
Leave trailing empty columns out. After the last entity write one line: END
No other text.'''
jsonl=lambda p:[json.loads(x) for x in open(p)] if Path(p).exists() else []
MARK=re.compile(r'~~.*?~~|\s*\[\?\]|[()^]')
def plain(raw):
    """(Text ohne Zeichen der Umschrift, Lage jedes Buchstabens im Rohtext)"""
    s,m,i=[],[],0
    for g in MARK.finditer(raw):
        s+=raw[i:g.start()]; m+=range(i,g.start()); i=g.end()
    s+=raw[i:]; m+=range(i,len(raw)); return ''.join(s),m
def pieces(P):
    """[(Überschrift ja/nein, [(Seite, Zeile, Rohtext)])], wie scripts/build_site.py sie abgrenzt"""
    out=[]; cur=None
    for p in P:
        prev=None
        for n,l in enumerate(p['lines']):
            if l['k'] in 'hs' and not(l['k']=='h' and prev=='h'): cur=[]; out.append(cur)
            if l['k'] in 'hst': prev=l['k']
            if l['k'] in 'fp' or not l['t'].strip(): continue
            if cur is None: cur=[]; out.append(cur)
            cur.append((p['key'],n,l['t']))
    return [x for x in out if x]
def batches(P):
    out=[]; cur=[]; size=0
    def flush():
        nonlocal cur,size
        if cur: out.append(cur)
        cur=[]; size=0
    for x in pieces(P):
        n=sum(len(l[2]) for l in x)
        if cur and size+n>SIZE: flush()
        new=True
        for l in x:
            if size+len(l[2])>SIZE*1.5: flush()
            cur.append((new,*l)); size+=len(l[2]); new=False
        if size>SIZE*.8: flush()
    flush()
    return [dict(key=f'{b[0][1]}#{b[0][2]}',digest=hashlib.sha256('\n'.join(x[3] for x in b).encode()).hexdigest()[:12],lines=b) for b in out]
def locate(text,w,after,taken):
    """Die Namen stehen in der Reihenfolge des Textes: «Huber» nach «Caspar Huber» ist der nächste Huber, nicht der im vollen Namen."""
    inside=lambda c:any(a<c+len(w) and c<b for a,b in taken)
    return min((m.start() for m in re.finditer(f'(?={re.escape(w)})',text)),key=lambda c:((c,c+len(w)) in taken,inside(c),c>0 and text[c-1].isalpha(),c<after,c),default=-1)
def parse(ans,b):
    rows=[x.rstrip('\r') for x in ans.strip().splitlines()]
    if not rows or rows[-1].strip()!='END': return None
    L=[(p,n,*plain(t)) for _,p,n,t in b['lines']]; names=[]; lost=[]; docs=[]; taken=defaultdict(list)
    for raw in rows[:-1]:
        w=[x.strip() for x in raw.split('\t')]
        if w[0]=='D':
            w+=['']*7
            if all(x.isdigit() and 1<=int(x)<=len(L) for x in w[1:3]) and re.fullmatch(r'1\d{3}',w[3]):
                a,z=L[int(w[1])-1],L[int(w[2])-1]; docs.append(dict(a=[a[0],a[1]],b=[z[0],z[1]],y=int(w[3]),date=w[4],place=w[5],issuer=w[6]))
            elif raw.strip(): lost.append(w)
            continue
        if len(w)<3 or not w[0].isdigit() or w[1] not in('PER','LOC','ORG') or not w[2]:
            if raw.strip(): lost.append(w)
            continue
        k=int(w[0])-1; parts=[x.strip() for x in w[2].split('|') if x.strip()]
        for j in (k,k+1,k-1):
            if not(0<=j and j+len(parts)<=len(L)) or not parts: continue
            c=[locate(L[j+i][2],x,(taken[j+i] or [(0,0)])[-1][1],taken[j+i]) for i,x in enumerate(parts)]
            if min(c)<0: continue
            at=[]
            for i,(x,o) in enumerate(zip(parts,c)):
                q=L[j+i]; taken[j+i].append((o,o+len(x))); at.append([q[0],q[1],q[3][o],q[3][o+len(x)-1]+1])
            w+=['']*9; names.append({'at':at,'t':w[1],'n':w[3],**{f:v for f,v in zip(('sex','role','home','part','kin'),w[4:9]) if v}}); break
        else: lost.append(w)
    return dict(key=b['key'],digest=b['digest'],model=MODEL,docs=docs,names=names,**({'lost':lost} if lost else {}))
def claude(msg,sys_=SYS,effort='low',timeout=900):
    with tempfile.TemporaryDirectory() as tmp:
        try:
            r=subprocess.run(['claude','-p','--model',MODEL,'--effort',effort,'--tools','','--strict-mcp-config','--disable-slash-commands','--setting-sources','','--system-prompt',sys_,'--output-format','json'],input=msg,capture_output=True,text=True,cwd=tmp,timeout=timeout)
            d=json.loads(r.stdout); return d,not d.get('is_error') and MODEL in d.get('modelUsage',{})
        except (subprocess.TimeoutExpired,json.JSONDecodeError) as e: return {'result':repr(e)},False
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--limit',type=int); ap.add_argument('--shuffle',action='store_true'); ap.add_argument('--parallel',type=int,default=8); ap.add_argument('--out',type=Path,default=OUT); a=ap.parse_args()
    a.out.parent.mkdir(exist_ok=True); done={(r['key'],r['digest']) for r in jsonl(a.out)}
    B=[b for b in batches(jsonl(R/'data/pages.jsonl')) if (b['key'],b['digest']) not in done]
    if a.shuffle: random.Random(3).shuffle(B)
    B=B[:a.limit]; print(len(B),'Aufrufe',sum(len(l[3]) for b in B for l in b['lines']),'Zeichen',flush=True)
    lock,st,t0=threading.Lock(),Counter(),time.time()
    def work(b):
        if st['row']>=6: return
        msg=RULE+'\n'+'\n'.join(('\n##\n' if l[0] else '')+f'{i} {plain(l[3])[0]}' for i,l in enumerate(b['lines'],1))
        d,ok=claude(msg); rec=parse(d['result'],b) if ok else None
        with lock:
            st['cent']+=round(100*d.get('total_cost_usd',0))
            if rec is None: st['fail']+=1; st['row']+=1; print('  FAILED',b['key'],str(d.get('result'))[-150:],flush=True); return
            st['row']=0; st['calls']+=1; st['names']+=len(rec['names']); st['docs']+=len(rec['docs']); st['lost']+=len(rec.get('lost',[]))
            with a.out.open('a') as f: f.write(json.dumps(rec,ensure_ascii=False)+'\n')
            if st['calls']%20==0 or st['calls']==len(B): print(dict(st),round(time.time()-t0),'s',flush=True)
    with ThreadPoolExecutor(a.parallel) as ex: list(ex.map(work,B))
    print('fertig',dict(st),flush=True)
if __name__=='__main__': main()
