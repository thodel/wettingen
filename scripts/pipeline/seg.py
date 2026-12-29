"""seg.py IMGDIR OUTDIR [shard n]: kraken blla baselines and outlines per image, original pixels."""
import sys,json,time
from pathlib import Path
from PIL import Image; Image.MAX_IMAGE_PIXELS=None
import torch
from kraken import blla
src,out=Path(sys.argv[1]),Path(sys.argv[2]); s,n=(int(sys.argv[3]),int(sys.argv[4])) if len(sys.argv)>4 else (0,1)
out.mkdir(exist_ok=True)
for f in sorted(src.glob('*.jpg'))[s::n]:
    o=out/(f.stem+'.json')
    if o.exists(): continue
    t=time.time()
    try:
        im=Image.open(f).convert('RGB'); W,H=im.size; k=min(1,3000/max(W,H)); im=im.resize((round(W*k),round(H*k)),Image.LANCZOS)
        r=blla.segment(im,device=__import__('os').environ.get('DEV','cpu'))
        up=lambda pts:[[min(W-1,max(0,round(x/k))),min(H-1,max(0,round(y/k)))] for x,y in pts]
        L=[dict(base=up(l.baseline),poly=up(l.boundary or [])) for l in r.lines]
        o.write_text(json.dumps(dict(w=W,h=H,lines=L))); print(f.stem,len(L),round(time.time()-t,1),flush=True)
    except Exception as e: print(f.stem,'ERR',type(e).__name__,str(e)[:150],flush=True)
