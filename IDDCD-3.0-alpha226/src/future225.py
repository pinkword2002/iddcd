"""Supplement on fresh single-nominee histories, resampling only later lotteries."""
from argparse import ArgumentParser
from random import Random

import forecast225 as f
from calibrate221 import world
from horizon224 import event_at,pack,unpack
from kernel225 import FILES
from lab225 import require,monitored,tick,clone,contract,bind,collect
from mind225 import Individual225

NAME,FIRST,N,K="future225",32560000,128,4
DRAW=32560713


def specs():
    seq=Random("225/subsequent/lotteries/v1")
    return [(FIRST+i,f.SCENES[i%4],seq.getrandbits(64),
             [seq.getrandbits(64) for _ in range(K-1)]) for i in range(N)]


def check(freeze=False):
    extra=(*FILES,"future225.py","future_stats225.py","future225_plan.md",
           "forecast225.py","forecast_stats225.py","analysis225.py")
    design=contract(extra,dict(earlier=f.check(),seeds=[FIRST,N],future_draws=K,
               duration=f.H,first=f.CUT,last=f.SIZE-f.H,bootstrap=[DRAW,50000]))
    return bind(NAME,design,freeze)


class AfterFirst(Random):
    """Use the untouched current draw, then jump to an independent continuation."""
    def __init__(self,original,key):
        super().__init__(0)
        self.setstate(original.getstate())
        self.key=key
        self.seen=0

    def random(self):
        x=super().random()
        self.seen+=1
        if self.seen==1:
            self.seed(self.key)
        return x


def branch(a,w,line,tools,event,policy,key):
    trials={}
    for code in ("0","1"):
        b,y=clone(a,w)
        g=b.network222
        if policy=="base":
            g.policy225="no192_225"
        if key is not None:
            g.rng=AfterFirst(g.rng,key)
        row=f.rollout(b,y,line,tools,event,code)
        if key is not None:
            require(g.rng.seen>=1,"missing anchored draw")
        pred=row.pop("est")
        if code=="0":
            old=pred
        require(pred==old,"draw changed forecast")
        trials[code]=row
    require(trials[event[3]]["current"]==event,"lost natural draw")
    return dict(event=event,forecast=pred,trials=trials)


def run(spec):
    seed,scene,stream,keys=spec
    require(len(keys)==K-1 and len(set(keys))==len(keys),"future streams")
    a=Individual225(stream=stream)
    w,parts=world(seed,scene,f.SIZE)
    line=[part for part in parts for _ in range(part.count)]
    observed=[]
    with monitored() as tools:
        for t in range(f.SIZE-f.H+1):
            start=clone(a,w) if t>=f.CUT and a.network222.block is None else None
            observed.append(tick(a,w,line[t],tools))
            if t<f.CUT:
                continue
            event=event_at(a.network222,t)
            if event is None or len(event[1])!=1:
                continue
            require(start is not None,"opening within previous block")
            b,y=start
            events=dict(learn=event,base=f.variant(b,y,line,tools,"base"))
            groups=[]
            for key in [None]+keys:
                pair={k:branch(b,y,line,tools,events[k],k,key) for k in f.CODES}
                groups.append(pair)
            for j in range(t+1,t+f.H):
                observed.append(tick(a,w,line[j],tools))
            factual=groups[0]["learn"]["trials"][event[3]]
            require(unpack(factual["actions"],f.H)==observed[t:],"natural replay")
            return dict(at=t,factual=pack(observed),groups=groups,routes=dict(tools[1]))
        return dict(at=None,factual=pack(observed),groups=[],routes=dict(tools[1]))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("command",choices=("pilot","freeze","run"))
    p.add_argument("--workers",type=int,default=1)
    cli=p.parse_args()
    if cli.command=="freeze":
        print(check(True))
    elif cli.command=="run":
        collect(NAME,check(),specs(),run,cli.workers)
    else:
        from data219 import save_rows,HERE
        for i,scene in enumerate(f.SCENES):
            spec=(32500071+i,scene,4123+i,[801,802,803])
            r=run(spec)
            save_rows(HERE/".runtime"/f"future-{scene}.gz",[dict(spec=spec,result=r)])
            print(scene,r["at"],flush=True)
