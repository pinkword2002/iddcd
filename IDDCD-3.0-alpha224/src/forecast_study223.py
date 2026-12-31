"""A new four-policy panel. Do not feed the fork outcomes into training or into this experiment."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from random import Random
from unittest.mock import patch

import bench223 as b
from calibrate221 import world
from data219 import HERE,digest,jsonline,load_rows,save_json,save_rows
from forecast223 import Forecast223
from scenarios221 import signature
from signals221 import cached

LOCK=HERE/"forecast_lock223.json"
DATA=HERE/"forecast223.jsonl.gz"
CASES=("pair","relay")
ARM="forecast223"
ARMS=(ARM,"adaptive223","noeffect223","native223")
N=32
FIRST=32350000
STEPS=2240
require=b.require


def contract():
    names=("forecast223.py","forecast_plan223.md","forecast_study223.py","stats223.py",
           "check223.py","fork_lock223.json","fork_check223.py")
    return dict(lock=b.lock(),arms=list(ARMS),scenes=list(CASES),first=FIRST,worlds=N,
                steps=STEPS,files={q:digest(HERE/q) for q in names})


def lock():
    require(json.loads(LOCK.read_bytes())==contract(),"baseline study changed")
    return digest(LOCK)


def specs():
    rng=Random("IDDCD/223/baseline/prospective")
    for k in range(FIRST,FIRST+N):
        stream=rng.getrandbits(64)
        for c in CASES:
            yield "forecast",k,c,stream,STEPS,ARMS


def generate(spec):
    name,k,c,stream,n,policies=spec
    with cached():
        actor=Forecast223(714,stream=stream)
        with patch.object(b,"make",return_value=actor):
            start=b.trial(k,c,stream,n,ARM)
        model=actor.network222.model
        require(model.last==n-1 and model.samples==(n-12-1)//4+1 and len(model.queue)==3,
                "incomplete prequential forecast history")
        records={ARM:start}
        for m in policies[1:]:
            records[m]=b.trial(k,c,stream,n,m)
    b.compare(spec,records,None)
    return dict(group=name,seed=k,case=c,stream=stream,steps=n,arms=records,
                calendar=signature(world(k,c,n)[1]),packets=None)


def job(args):
    spec,key,folder=args
    path=b.name(folder,spec)
    if not path.exists():
        save_rows(path,[dict(generate(spec),lock=key)])
    b.read(folder,spec,key)
    return path.name


def execute(out,folder,workers):
    key=lock()
    folder.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(workers) as pool:
        for i,result in enumerate(pool.map(job,((s,key,folder) for s in specs())),1):
            if not i%4:
                print(i,2*N,result,flush=True)
    require(lock()==key,"changed during experiment")
    save_rows(out,(b.read(folder,s,key) for s in specs()))
    print(digest(out))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("action",choices=("test","freeze","run"))
    p.add_argument("--out",type=Path,default=DATA)
    p.add_argument("--folder",type=Path,default=HERE/".runtime"/"forecast223")
    p.add_argument("--workers",type=int,default=1)
    opt=p.parse_args()
    if opt.action=="test":
        result=generate(("forecast",32300051,"pair",1240,STEPS,ARMS))
        save_rows(opt.folder/"dev.gz",[result])
        print("developer panel passed")
    elif opt.action=="freeze":
        if not LOCK.exists():
            save_json(LOCK,contract())
        print(lock())
    else:
        execute(opt.out,opt.folder,opt.workers)
