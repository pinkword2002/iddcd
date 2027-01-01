"""A short-lived override triggered by a personal A-B-A receipt. Research branches only."""
from argparse import ArgumentParser
from random import Random
from unittest.mock import patch
import audit225 as a
from expiry225 import Quarantine225
from lab225 import collect,require,bind,contract

NAME="reopen225"
FIRST,N,KEY,DRAW=32590000,64,32590876,32590903
SCENES=("quick16","long16")
RULES=("full","pair","broad","off")


def specs():
    rng=Random(KEY)
    return [(FIRST+j,rng.getrandbits(64)) for j in range(N)]


def check(freeze=False):
    extra=("reopen225.py","reopen_stats225.py","reopen225_plan.md","signal225.py","signal225.json",
           "audit225.py","audit225_check.py","analysis225.py")
    return bind(NAME,contract(extra,dict(audit=a.stamp(),first=FIRST,n=N,stream=KEY,
                scenes=SCENES,styles=RULES,draw=[DRAW,50000])),freeze)


class Recurrence(Quarantine225):
    def __init__(self):
        super().__init__()
        self.mode="full"
        self.previous={}
        self.recurrences=[]

    def observe(self,t,book,event=None):
        super().observe(t,book,event)
        self.recurrences=[q for q in self.recurrences if q[0]>t]
        if event:
            site,old,new=event
            if old is not None and old!=new:
                role,first=self.previous.get(site,(None,None))
                if role==new and t-first<=48:
                    self.recurrences.append((t+12,first,old,new))
                self.previous[site]=(old,t)

    def held(self,t,book,lens,fixed=None):
        real=super().held(t,book,lens,fixed)
        if self.mode=="off" or self.mode=="broad" and self.recurrences:
            return ()
        if self.mode=="pair" and self.recurrences:
            return tuple(s for s in real if not any(book[s][0] in (u,v) and book[s][2]+1<start
                         for _,start,u,v in self.recurrences))
        return real


def run(spec):
    seed,key=spec
    state=a.make("adaptive225",key),a.Habitat212(seed,"pristine"),a.Witness()
    state[0].versions=Recurrence()
    warm,events=a.design(seed,state[1].law.copy())
    carry=list(SCENES)*5
    Random("225/continue/"+str(seed)).shuffle(carry)
    results=[]
    gate=a.Gate("adaptive225")
    with a.cached(),gate.wrap(),patch.object(a.Habitat212,"__getattribute__",a.NoWorld.read),a.record_calls() as calls:
        a.NoWorld.test(state[1])
        history,_=a.segment(state,warm,gate,calls,1024)
        for j,((stop,future,_),retain) in enumerate(zip(events,carry,strict=True)):
            require(state[0].versions.mode=="full","wrong parent")
            block,_=a.segment(state,[stop],gate,calls,18)
            output={}
            child=None
            for mode in RULES:
                paths,views={},{}
                for k in SCENES:
                    trial=a.clone(*state)
                    trial[0].versions.mode=mode
                    paths[k],views[k]=a.segment(trial,future[k],gate,calls,94,twins=True)
                    if mode=="full" and k==retain:
                        child=trial
                output[mode]=dict(paths=paths,first=a.distinguish(*views.values()))
            require(child is not None and child[0].t==1024+(j+1)*112,"history")
            state=child
            results.append(dict(block=block,continue_with=retain,output=output))
    return dict(training=history,results=results)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("command",choices=("pilot","freeze","run"))
    p.add_argument("--workers",type=int,default=1)
    q=p.parse_args()
    if q.command=="pilot":
        from data219 import HERE,save_rows
        for j in range(2):
            spec=(32500078+j,556+j)
            save_rows(HERE/".runtime"/f"reopen225-{j}.gz",[dict(spec=spec,result=run(spec))])
            print(spec,"completed",flush=True)
    elif q.command=="freeze":
        print(check(True))
    else:
        collect(NAME,check(),specs(),run,q.workers)
