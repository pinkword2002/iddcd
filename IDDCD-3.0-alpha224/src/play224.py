"""Build the local episode viewer from the independent 224 intervention archive."""
from argparse import ArgumentParser
from base64 import b64encode
from statistics import fmean
from pathlib import Path
from struct import Struct
import json

from calibrate221 import calendar
from check218 import require
from data219 import HERE,atomic,load_rows,digest,jsonline
import horizon224 as h
from horizon224_check import physics,change,close
from horizon224_v224 import congruence

WIRE=Struct("<HB5HH")
TEMPLATE=HERE/"player224.template.html"
OUTPUT=HERE.parent/"IDDCD-3.0-Alpha-224-replay.html"
TAG="[__DATA_224__]"


def encode(branch,state,ticks,at,prefix):
    events=h.unpack(branch["log"],h.FOLLOW)
    states,costs=physics(events,state,ticks,at,prefix)
    buffer=bytearray()
    for step,(mark,flags,mask) in enumerate(events,1):
        gaps=states[step][1]
        running=fmean(costs[:step])
        buffer.extend(WIRE.pack(mark,flags,*(round(v*65535) for v in (*gaps,running))))
    for stop,m in zip(h.HORIZONS,branch["means"],strict=True):
        require(close(m,fmean(costs[:stop])),"trajectory changed")
    require(len(buffer)==15*192,"wire width")
    return b64encode(buffer).decode("ascii")


def records(rows,development=False):
    unique={}
    windows=[]
    count=0
    seen=[]
    for row in rows:
        seed,scene=row["seed"],row["scene"]
        seen.append((seed,scene,row["stream"]))
        require(row["version"]==224,"wrong generation")
        initial,ticks,_,_=calendar(seed,scene,h.STEPS)
        path=row["path"]
        events={q[0]:q for q in path["events"]}
        known=h.unpack(path["log"],h.STEPS)
        previous,_=physics(known,initial,ticks,0,[])
        require(list(h.sample(path["events"]))==[(f["at"],f["tags"]) for f in row["forks"]],
                "window selection differs")
        for f in row["forks"]:
            at,pool=f["at"],f["paths"]
            _,ids,prob,factual,_=events[at]
            require(set(h.arms(len(ids)))==set(pool) and
                known[at:at+h.FOLLOW]==h.unpack(pool[factual]["log"],h.FOLLOW),"missing branch")
            congruence(pool)
            branches={}
            for z,b in sorted(pool.items()):
                raw=encode(b,previous[at],ticks,at,known[at-31:at])
                ref=unique.setdefault(raw,len(unique))
                branches[z]=[ref,b["means"]]
                count+=1
            actual=pool[factual]["credit"]
            marginal=[[change({z:v[1][k] for z,v in branches.items()},i,prob)
                    for k in range(3)] for i in range(len(ids))]
            windows.append(dict(w=seed,s=scene,step=at+1,ids=ids,p=prob,z=factual,b=branches,
                e=actual["12"]["action"],sc=[actual[key]["credit"] for key in ("12","48")],
                marginal=marginal,first="first" in f["tags"]))
    require(development or seen==list(h.specs()),"cohort coverage")
    require(count and windows,"no windows")
    return dict(forks=windows,paths=list(unique),branches=count,worlds=len({r[0] for r in seen}),
                histories=len(seen),dev=development)


def render(dev=False):
    if dev:
        files=sorted(h.BASE.glob("dev224-*.gz"))
        data=records([r for path in files for r in load_rows(path)],True)
    else:
        stamp=h.check(224)
        archive=h.archive(224)
        def rows():
            for record in load_rows(archive):
                require(record["lock"]==stamp,"unregistered intervention")
                yield record
        data=records(rows())
        data.update(archive=digest(archive))
    raw=TEMPLATE.read_text(encoding="utf8")
    require(raw.count(TAG)==1 and not any(s in raw for s in ("https:","fetch(","http://cdn")),
            "viewer must be standalone")
    payload=jsonline(data).replace("<","\\u003c")
    return raw.replace(TAG,payload).encode("utf8")


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",type=Path)
    p.add_argument("--dev",action="store_true",help="preview with separate development fixtures")
    p.add_argument("--check",action="store_true")
    opt=p.parse_args()
    if opt.dev and opt.out is None:
        p.error("set a separate --out for development")
    target=opt.out or OUTPUT
    if opt.dev and target.resolve()==OUTPUT.resolve():
        p.error("development data require a separate target")
    html=render(opt.dev)
    if opt.check:
        require(target.read_bytes()==html,"viewer differs")
    else:
        atomic(target,lambda f:f.write(html))
    print(target,len(html),digest(target))
