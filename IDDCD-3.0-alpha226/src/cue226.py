"""Last prospective supplement, manipulating execution only after grading."""
from argparse import ArgumentParser
from base64 import b64encode
from random import Random
from struct import Struct

import bench226 as b
import calendar226 as c
from data219 import HERE,save_json
from horizon224 import pack
from kernel226 import FILES,study_id
from lab225 import bind,contract,collect,monitored,clone,require,bitmask
from recovery226 import Duration226

NAME = "cue226"
FIRST,WORLDS,DRAW,REPS = 32661000,128,32669951,50000
N,CUT,POST = c.END,c.CUT,c.END-c.CUT
ALLOWED = {"full":("related","other","duration"),
           "linked":("related","duration"),"other":("other","duration"),
           "time":("duration",),"none":()}
PAIRS = ("linked-full","other-full","time-full","none-full","linked-none",
         "linked-time","other-time","time-none","interaction")
RISK = dict(C=.005,D=.005,L=25,Y=12,S=.01)
MASK = Struct("<I")
EXEC = CUT+len(ALLOWED)*POST


def specs(dev=False):
    r=Random("alpha226/ablated-cues/"+("dev" if dev else "held"))
    return [(seed,c.PHASE[seed%4],r.getrandbits(64))
            for seed in (range(32600800,32600804) if dev else range(FIRST,FIRST+WORLDS))]


def check(freeze=False):
    require(study_id()==b.PROGRAM,"candidate changed")
    sources=(*FILES,"core226.sha256","policy226.md","calendar226.py","duration226.py",
             "duration226.json","bench226.py","bench225.py","proof226.py","check225.py",
             "check_duration226.py","analysis225.py","cue226.py","cue226_plan.md",
             "check_cue226.py","cue226_stats.py","rival222.py")
    return bind(NAME,contract(sources,dict(program=b.PROGRAM,arms=ALLOWED,draw=DRAW,
                reps=REPS,worlds=specs(),cut=CUT,length=N,contrasts=PAIRS,risk=RISK)),freeze)


def filter_release(selected,details,allowed):
    reason={s:key for s,score,key,*_ in details}
    require(all(reason[s] in ALLOWED["full"] for s in selected),"unknown active cue")
    return tuple(s for s in selected if reason[s] in allowed)


class Selective(Duration226):
    def release(self,book,before,high,mode):
        require(mode==b.FULL and self.t>=CUT,"wrong clock")
        candidates,evidence=super().release(book,before,high,mode)
        if candidates:
            MASK.pack_into(self.log,(self.t-CUT)*MASK.size,bitmask(candidates))
        return filter_release(candidates,evidence,self.accept),evidence


def prepare(job,tools):
    seed,pace,key=job
    require(pace==c.PHASE[seed%4],"pace")
    w,line,sig=c.world(seed)
    a=b.actor(b.FULL,key)
    history,_=b.previous.warm(a,w,line,tools)
    b.allclear(a)
    return a,w,line[:N],sig,pack(history)


def run(job,shared=True):
    results={}
    with monitored() as tools:
        for j,(arm,accept) in enumerate(ALLOWED.items()):
            if not shared or j==0:
                a,w,line,key,history=prepare(job,tools)
                if j==0:
                    head,calendar=history,key
                require((head,calendar)==(history,key),"prefix mismatch")
            u,y=clone(a,w)
            clock=u.network222.duration
            require(type(clock) is Duration226,"already instrumented")
            clock.__class__=Selective
            clock.log=bytearray(POST*MASK.size)
            clock.accept=accept
            raw=b.follow(u,y,line,tools,True)
            raw.update(offers=b64encode(clock.log).decode("ascii"))
            results[arm]=raw
        require(sum(tools[1][k] for k in ("normal","familiar","direct"))==
                (EXEC if shared else N*len(ALLOWED)),"action budget")
    return dict(prefix=head,calendar=calendar,arms=results)


def original(job,name):
    require(name in ("full","none"),"undefined original")
    with monitored() as tools:
        a,w,line,_,prefix=prepare(job,tools)
        if name=="none":
            a.mode226="noopen226"
        return prefix,b.follow(a,w,line,tools,True)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("action",choices=("dev","freeze","run"))
    p.add_argument("--workers",type=int,default=1)
    o=p.parse_args()
    if o.action=="dev":
        for spec in specs(True):
            row=run(spec)
            save_json(HERE/".runtime"/f"cue{spec[0]}.json",[spec,row])
            print(spec[0],flush=True)
    elif o.action=="freeze":
        print(check(True))
    else:
        collect(NAME,check(),specs(),run,o.workers)
