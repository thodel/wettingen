"""Zweiter, unabhängiger Durchgang mit dem eigenen Tagger der DH Bern (dh-unibe/koenigsfelden-ner-v1, Flair) → ner/flair.jsonl

    <python mit flair> scripts/pipeline/ner_flair.py best-model.pt [N M [ab Stück]]

Das Modell ist an den Urkunden von Königsfelden gelernt, also an deutschen Texten; im Latein sagt es weniger.
Fenster von 60 Wörtern mit 15 Wörtern Umgebung, über die Zeilen eines Stücks hinweg."""
import json,re,sys
import torch,flair
from flair.data import Sentence
from flair.models import SequenceTagger
from ner import R,jsonl,pieces,plain
flair.device=torch.device('cpu'); torch.set_num_threads(4); torch.backends.mkldnn.enabled=False  # oneDNN bricht bei einzelnen Formaten ab
STEP,CON=60,15
n,m=(int(sys.argv[2]),int(sys.argv[3])) if len(sys.argv)>3 else (0,1)
T=SequenceTagger.load(sys.argv[1]); X=pieces(jsonl(R/'data/pages.jsonl'))[n::m]; ab=int(sys.argv[4]) if len(sys.argv)>4 else 0; out=open(R/f'ner/flair-{n}.jsonl','a' if ab else 'w')
for c in range(ab,len(X),20):
    jobs=[]
    for x in X[c:c+20]:
        tok=[]
        for k,l,raw in x:
            s,pos=plain(raw)
            for g in re.finditer(r'\w+|[^\w\s]',s): tok.append((g.group(),k,l,pos[g.start()],pos[g.end()-1]+1))
        jobs+=[(tok,a,max(0,a-CON),Sentence([w[0] for w in tok[max(0,a-CON):a+STEP+CON]])) for a in range(0,len(tok),STEP)]
    T.predict([j[3] for j in jobs],mini_batch_size=16)
    for tok,a,lo,st in jobs:
        for sp in st.get_spans(T.label_type):
            i,j=lo+sp.tokens[0].idx-1,lo+sp.tokens[-1].idx-1
            if not a<=i<a+STEP: continue
            at=[]
            for w in tok[i:j+1]:
                if at and at[-1][:2]==[w[1],w[2]]: at[-1][3]=w[4]
                else: at.append([w[1],w[2],w[3],w[4]])
            out.write(json.dumps({'at':at,'t':sp.tag,'s':round(sp.score,3)})+'\n')
    out.flush(); print(min(c+20,len(X)),'/',len(X),flush=True)
