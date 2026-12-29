"""Zwei Lesungen derselben Seiten: Zeichenabstand streng und normalisiert, dazu die Wortunterschiede."""
import json,re,difflib,unicodedata,sys
R=lambda f:{(r:=json.loads(l))['key']:r['raw'] for l in open(f)}
A,B=R('out.jsonl'),R('probe.jsonl')
def text(r): return ' '.join(m[1] for s in r.split('\n') if (m:=re.match(r'[\d.,+ ]+\| [hst] \| (.*)',s)))
def norm(t):
    t=re.sub(r'\[\?\]','',t); t=unicodedata.normalize('NFKD',t); t=''.join(c for c in t if not unicodedata.combining(c)).lower()
    t=re.sub(r'[()^~\-]','',t).replace('ß','ss').replace('j','i').replace('v','u').replace('y','i'); return re.sub(r'[^a-z0-9]+',' ',t).strip()
def lev(a,b):
    p=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        q=[i]
        for j,y in enumerate(b,1): q.append(min(p[j]+1,q[-1]+1,p[j-1]+(x!=y)))
        p=q
    return p[-1]
def dist(a,b):
    u,v=a.split(),b.split()
    return sum(lev(' '.join(u[i:j]),' '.join(v[m:n])) for t,i,j,m,n in difflib.SequenceMatcher(None,u,v,autojunk=False).get_opcodes() if t!='equal')
S=[0]*4; W=[0,0]
for k in B:
    if k not in A: print('fehlt',k); continue
    a,b=text(A[k]),text(B[k]); x,y=norm(a),norm(b); d,e=dist(a,b),dist(x,y); S[0]+=d;S[1]+=len(a);S[2]+=e;S[3]+=len(x)
    u,v=x.split(),y.split(); D=[]
    for t,i,j,m,n in difflib.SequenceMatcher(None,u,v,autojunk=False).get_opcodes():
        if t!='equal': D.append(' '.join(u[i:j])+' ≠ '+' '.join(v[m:n])); W[0]+=max(j-i,n-m)
    W[1]+=len(u); print(k,f'{d/len(a):.1%} {e/len(x):.1%}','; '.join(D)[:900])
print('gesamt',S,f'{S[0]/S[1]:.2%} {S[2]/S[3]:.2%} Wörter {W[0]/W[1]:.2%}')
