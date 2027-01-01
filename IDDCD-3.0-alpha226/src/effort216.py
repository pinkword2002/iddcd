"""Process-time profile and optional shared forecasts, outside the primary comparison."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
from random import Random
from statistics import median
from time import process_time_ns

from bench216 import SCENES, check, new_agent
from mind216 import Individual216
from models214 import Competition214
from scenes214 import Habitat214
from state215 import dump

HERE=Path(__file__).resolve().parent
ARMS=("base","full","rival","adaptive","mute","dense","shared")
SEEDS=tuple(range(2169300,2169304))
STEPS=896
REPEATS=2


class Shared216(Competition214):
    """Only for the deterministic 214 predictor. Never cache received outcomes.

    Its predictions depend on x, the current pooled risk and active experts.
    update() computes a loss against that pre-feedback state then changes it.
    No forecast survives that write, including on error.
    """
    def __init__(self):
        super().__init__()
        self.memo={}
        self.requests=self.calculations=self.peak=0

    def predict(self,x):
        self.requests+=1
        if x not in self.memo:
            self.memo[x]=super().predict(x)
            self.calculations+=1
            self.peak=max(self.peak,len(self.memo))
        return self.memo[x]

    def update(self,x,failed):
        try:
            return super().update(x,failed)
        finally:
            self.memo.clear()


class Reuse216(Individual216):
    def _new214(self):
        super()._new214()
        self.models=Shared216()


def sample(k,scene,arm,steps):
    a=Reuse216() if arm=="shared" else new_agent(arm)
    w=Habitat214(k,scene)
    cpu=0
    commands=bytearray()
    compared=sha256()
    for _ in range(steps):
        o,d=w.public,w.gaps
        start=process_time_ns()
        act=a.decide(o,d)
        cpu+=process_time_ns()-start
        r=w.step(act,a.last["tokens"])
        start=process_time_ns()
        a.receive(r)
        cpu+=process_time_ns()-start
        commands.append(act)
        if arm in ("adaptive","shared"):
            compared.update(dump([a._trace,a.bindings,a.last,a.reg.adv,r.gaps,
                                  a.reg.pending,a.models.n,a.models.loss]).encode())
    out=dict(us_per_step=cpu/steps/1000,commands=sha256(commands).hexdigest(),
             lookups=a.queries215,firsts=a.encoded,tokens=a.tokens)
    if arm in ("adaptive","shared"):
        out["decision_digest"]=compared.hexdigest()
        out["requests"]=a.reg.evaluations+2*a.encoded
    if arm=="shared":
        check(a.models.requests==out["requests"],"forecast count")
        check(a.models.peak<=40,"unbounded cache")
        out.update(calculations=a.models.calculations,peak_entries=a.models.peak)
    return out


def summarize(rows):
    check(len(rows)==len(SCENES)*len(SEEDS)*REPEATS,"missing profile")
    keys=set()
    for item in rows:
        key=(item["seed"],item["scene"],item["repeat"])
        check(key not in keys,"duplicate profile")
        keys.add(key)
        r=item["arms"]
        check(set(r)==set(ARMS),"missing profile arm")
        for name in ("commands","decision_digest","requests","firsts","tokens","lookups"):
            check(r["adaptive"][name]==r["shared"][name],"inexact prediction sharing",name)
    timing={m:median(v["arms"][m]["us_per_step"] for v in rows) for m in ARMS}
    total=sum(v["arms"]["shared"]["requests"] for v in rows)
    computed=sum(v["arms"]["shared"]["calculations"] for v in rows)
    return dict(median_us=timing,requested=total,computed=computed,
                peak=max(v["arms"]["shared"]["peak_entries"] for v in rows),
                skipped_fraction=1-computed/total,steps=STEPS*len(rows)*len(ARMS))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    args=p.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    rng=Random(2169321)
    for m in ARMS:
        sample(2160290,"switch",m,128)
    rows=[]
    for repeat in range(REPEATS):
        for k in SEEDS:
            for scene in SCENES:
                order=list(ARMS)
                rng.shuffle(order)
                data={m:sample(k,scene,m,STEPS) for m in order}
                rows.append(dict(seed=k,scene=scene,repeat=repeat,order=order,arms=data))
    result=dict(python=platform.python_version(),os=platform.system(),
                summary=summarize(rows),records=rows)
    (args.out/"effort216.json").write_text(json.dumps(result,sort_keys=True,indent=2,
                                                        allow_nan=False)+"\n")
    print(result["summary"])


if __name__=="__main__":
    main()
