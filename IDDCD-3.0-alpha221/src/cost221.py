"""CPU process time only, no simulator, plugins, test checks or disk in the timed region."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import platform
from random import Random
from statistics import fmean,median
from time import process_time_ns
from bench221 import agent as make
from check218 import require as check
from world221 import World221,EXPERIMENTS
from scenes217 import World217
from state215 import encode_state

HERE=Path(__file__).resolve().parent
ARMS=("adaptive221","adaptive220","local","rival221","passive221","undamped221","nochange221","shadow")
SCENES=("wide48","single12","near96","pulses","patch")
STEPS=2400
SEEDS=(32172001,32172002,32172003)


def profile(seed,scene,arm,steps=STEPS):
    a=make(arm,seed+700)
    w=(World221 if scene in EXPERIMENTS else World217)(seed,scene)
    action=bytearray()
    select=receive=0
    for i in range(steps):
        o,d=w.public,w.gaps
        t=process_time_ns()
        cmd=a.decide(o,d)
        select+=process_time_ns()-t
        action.append(cmd)
        receipt=w.step(cmd,a.last["tokens"])
        t=process_time_ns()
        a.receive(receipt)
        receive+=process_time_ns()-t
    size=None if arm in ("rival221","local") else len(encode_state(a))
    return dict(us=(select+receive)/1000/steps,decide_us=select/1000/steps,
                receive_us=receive/1000/steps,end_bytes=size,
                reads=a.queries215,tokens=a.tokens,paid=a.queries,
                commands=sha256(action).hexdigest())


def stable(x):
    return {k:v for k,v in x.items() if k not in ("us","decide_us","receive_us")}


def summarize(rows):
    check(len(rows)==len(SEEDS)*len(SCENES)*2,"profile size")
    table={}
    paired={}
    rng=Random(32172000)
    for j,x in enumerate(rows):
        expected=list(ARMS)
        rng.shuffle(expected)
        check(expected==x["order"] and set(x["arms"])==set(expected),"profile order")
        key=x["seed"],x["scene"]
        check(key==(SEEDS[j//len(SCENES)%len(SEEDS)],SCENES[j%len(SCENES)]) and
              x["repeat"]==j//(len(SEEDS)*len(SCENES)),"profile population")
        result={m:stable(x["arms"][m]) for m in ARMS}
        check(paired.setdefault(key,result)==result,"profile replay diverged")
    for arm in ARMS:
        data=[r["arms"][arm] for r in rows]
        table[arm]={k:median(x[k] for x in data) for k in ("us","decide_us","receive_us")}
        table[arm].update({k:fmean(x[k] for x in data) for k in ("reads","paid","tokens")})
        if data[0]["end_bytes"] is not None:
            table[arm]["end_bytes"]=median(x["end_bytes"] for x in data)
    return dict(steps=len(rows)*STEPS*len(ARMS),summary=table)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    a=p.parse_args()
    for m in ARMS:
        profile(32172009,"switch",m,128)
    rng=Random(32172000)
    runs=[]
    for repeat in range(2):
        for k in SEEDS:
            for s in SCENES:
                order=list(ARMS)
                rng.shuffle(order)
                runs.append(dict(repeat=repeat,seed=k,scene=s,order=order,
                                 arms={m:profile(k,s,m) for m in order}))
    result=summarize(runs)
    a.out.mkdir(exist_ok=True,parents=True)
    (a.out/"cost221.json").write_text(json.dumps(dict(python=platform.python_version(),
        os=platform.system(),runs=runs,**result),sort_keys=True,allow_nan=False,indent=2)+"\n")
    print({m:round(r["us"],1) for m,r in result["summary"].items()})
