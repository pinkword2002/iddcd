"""Post-lock provenance checks for twenty debugging worlds.

Run 'python3 -B guard219.py' to create guard219.json. Run with --check
to repeat all 20 debugging worlds and compare the existing record. Requires
only Python 3.12 and the project files. No main-study results are opened.
"""
from argparse import ArgumentParser
from collections import Counter, deque
from hashlib import sha256
import json
from math import exp, fsum, isclose
from pathlib import Path
from random import Random
from struct import pack, unpack
from unittest.mock import patch

from mind219 import Individual219
from prev212 import Habitat212
from scenes217 import SCENES, World217

HERE = Path(__file__).resolve().parent
SEEDS = range(2195802,2195806)
STEPS = 512
REFERENCE = "9d3d2b837a16e16b9958558cb511651b16531091"
PRIOR = "b6d247c96a74e8e938566ce1778d398f76fc291606d50d00cc169320e9fc00cc"
SOURCES = ("prev212.py","world213.py","world214.py","mind215.py","mind216.py",
           "benefit217.py","foresight218.py","scope217.py","mind217.py","mind218.py",
           "scenes214.py","scenes217.py","routing219.py","offer219.py","predict219.py",
           "prior219.json","mind219.py","IDDCD-core-designs.md","IDDCD-six-way-interaction.md")


def require(test,*details):
    if not test:
        raise AssertionError(details)


def near(x,y,key):
    require(isclose(x,y,rel_tol=0.,abs_tol=5e-13),key,x,y)


class HiddenWorld(AssertionError):
    pass


def forbidden(world,field):
    raise HiddenWorld(field)


def sources():
    locked = json.loads((HERE/"frozen219.json").read_bytes())
    require(locked["commit"]==REFERENCE,"unexpected reference")
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in SOURCES}
    require(files["prior219.json"]==PRIOR and all(locked["files"][k]==v for k,v in files.items()),
            "frozen runtime or prior changed")
    files["guard219.py"] = sha256((HERE/"guard219.py").read_bytes()).hexdigest()
    return files


def evaluate(model,x):
    """Independent tree walker with explicit binary32 inputs, no ML package."""
    fmt = "<"+str(len(x))+"f"
    values = unpack(fmt,pack(fmt,*x))

    def read(name):
        spec = model["heads"][name]
        s = spec["intercept"]
        for tree in spec["trees"]:
            j = 0
            while isinstance(tree[j],list):
                field,cut,left,right = tree[j]
                j = right if values[field]>cut else left
            s += tree[j]
        return s

    c = max(0.,min(1.,read("change")))
    def blend(name):
        return (1.-c)*model["stable"][name]+c*read(name)
    return c,blend("gap"),blend("focus"),blend("severe"),read("mid")


def probability(score,c):
    z = max(-24.,min(24.,(score-.006)*300.))
    return min(.9,max(.1,.1+.8*c/(1.+exp(-z))))


class Guard219(Individual219):
    """Compare the live decision to a shadow calculation on pre-coin inputs."""
    def __init__(self,stream,model):
        super().__init__(714,stream=stream)
        self.reference = model
        self.index = {key:i for i,key in enumerate(model["fields"])}
        self.checked = {}
        self.candidates = 0
        self.packet = None

    def _select219(self,options):
        require(self._map219 is not None and 1<=len(options)<=2,"invalid choice set")
        o,d = self.packet
        idx = self.index
        preds = []
        for z,x in options:
            require(len(x)==len(idx) and z["start"]==self.t+1 and z["origin"]==o.site,
                    "misaligned public input")
            require(bool(x[idx["same_destination"]])==(z["ordinary"]==z["target"]) and
                    x[idx["n_checks"]]>=len(options) and x[idx["max_gap"]]==max(d) and
                    x[idx["mean_gap"]]==sum(d)/5. and x[idx["high_count"]]==sum(a>=.75 for a in d),
                    "unexpected precommitment features")
            key = (bool(x[idx["same_destination"]]),x[idx["p_global"]]>=.72,
                   bool(x[idx["focal_target"]]))
            m,u = self.checked.get(key,(0.,0.))
            c,g,h,v,y = evaluate(self.reference,x)
            shift = c*max(-.012,min(.012,u/(m+140.)))
            gain = g+shift
            score = gain+.65*(.2*v+.1*h)
            preds.append(dict(p_change=c,gain=gain,score=score,raw=g,correction=shift,
                              mass=m,p=probability(score,c),p0=probability(score-shift,c),
                              m0=y-.5*g,m1=y+.5*g,mid=y,focus=h,severe=v))
        self.candidates += len(options)
        pick,details = super()._select219(options)
        require(pick==max(range(len(preds)),key=lambda i:preds[i]["score"]),
                "route not selected by predicted score")
        for key,value in preds[pick].items():
            near(value,details[key],key)
        for expected,actual in zip(preds,details["options"],strict=True):
            for key in ("p_change","gain","score"):
                near(expected[key],actual[key],key)
        return pick,details

    def check_settlement(self,t,open_calls,losses):
        out = self.feedback219.last
        if t-11 in open_calls:
            v,initial = open_calls.pop(t-11)
            reward = initial-fsum(losses)/12.
            A,p = float(v["chosen"]),v["p"]
            q = (A-p)*(reward-(1.-p)*v["m1"]-p*v["m0"])/(p*(1.-p))
            require(out and out["start"]==t-11 and out["stop"]==t,"missing late outcome")
            near(q,out["score"],"chosen-lane correction")
            key = v["stratum"]
            mass,res = self.checked.get(key,(0.,0.))
            self.checked[key] = (1.+.975*mass,.975*res+q-v["raw"])
        else:
            require(out is None,"unearned label")
        require(len(open_calls)==self.progress219()["pending"] and
                self.checked.keys()==self.feedback219.cells.keys(),"unknown state")
        for key,(m,u) in self.checked.items():
            near(m,self.feedback219.cells[key][0],"calibration count")
            near(u,self.feedback219.cells[key][1],"calibration residual")


