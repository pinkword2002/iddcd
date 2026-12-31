"""Matched-history checks using an uninterrupted 224 and separately read step flags."""
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter
from fractions import Fraction
from random import Random
from unittest.mock import patch

from check218 import require
import cross224 as cross


def numbers(packed,n):
    code=b64decode(packed,validate=True)
    require(len(code)==7*n,"action record")
    return [(code[j]&7,bool(code[j+2]&16),int.from_bytes(code[j+3:j+7],"little"))
            for j in range(0,len(code),7)]


def repeat(record):
    import horizon224 as h
    from audit218 import record_calls
    from audit220 import NoWorld
    from calibrate221 import world
    from prev212 import Habitat212
    from signals221 import cached
    seed,case,tape=record["spec"]
    with cached(),record_calls() as calls,patch.object(Habitat212,"__getattribute__",NoWorld.read):
        env,parts=world(seed,case,2240)
        line=[p for p in parts for _ in range(p.count)]
        trace=h.roll(h.make(224,tape),env,line,calls,Counter(),224)
    raw=b64decode(record["prefix"][0])+b64decode(record["arms"]["adaptive"][0])
    require(raw==b64decode(trace["log"]),"fork changed the underlying controller",seed)


def residual_spells(logs,at):
    """Post-hoc description only. From the first mask contrast to the first relief."""
    def wait(log):
        return next((j for j,row in enumerate(log[at:]) if not row[1]),None)
    g,a=logs["guarded"],logs["always"]
    return at,wait(g),wait(a)


def verify(policies=False):
    report,rows=cross.inputs("handoff224")
    keys=("adaptive","plain","guarded","always")
    data=[]
    invoked=0
    spells=[]
    for j,r in enumerate(rows):
        z,c,_=r["spec"]
        require(z==32480000+j and c==("pair","cycle","split","relay")[j%4] and
                r["lock"]==report["lock"] and set(r["arms"])==set(keys),"different population")
        pre=numbers(r["prefix"][0],1024)
        paths={k:numbers(r["arms"][k][0],1216) for k in keys}
        require(not any(p[2] for p in pre+paths["plain"]),"extra mask in neutral periods")
        for k in ("guarded","always"):
            high=pre[-1][1]
            for n,(_,bad,mask) in enumerate(paths[k]):
                if k=="guarded":
                    require(not (high and mask),"emergency override",j,n)
                high=bad
        for t,(a,b) in enumerate(zip(paths["guarded"],paths["always"],strict=True)):
            if a==b:
                continue
            require(a[2]==0 and b[2]!=0 and (paths["always"][t-1][1] if t else pre[-1][1]),
                    "divergence before the guard could matter",j,t)
            spells.append(residual_spells(paths,t))
            invoked+=1
            break
        counts={k:sum(bad for cmd,bad,mask in path) for k,path in paths.items()}
        saved=report["by_world"][j]
        require(saved["seed"]==z and saved["scene"]==c and
                all(saved["metrics"][k]["S"]==v for k,v in counts.items()),"incorrect S",j)
        data.append(counts)
        if policies:
            repeat(r)
            if not (j+1)%16:
                print(j+1, "uninterrupted natural histories",flush=True)
    require(len(data)==report["worlds"]==96 and report["steps"]==565248,"coverage")
    rng=Random(32480971)
    by_scene=[list(range(c,96,4)) for c in range(4)]
    draws=[bytes(rng.choice(group) for group in by_scene for _ in group) for _ in range(50000)]
    for a,b in (("guarded","adaptive"),("guarded","plain"),("always","adaptive"),("always","guarded")):
        delta=[Fraction(x[a]-x[b],1216) for x in data]
        cross.match(delta,draws,report["tests"][a+"-"+b])
    observed=[(x,y) for _,x,y in spells if x is not None and y is not None]
    print("exploratory: residual steps above threshold before relief",
          dict(prefix=max(x[0] for x in spells),uncensored=len(observed),
               guarded_steps=sum(x for x,y in observed),always_steps=sum(y for x,y in observed),
               slower=sum(x>y for x,y in observed),faster=sum(x<y for x,y in observed),
               same=sum(x==y for x,y in observed)))
    print("matched-history comparisons and four intervals verified",invoked,"guard challenges",
          2240*len(data) if policies else 0,"uninterrupted action replays")


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--policies",action="store_true")
    verify(p.parse_args().policies)
