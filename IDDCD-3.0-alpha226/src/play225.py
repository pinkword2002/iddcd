"""Create a single local HTML with the matched 192-step branches. No network."""
from argparse import ArgumentParser
from base64 import b64encode
from pathlib import Path
from struct import Struct
from math import fsum,prod
import forecast225 as f
from calibrate221 import calendar
from data219 import HERE,digest,atomic,load_rows,jsonline
from lab225 import require,readback
from horizon224 import unpack
from horizon224_check import physics,change,close

OUTPUT=HERE.parent/"IDDCD-3.0-Alpha-225-replay.html"
TEMPLATE=HERE/"player225.template.html"
WIRE=Struct("<HBI5H")
TAG="__DATA_225__"
H=192


def raw_path(row,root,ticks,start,previous):
    events=unpack(row["actions"],H)
    history,_=physics(events,root,ticks,start,previous)
    data=bytearray()
    for (mark,flag,mask),(_,gap,*_) in zip(events,history[1:],strict=True):
        data.extend(WIRE.pack(mark,flag,mask,*(round(d*65535) for d in gap)))
    s=[sum(bool(z[1]&16) for z in events[:h])/h for h in (12,48,H)]
    require(close(s[-1],row["final"]["means"]),"mismatched S")
    return b64encode(data).decode("ascii"),s


def expect(group):
    ps=group["event"][2]
    return fsum(q["final"]["means"]*prod(p if bit=="1" else 1-p for bit,p in zip(key,ps))
                for key,q in group["trials"].items())


def rows(dev):
    if not dev:
        yield from zip(f.specs(),readback(f.NAME,f.check(),f.specs()),strict=True)
        return
    path=HERE/".runtime"/f.NAME/f.check()
    for item in sorted(path.glob("*.jsonl.gz"))[:16]:
        raw,=load_rows(item)
        yield raw["spec"],raw["result"]


def generate(dev=False):
    index={}
    windows=[]
    histories=0
    samples=0
    for (seed,case,stream),row in rows(dev):
        samples+=1
        initial,ticks,*_=calendar(seed,case,f.SIZE)
        actual=unpack(row["factual"],f.SIZE)
        states,_=physics(actual,initial,ticks,0,[])
        for q in row["tests"]:
            group=q["by"]["learn"]
            start,ids,p,factual,_=group["event"]
            branches={}
            for code,b in group["trials"].items():
                data,cost=raw_path(b,states[start],ticks,start,actual[start-31:start])
                ref=index.setdefault(data,len(index))
                branches[code]=[ref,cost]
                histories+=1
                if code==factual:
                    require(unpack(b["actions"],H)==actual[start:start+H],"route drift")
            delta=[[change({z:v[1][h] for z,v in branches.items()},j,p)
                       for h in range(3)] for j in range(len(ids))]
            windows.append(dict(seed=seed,scene=case,step=start+1,ids=ids,
                   p=p,factual=factual,branches=branches,target=delta,
                   pred=[e[0] for e in group["forecast"]["estimates"]],
                   credit=group["trials"][factual]["final"]["credit"],
                   learn=expect(group),base=expect(q["by"]["base"])))
    require(windows and (dev or samples==f.N),"missing demonstration data")
    return dict(samples=samples,paths=list(index),windows=windows,histories=histories,
                origin="开发预览" if dev else digest(HERE/(f.NAME+".jsonl.gz")))


def render(dev=False):
    raw=TEMPLATE.read_text(encoding="utf8")
    require(raw.count(TAG)==1 and not any(k in raw for k in ("https:","fetch(","http://cdn")),
            "external dependency or template error")
    return raw.replace(TAG,jsonline(generate(dev)).replace("<","\\u003c")).encode("utf8")


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",type=Path)
    p.add_argument("--dev",action="store_true")
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    path=args.out or OUTPUT
    if args.dev and (not args.out or path.resolve()==OUTPUT.resolve()):
        p.error("developer previews need their own --out path")
    data=render(args.dev)
    if args.check:
        require(path.read_bytes()==data,"stale episode viewer")
    else:
        atomic(path,lambda stream:stream.write(data))
    print(path.name,len(data),digest(path))
