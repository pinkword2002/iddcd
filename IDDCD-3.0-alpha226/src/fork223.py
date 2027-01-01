"""Prospective short authorization forks. A branch is never observed by the original policy."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random
from unittest.mock import patch

from audit217 import check_six
from audit218 import record_calls
from audit220 import NoWorld
import bench223 as b
from calibrate221 import world
from data219 import HERE,digest,jsonline,save_json,save_rows,load_rows
from physical221 import decode,SHORT,same
from prev212 import Habitat212
from rights223 import D,P,WINDOW
from scenarios221 import advance,enter,SITE
from signals221 import cached

require=b.require
FIRST,N,LENGTH=32340000,32,2240
CASES=("pair","relay")
DATA=HERE/"fork223.jsonl.gz"
LOCK=HERE/"fork_lock223.json"


def contract():
    names=("fork223.py","fork_plan223.md")
    return dict(primary=b.lock(),files={f:digest(HERE/f) for f in names},
                first=FIRST,n=N,scenes=list(CASES),length=LENGTH,window=WINDOW)


def check():
    require(contract()==json.loads(LOCK.read_bytes()),"fork study changed")
    return digest(LOCK)


def specs():
    rng=Random("IDDCD/223/prospective-fork")
    for k in range(FIRST,FIRST+N):
        stream=rng.getrandbits(64)
        for scene in CASES:
            yield k,scene,stream


def preselection(a,chosen,diff):
    """Use actual vote masks for all eligible singletons and relevant pairs, before drawing."""
    g=a.network222
    masks=g._masks(a.t,True)
    available={i:(max(.01,p.margin),p) for i,p in g.nodes.items()
               if masks[i]&P and g.profile[i]["cap"]&D}
    own=[v for v in available.values() if not v[1].source]
    other=sorted(i for i,v in available.items() if v[1].source)
    lens=a.planning_view()
    tests=[(SITE[s],g.memory.encode(a.t,item)) for s,item in a.wm.service.items()
           if s not in lens and item[2]+1<a.t]
    def mask(*ids):
        team=own+[available[i] for i in ids]
        return sum(1<<s for s,x in tests if g.evaluate(x,team)[0])
    base=mask()
    single={i:mask(i) for i in other}
    extra={}
    for ident,bits in zip(chosen,diff,strict=True):
        x=single[ident]
        require(x!=base and x^base==sum(1<<s for j,(s,_) in enumerate(tests)
                                       if (bits>>j)&1),"wrong independent effect")
        sign=available[ident][1].sign
        against=[j for j in other if available[j][1].sign!=sign]
        for j in other:
            if j in chosen:
                continue
            if j in against and single[j]==base and mask(ident,j)!=x:
                extra.setdefault("veto",(ident,j))
            if j not in against and single[j]==x and all(
                    mask(ident,k)==mask(j,k) for k in against):
                extra.setdefault("copy",(ident,j))
    return extra


def step(a,w,part,calls,tally):
    enter(w,part)
    before=a.queries215
    o=w.public
    cmd=NoWorld.call(a.decide,o,w.gaps)
    check_six(a,o,cmd,w.t+1,calls,tally)
    calls.clear()
    reads=a.queries215-before
    offer=a._view["offer"]
    sig=0 if offer is None else 1+int(offer["kind"]=="cross")+2*int(offer["chosen"])
    launch=a._view["started"]
    require(reads==int(sig==3) and launch==(sig==4) and 0<=cmd<=6,"charge")
    fee=a.last["tokens"]
    role=a._report221["probe"] is not None
    mask=sum(1<<SITE[s] for s in a._report222["mask"])
    receipt=advance(w,cmd,fee,part)
    NoWorld.call(a.receive,receipt)
    mark=cmd+(fee<<3)+(reads<<12)+(int(launch)<<15)
    flags=sig+(int(role)<<3)+(int(max(receipt.gaps)>=.75)<<4)+(int(any(receipt.intake))<<5)
    return mark,flags,mask


def branch(actor,world0,line,ids,bits,calls,tally,replace=None):
    a,w=deepcopy((actor,world0),{id(actor.port.bank):actor.port.bank})
    g=a.network222
    g.force=bits
    # Auxiliary alternatives change only the shortlist. Forced settlements have no credit.
    if replace is None:
        out=[step(a,w,line[a.t],calls,tally)]
    else:
        forced=[(0.,-i,1) for i in replace]
        with patch.object(g,"_offers",return_value=forced):
            out=[step(a,w,line[a.t],calls,tally)]
    require(g.opened["ids"]==tuple(replace or ids) and g.opened["z"]==bits and
            g.opened["override"],"incorrect branch")
    g.force=None
    for j in range(WINDOW-1):
        out.append(step(a,w,line[a.t],calls,tally))
    r=g.last_settlement
    require(r["credit"] is None and r["synergy"] is None and g.block is None,
            "forced learning")
    return dict(ledger=out,cost=r["mean"])


def run(spec):
    k,scene,stream=spec
    with cached():
        row=b.trial(k,scene,stream,LENGTH,b.OWN)
    a=b.make(b.OWN,stream)
    w,parts=world(k,scene,LENGTH)
    line=[p for p in parts for _ in range(p.count)]
    actions=list(SHORT.iter_unpack(decode(row["actions"],LENGTH)))
    masks=decode(row["masks"],LENGTH)
    known=[(*v,int.from_bytes(masks[i*3:i*3+3],"little")) for i,v in enumerate(actions)]
    windows={q[0]-1:q for q in row["windows"] if q[-1] is not None}
    taken=set()
    census=Counter()
    tally=Counter()
    selected=[]
    stamp=sha256()
    with cached(),record_calls() as calls,patch.object(Habitat212,"__getattribute__",NoWorld.read):
        NoWorld.test(w)
        for t,part in enumerate(line):
            if t in windows:
                start,ids,groups,diff,p,z,end=windows[t]
                require(a.t==t and a.network222.block is None and max(w.gaps)<.75,"bad start")
                block=(t-b.WARM)//152
                candidates=preselection(a,ids,diff)
                census.update(candidates.keys())
                labels=["first"]+(["pair"] if len(ids)==2 else [])
                tags=[lab for lab in labels if (lab,block) not in taken]
                taken.update((lab,block) for lab in tags)
                tests={q:v for q,v in candidates.items() if (q,block//4) not in taken}
                taken.update((q,block//4) for q in tests)
                record=dict(start=start,tags=tags,slots=ids,tests={},branches={})
                branches=record["branches"]
                if tags:
                    for bits in product((False,True),repeat=len(ids)):
                        code="".join(str(int(x)) for x in bits)
                        result=branch(a,w,line,ids,bits,calls,tally)
                        if bits==z:
                            require(result["ledger"]==known[t:t+WINDOW] and same(result["cost"],end[0]),
                                    "factual branch failed")
                        branches[code]=result
                for q,(u,v) in tests.items():
                    bits=tuple(i==u for i in ids)
                    code="".join(str(int(x)) for x in bits)
                    if code not in branches:
                        branches[code]=branch(a,w,line,ids,bits,calls,tally)
                    use=(u,v) if q=="veto" else (v,)
                    alt=branch(a,w,line,ids,(True,)*len(use),calls,tally,use)
                    require((alt["ledger"][0][2]==branches[code]["ledger"][0][2])==(q=="copy"),
                            "wrong support classification")
                    record["tests"][q]=dict(lead=u,extra=v,ref=code,alt=alt)
                if branches:
                    selected.append(record)
            got=step(a,w,part,calls,tally)
            require(got==known[t],"policy divergence",spec,t)
            f=a.network222.trace
            stamp.update(repr((f["rights"],f["current"])).encode())
            if t in windows:
                q=a.network222.opened
                require([q[j] for j in ("start","ids","groups","diff","p","z")]==windows[t][:-1],
                        "selection changed")
    require(a.report223()==row["summary"] and stamp.hexdigest()==row["rights"],"trace changed")
    return dict(seed=k,scene=scene,stream=stream,factual=row,forks=selected,
                eligible=dict(census),recheck_and_fork_routes=dict(tally))


def dispatch(job):
    root,tag,spec=job
    path=root/("%s-%s.jsonl.gz"%spec[:2])
    if not path.exists():
        save_rows(path,[dict(run(spec),lock=tag)])
    one,=load_rows(path)
    require(one["lock"]==tag and (one["seed"],one["scene"],one["stream"])==spec,"wrong source")
    return path


def execute(workers,out,folder):
    tag=check()
    jobs=[(folder,tag,spec) for spec in specs()]
    with ProcessPoolExecutor(workers) as pool:
        results=[]
        for i,f in enumerate(pool.map(dispatch,jobs),1):
            if not i%4:
                print(i,len(jobs),f.name,flush=True)
            results.append(f)
    require(check()==tag,"changed study")
    save_rows(out,(next(load_rows(f)) for f in results))
    print(digest(out))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("action",choices=("test","freeze","run"))
    p.add_argument("--workers",type=int,default=1)
    p.add_argument("--out",type=Path,default=DATA)
    p.add_argument("--folder",type=Path,default=HERE/".runtime"/"fork223")
    args=p.parse_args()
    if args.action=="test":
        for i in range(2):
            result=run((32300041+i,CASES[i],1240+i))
            print(result["eligible"],len(result["forks"]),flush=True)
            save_rows(args.folder/f"dev{i}.gz",[result])
    elif args.action=="freeze":
        if not LOCK.exists():
            save_json(LOCK,contract())
        print(check())
    else:
        execute(args.workers,args.out,args.folder)
