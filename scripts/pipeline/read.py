"""read.py KEYFILE OUT.jsonl [-j N] [--effort low]: Opus 5.6 reads numbered lines through Claude Code. Resumable."""
import argparse,json,subprocess,shutil,tempfile,threading,math,time,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
import geo
Image.MAX_IMAGE_PIXELS=None
MODEL='claude-opus-5-6'; R='.'
F=lambda s: ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc',max(12,int(s)))
def layout(k,cand): return (*geo.kraken(f'{R}/seg/{k}.json'),'kraken')
def tiles(k,W,H,sp,L,d):
    im=Image.open(f'{R}/img/{k}.jpg').convert('RGB')
    if im.size!=(W,H): im=im.resize((W,H),Image.LANCZOS)
    ov=im.copy(); dr=ImageDraw.Draw(ov); f=F(max(sp*.6,W/110))
    for i,l in enumerate(L,1):
        dr.line([tuple(p) for p in l['base']],fill=[(220,0,0),(0,90,220)][i%2],width=max(2,W//1100)); x,y=l['base'][0]; dr.text((max(0,x-f.size*1.3),y-f.size),str(i),fill=(0,130,0),font=f)
    ov.thumbnail((1900,1900)); ov.save(d/'overview.jpg',quality=88)
    few=len(L)<12
    if few: r=im.copy(); r.thumbnail((1900,1900)); r.rotate(180,expand=True).save(d/'rotated.jpg',quality=88)
    if not few:
        xs=[p[0] for l in L for p in l['base']]; ys=[p[1] for l in L for p in l['base']]
        x0,x1=max(0,min(xs)-sp*1.2),min(W,max(xs)+sp*1.2); y0,y1=max(0,min(ys)-sp*2),min(H,max(ys)+sp*1.2)
    else: x0,y0,x1,y1=0,0,W,H
    s=min(1.6,max(46/sp,.1))
    if few: s=min(1.0,max(W,H) and 3500/max(W,H)); s=max(s,min(1.6,1700/max(W,H)))
    TW,TH=1850,1250
    nx=max(1,math.ceil((x1-x0)*s/TW)); ny=max(1,math.ceil((y1-y0)*s/TH))
    while nx*ny>16: s*=.9; nx=max(1,math.ceil((x1-x0)*s/TW)); ny=max(1,math.ceil((y1-y0)*s/TH))
    names=[]; ox=(x1-x0)/nx*.06 if nx>1 else 0; oy=sp*1.6 if ny>1 else 0
    for r in range(ny):
        for c in range(nx):
            a0=max(0,x0+(x1-x0)*c/nx-ox); a1=min(W,x0+(x1-x0)*(c+1)/nx+ox); b0=max(0,y0+(y1-y0)*r/ny-oy); b1=min(H,y0+(y1-y0)*(r+1)/ny+oy)
            t=im.crop((int(a0),int(b0),int(a1),int(b1))); t=t.resize((max(1,round(t.width*s)),max(1,round(t.height*s))),Image.LANCZOS); g=64
            q=Image.new('RGB',(t.width+g,t.height),'white'); q.paste(t,(g,0)); dq=ImageDraw.Draw(q); ft=F(24)
            for i,l in enumerate(L,1):
                bx0,bx1=l['base'][0][0],l['base'][-1][0]
                if bx1<bx0 or bx1<a0+2 or bx0>a1-2: continue
                at=max(a0,bx0); y=(geo.yat(l['base'],at)-b0)*s
                if not 0<y<t.height+5: continue
                if bx0<=a0+90/s: dq.text((6,y-26),str(i),fill=(0,120,0),font=ft)
                else: dq.text((g+(bx0-a0)*s-34,y-26),str(i),fill=(0,150,0),font=F(20))
            n=f'tile_r{r+1}_c{c+1}.jpg'; q.save(d/n,quality=90); names.append(n)
    return names,nx,ny
def message(d,names,nx,ny,L,mode):
    n=len(L)
    m=f"\n\n# The page\n\n{d}/overview.jpg shows the whole page; a line finder has drawn {n} numbered baselines on it (green numbers at the start of each line). "
    m+=f"The enlarged details are {', '.join(str(d/x) for x in names)} ({ny} row(s) from top to bottom, {nx} column(s) from left to right, overlapping). In them the green numbers are the same line numbers, mostly in the white margin. Open the overview and every detail with the Read tool (all in one go) and transcribe from the enlarged details. A long line runs through all columns of a row: join its parts without repeating the overlap.\n\n"
    if len(L)<12: m+=f"{d}/rotated.jpg is the whole page turned by 180 degrees, for writing that stands upside down (coordinates always refer to overview.jpg).\n\n"
    m+="# The answer\n\nOne row per written line, in reading order (a column to its end before the next), fields separated by ' | ', nothing else, no remarks:\n\n12 | t | text of the line with number 12\n7+8 | t | when the numbers 7 and 8 mark parts of one and the same written line: its whole text once\n"
    m+="x0,y0,x1,y1 | t | text of a written line that has no number; the box around it in thousandths of the width and height of the overview image\n\nThe second field is the kind of the line: h = heading of a document or section (display script or centred above a text; every line of it); s = first line of a new document or section that has no heading of its own; t = running text, also witness lists and signatures below a document; m = note in the margin (after the text line beside which it begins); f = folio or page number of the leaf, old or new; p = stamp or modern pencil note, slip or library label; z = short description of a drawing, coat of arms or sign. Notes in the margin and folio numbers are never joined with the line of text beside them, even if the line finder ran them together: give them their own row with a box.\n\nA number without writing (stain, seal, fold, ruler, single flourish) is left out. The line finder errs: a line may have no number, a number may stand in the middle of a line. The text decides. Writing that stands upside down or sideways is transcribed too. If the page has no writing at all, answer only: LEER"
    return m
def main():
    a=argparse.ArgumentParser(); a.add_argument('keys'); a.add_argument('out'); a.add_argument('-j',type=int,default=4); a.add_argument('--effort',default='low'); a.add_argument('--keep'); a.add_argument('--root',default='.'); a=a.parse_args(); global R; R=a.root
    cand={}
    P=Path('prompt.md').read_text(); out=Path(a.out); done={json.loads(l)['key'] for l in out.open()} if out.exists() else set()
    keys=[k for k in Path(a.keys).read_text().split() if k not in done]; lock=threading.Lock(); fails=[0]
    def one(k):
        if fails[0]>=6: return
        d=Path(tempfile.mkdtemp(prefix='wt-')).resolve()
        try:
            W,H,sp,L,mode=layout(k,cand); names,nx,ny=tiles(k,W,H,sp,L,d); j=None; t0=time.time()
            if a.keep: shutil.copytree(d,Path(a.keep)/k,dirs_exist_ok=True)
            for _ in range(2):
                try:
                    r=subprocess.run(['claude','-p','--model',MODEL,'--effort',a.effort,'--allowedTools','Read','--tools','Read','--strict-mcp-config','--setting-sources','','--no-session-persistence','--system-prompt','You transcribe historical manuscript pages.','--output-format','json'],input=P+message(d,names,nx,ny,L,mode),capture_output=True,text=True,timeout=900,cwd=d); j=json.loads(r.stdout)
                    if not j.get('is_error'): break
                except Exception as e: print(k,'retry',type(e).__name__,flush=True)
            if not j or j.get('is_error') or MODEL not in j.get('modelUsage',{}):
                fails[0]+=1; print(k,'FAIL',str((j or {}).get('result'))[:200],flush=True); return
            fails[0]=0
            with lock, out.open('a') as f:
                f.write(json.dumps(dict(**({'geo':[W,H,sp,L]} if mode=='kraken' else {}),key=k,raw=j['result'],mode=mode,nlines=len(L),tiles=len(names),effort=a.effort,s=round(time.time()-t0),usd=j.get('total_cost_usd')),ensure_ascii=False)+'\n')
            print(k,mode,len(L),'lines',len(names),'tiles',len(j['result']),'chars',round(time.time()-t0),'s',round(j.get('total_cost_usd') or 0,3),flush=True)
        except Exception as e: print(k,'ERR',type(e).__name__,str(e)[:200],flush=True)
        finally: shutil.rmtree(d,ignore_errors=True)
    with ThreadPoolExecutor(a.j) as ex: list(ex.map(one,keys))
    print('done; failed in a row:',fails[0])
if __name__=='__main__': main()
