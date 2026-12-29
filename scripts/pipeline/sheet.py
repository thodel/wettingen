import json,re
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
P=json.load(open('pages.json')); f=ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc',22)
S=[p for p in P if (lambda n:n<5 or not re.fullmatch(r'\d{3}[a-z]+',p['key']))(len(json.load(open(f"seg/{p['key']}.json"))['lines']) if Path(f"seg/{p['key']}.json").exists() else 0)]
print(len(S),[p['label'] for p in S])
c=12; w,h=190,260
for q in range(0,len(S),60):
    T=S[q:q+60]; s=Image.new('RGB',(c*w,(len(T)+c-1)//c*h))
    for i,p in enumerate(T):
        im=Image.open(f"img/{p['key']}.jpg"); im.draft('RGB',(600,800)); im.thumbnail((w-4,h-28)); s.paste(im,(i%c*w,i//c*h+26)); ImageDraw.Draw(s).text((i%c*w+4,i//c*h+2),p['label'],font=f,fill='yellow')
    s.save(f'view/sheet{q//60}.jpg',quality=85)
