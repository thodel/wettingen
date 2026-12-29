"""Gegenrichtung: die Kanten von vernetzte-vormoderne zu den Einträgen dieses Registers → data/vv.json

    python scripts/pipeline/vv_links.py <Checkout von vernetzte-vormoderne>
"""
import csv,json,sys
from collections import Counter,defaultdict
from pathlib import Path
from ner import R
V=Path(sys.argv[1]); URL='https://thodel.github.io/vernetzte-vormoderne/'
SRC=dict(ssrq='SSRQ',kf='Königsfelden',sg='St. Galler Missiven',thun='Thuner Missiven',bullinger='Bullinger',turm='Berner Turmbücher',qsg='QSG',ehe='Zürcher Ehedaten',still='Zürcher Stillstandsprotokolle',scha='Schuldenbuch Scharnachtal')
# die Karte dort kennt keine Adresse je Ort: ein Ort führt darum zu seiner Seite in der Quelle
REC={r['id']:r.get('url') for f in V.glob('data/norm/*/places.jsonl') for r in map(json.loads,open(f))}
G=['wahrscheinlich','möglich']; out=defaultdict(list)
for kind,page in(('person','person.html#'),('place','')):
    J={j['jid']:j for j in map(json.loads,open(V/f'links/{kind}s.jsonl'))}
    JID={m:j for j,x in J.items() for m in x['members']}
    for e in csv.DictReader(open(V/f'links/{kind}_edges.csv')):
        for me,other in((e['record_a'],e['record_b']),(e['record_b'],e['record_a'])):
            if me.startswith('wett:') and e['grade'] in G:
                other=JID[other]; j=J[other]; out[me[5:]].append(dict(l=j['label'],y=j['years'],s=[SRC[s] for s in j['sources']],g=e['grade'],u=URL+page+other if kind=='person' else next((REC[m] for m in j['members'] if REC.get(m)),URL+'karte.html'),_n=len(j['members'])))
for k,v in out.items():
    v.sort(key=lambda x:(G.index(x['g']),-len(x['s']),-x['_n'])); out[k]=[{a:b for a,b in x.items() if a!='_n'} for x in v[:12]]
json.dump(out,open(R/'data/vv.json','w'),ensure_ascii=False,separators=(',',':'),sort_keys=True); print(len(out),'Einträge mit Bezug',Counter(x['g'] for v in out.values() for x in v))
