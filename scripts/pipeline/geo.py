"""Line geometry: kraken segments or the page's own PAGE lines -> joined, ordered, numbered lines."""
import json,re
from pathlib import Path
from statistics import median
import xml.etree.ElementTree as ET
def pts(s): return [[int(float(a)) for a in t.split(',')] for t in (s or '').split() if ',' in t]
def yat(b,x):
    if x<=b[0][0]: 
        q=b[min(len(b)-1,1)]; p=b[0]
        s=(q[1]-p[1])/(q[0]-p[0]) if q[0]!=p[0] else 0; return p[1]+max(-.2,min(.2,s))*(x-p[0])
    for p,q in zip(b,b[1:]):
        if p[0]<=x<=q[0] and q[0]>p[0]: return p[1]+(q[1]-p[1])*(x-p[0])/(q[0]-p[0])
    p,q=b[-2],b[-1]; s=(q[1]-p[1])/(q[0]-p[0]) if q[0]!=p[0] else 0; return q[1]+max(-.2,min(.2,s))*(x-q[0])
def spacing(L):
    d=[]
    for a in L:
        xm=(a['base'][0][0]+a['base'][-1][0])/2; ya=yat(a['base'],xm)
        below=[yat(b['base'],xm)-ya for b in L if b is not a and b['base'][0][0]<=xm<=b['base'][-1][0]]
        below=[v for v in below if v>5]
        if below: d.append(min(below))
    return median(d) if d else None
def gutter(L,W):
    """x of a column gap: hardly any segment crosses it, many end left of it and many start right of it."""
    best=None
    for g in range(25,76):
        x=W*g/100; c=sum(l['base'][0][0]+.012*W<x<l['base'][-1][0]-.012*W for l in L)
        a=[l for l in L if x-.12*W<l['base'][-1][0]<=x+.012*W]; b=[l for l in L if x-.012*W<=l['base'][0][0]<x+.12*W]
        if min(len(a),len(b))>=10 and c<=.08*min(len(a),len(b)) and (best is None or (c,-min(len(a),len(b)))<best[:2]): best=(c,-min(len(a),len(b)),x)
    return best and best[2]
def kraken(f):
    j=json.loads(Path(f).read_text()); W,H=j['w'],j['h']
    L=[]
    for l in j['lines']:
        b=l['base']
        if len(b)<2: continue
        if b[0][0]>b[-1][0]: b=b[::-1]
        dx,dy=b[-1][0]-b[0][0],abs(b[-1][1]-b[0][1])
        l=dict(base=b,poly=l['poly'],vert=dy>dx)
        if not l['vert']: b=[p for i,p in enumerate(b) if i==0 or p[0]>max(q[0] for q in b[:i])]; l['base']=b
        if len(l['base'])>=2: L.append(l)
    V=[l for l in L if l['vert']]; L=[l for l in L if not l['vert']]
    sp=spacing(L) or H*.025; sp=min(max(sp,H*.006),H*.08)
    gx=gutter(L,W); mid=lambda b:(b[0][0]+b[-1][0])/2
    L.sort(key=lambda l:l['base'][0][0]); used=[False]*len(L); out=[]
    for i,l in enumerate(L):
        if used[i]: continue
        used[i]=True; cur=dict(base=list(l['base']),poly=l['poly'],n=1)
        while True:
            e=cur['base'][-1]; best=None
            for k,m in enumerate(L):
                if used[k] or (gx and (mid(m['base'])<gx)!=(mid(cur['base'])<gx)): continue
                s=m['base'][0]; gap=s[0]-e[0]
                if -1.0*sp<gap<3*sp:
                    dy=abs(yat(cur['base'],s[0])-s[1]); 
                    if dy<.35*sp and m['base'][-1][0]>e[0] and (best is None or dy+abs(gap)*.1<best[0]): best=(dy+abs(gap)*.1,k)
            if not best: break
            m=L[best[1]]; used[best[1]]=True; cur['base']+=[p for p in m['base'] if p[0]>e[0]]; cur['poly']=None; cur['n']+=1
        if cur['base'][-1][0]-cur['base'][0][0]>.6*sp: out.append(cur)
    # drop short segments lying on a longer line
    keep=[]
    for a in out:
        a0,a1=a['base'][0][0],a['base'][-1][0]; xm=(a0+a1)/2; ya=yat(a['base'],xm)
        if any(b is not a and b['base'][0][0]<=a0 and b['base'][-1][0]>=a1 and abs(yat(b['base'],xm)-ya)<.3*sp and b['base'][-1][0]-b['base'][0][0]>1.5*(a1-a0) for b in out): continue
        if a1-a0<1.6*sp and any(b is not a and b['base'][-1][0]-b['base'][0][0]>4*(a1-a0) and b['base'][0][0]<xm<b['base'][-1][0] and -1.0*sp<ya-yat(b['base'],xm)<.45*sp for b in out): continue
        keep.append(a)
    for l in keep:
        if not l['poly']:
            l['poly']=[[x,int(max(0,y-.72*sp))] for x,y in l['base']]+[[x,int(min(H-1,y+.28*sp))] for x,y in l['base'][::-1]]
    keep.sort(key=lambda l:l['base'][0][1]); 
    # order: columns (big x-gaps) then top to bottom
    keep=(order_y([l for l in keep if mid(l['base'])<gx])+order_y([l for l in keep if mid(l['base'])>=gx]) if gx else order(keep,W))+[dict(base=l['base'],poly=l['poly'],n=1) for l in V if l['poly']]
    return W,H,sp,keep
def order(L,W):
    """Two columns when a vertical gap near the middle is crossed by hardly any line."""
    if len(L)>=8:
        best=None
        for g in range(30,71):
            x=W*g/100; c=[l for l in L if l['base'][0][0]+.01*W<x<l['base'][-1][0]-.01*W]
            left=sum(l['base'][-1][0]<=x+.01*W for l in L); right=len(L)-len(c)-left
            if min(left,right)>=4 and len(c)<=.06*len(L) and (best is None or (len(c),abs(g-50))<best[:2]): best=(len(c),abs(g-50),x)
        if best:
            x=best[2]; mid=lambda l:(l['base'][0][0]+l['base'][-1][0])/2
            return order_y([l for l in L if mid(l)<x])+order_y([l for l in L if mid(l)>=x])
    return order_y(L)
def order_y(L): 
    xs=[l['base'][0][0] for l in L]; x0=median(xs) if xs else 0
    return sorted(L,key=lambda l:yat(l['base'],max(l['base'][0][0],min(x0,l['base'][-1][0]))))
def page(f):
    r=ET.parse(f).getroot(); pg=r.find('.//{*}Page'); W,H=int(pg.get('imageWidth')),int(pg.get('imageHeight')); L=[]
    for t in pg.iter('{%s}TextLine'%r.tag[1:].split('}')[0]):
        b=t.find('{*}Baseline'); c=t.find('{*}Coords'); b=pts(b.get('points')) if b is not None else []; c=pts(c.get('points')) if c is not None else []
        if len(b)<2 and c: ys=[p[1] for p in c]; xs=[p[0] for p in c]; y=int(max(ys)-.25*(max(ys)-min(ys))); b=[[min(xs),y],[max(xs),y]]
        if len(b)>=2: L.append(dict(id=t.get('id'),base=b,poly=c,n=1))
    return W,H,spacing([l for l in L if l['base'][-1][0]>l['base'][0][0]]) or H*.025,L
