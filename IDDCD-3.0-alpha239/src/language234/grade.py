"""Deterministic scoring, exact exchange of discordant items. Run from project root."""
from pathlib import Path
from collections import Counter
from math import comb
import random,sys,hashlib,json
ROOT=Path(__file__).resolve().parent
if __name__=="__main__":
    sys.path.insert(0,str(ROOT.parent))
from words234 import CODES,Compiled234,simple,abstain

def data():
    for seal in ("seal","outputs"):
        for row in (ROOT/(seal+".sha256")).read_text().splitlines():
            h,p=row.split()
            if hashlib.sha256((ROOT.parent/p).read_bytes()).hexdigest()!=h:
                raise RuntimeError(p)
    read=lambda name:json.loads((ROOT/(name+".json")).read_bytes())
    src,blind=read("source"),read("blind")
    random.Random("IDDCD/234/hold-out/2027").shuffle(src)
    if len(src)!=120 or len(set(r["text"] for r in src))!=120 or not all(
       v["id"]==i and v["text"]==r["text"] for i,(r,v) in enumerate(zip(src,blind,strict=True),1)):
        raise ValueError("tampered shuffle")
    examples={r["text"] for r in read("pilot")}
    if any(row["text"] in examples for row in src):
        raise ValueError("duplicate example")
    return src

def adapters(rows):
    out=dict(simple=simple,abstain=abstain)
    words=[q["text"] for q in rows]
    for name in ("plain","guided"):
        codes=(ROOT/(name+".txt")).read_text().strip()
        out[name]=Compiled234(zip(words,codes,strict=True))
        if name=="guided":
            out["rotated"]=Compiled234(zip(words,codes[1:]+codes[:1],strict=True))
    return out

def score():
    rows=data()
    good={}
    counts={}
    gold=Counter((r["group"],r["gold"]) for r in rows)
    if len(gold)!=20 or set(gold.values())!={6}:
        raise ValueError("unbalanced labels")
    for name,decode in adapters(rows).items():
        good[name]=[]
        crossed={label:dict.fromkeys(CODES,0) for label in CODES}
        per=dict.fromkeys(sorted({k[0] for k in gold}),0)
        severe=0
        errors=[]
        for j,row in enumerate(rows,1):
            y=row["gold"]
            g=decode(row["text"])
            crossed[y][g]+=1
            good[name].append(g==y)
            if g!=y:errors.append(j)
            per[row["group"]]+=int(g==y)
            severe+=int(y in ("C","U") and g in ("Y","N"))
        counts[name]=dict(correct=sum(good[name]),confusion=crossed,per=per,over=severe,
                          mistakes=errors)
    tests={}
    for a,b in (("plain","simple"),("guided","simple"),("guided","plain")):
        tally=Counter(zip(good[a],good[b],strict=True))
        u,v=tally[True,False],tally[False,True]
        n=u+v
        p=min(1.,6*sum(comb(n,i) for i in range(min(u,v)+1))/(2**n))
        tests[a+"/"+b]=dict(wins=u,losses=v,adjusted=p)
    return dict(scores=counts,paired=tests)

if __name__=="__main__":
    result=score()
    path=ROOT/"grades.json"
    blob=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    if sys.argv[1:]==["write"] and not path.exists():
        with path.open("xb") as h:h.write(blob)
    if path.read_bytes()!=blob:raise RuntimeError("different grades")
    print({k:(q["correct"],q["over"]) for k,q in result["scores"].items()},result["paired"])