def world(seed,scene,model):
    stream = seed-100
    a = Guard219(stream,model)
    plain = Individual219(714,stream=stream)
    env = World217(seed,scene)
    draw = Random("IDDCD217/benefit/"+str(stream))
    # Positive control. The same descriptor must actually reject a direct read.
    with patch.object(Habitat212,"__getattribute__",forbidden):
        try:
            _ = env.site
        except HiddenWorld:
            pass
        else:
            raise AssertionError("world-read guard is inactive")
    open_calls = {}
    losses = deque(maxlen=12)
    calls = launches = 0
    actions = bytearray()
    for t in range(1,STEPS+1):
        o,d = env.public,env.gaps
        a.packet = (o,d)
        with patch.object(Habitat212,"__getattribute__",forbidden):
            cmd = a.decide(o,d)
            require(cmd==plain.decide(o,d) and a.last["tokens"]==plain.last["tokens"]
                    and a._choice219==plain._choice219 and a._map219 is None,
                    "instrumentation affected decision",t)
            offer = a._view["offer"]
            if offer:
                require(offer["chosen"]==(draw.random()<offer["p"]),
                        "choice did not match declared probability",t)
            evt = a._choice219
            if evt:
                require(evt["p"]==offer["p"] and evt["chosen"]==offer["chosen"],
                        "offer and trace do not agree",t)
                open_calls[t] = (evt,fsum(d)/5)
                calls += 1
                launches += int(evt["chosen"])
        actions.append(cmd)
        r = env.step(cmd,a.last["tokens"])
        losses.append(sum(r.gaps)/5.)
        with patch.object(Habitat212,"__getattribute__",forbidden):
            a.receive(r)
            plain.receive(r)
            require(a.feedback219.last==plain.feedback219.last,"feedback drift",t)
            a.check_settlement(t,open_calls,losses)
    closed = a.progress219()["completed"]
    require(closed+len(open_calls)==calls,"unresolved censoring")
    return dict(seed=seed,scene=scene,stream=stream,commands=sha256(actions).hexdigest(),
                counts=dict(actions=STEPS,offers=calls,candidates=a.candidates,
                            launched=launches,completed=closed,censored=len(open_calls)))


def run():
    files = sources()
    model = json.loads((HERE/"prior219.json").read_bytes())
    rows = [world(k,s,model) for k in SEEDS for s in SCENES]
    total = Counter()
    for r in rows:
        total.update(r["counts"])
    require(files==sources(),"code changed during execution")
    return dict(reference=REFERENCE,sources=files,worlds=len(rows),totals=dict(total),rows=rows)


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true",help="repeat and compare without overwriting")
    p.add_argument("--out",type=Path,default=HERE/"guard219.json")
    args = p.parse_args()
    result = run()
    if args.check:
        require(result==json.loads(args.out.read_bytes()),"guard archive differs")
    else:
        args.out.write_text(json.dumps(result,sort_keys=True,indent=2,
                                      ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
    print("guard219",result["worlds"],result["totals"])
