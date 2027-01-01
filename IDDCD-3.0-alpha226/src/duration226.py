"""Pre-outcome duration forecasts and temporary same-state release interventions."""
from argparse import ArgumentParser
from base64 import b64encode, b64decode
from contextlib import nullcontext
from random import Random
from struct import Struct
from unittest.mock import patch

from calendar226 import CUT, BLOCK, END, N, OUTAGE, EPOCHS, world, PHASE
from data219 import HERE, jsonline, digest, save_json
from horizon224 import pack, unpack
from lab225 import bind, contract, collect, clone, tick, monitored, require, SITE
from kernel226 import FILES, study_id
from recovery226 import Duration226, HORIZONS
import bench226 as b

NAME = "duration226"
FIRST, WORLDS = 32630000,192
REPS, DRAW = 50000,32639992
AGES = (0,8,24,48)
PULSES = ("stop1","stop12","wide12")
LENGTHS = (12,48,192)
SCORES = ("learned","prior","solo","hard","smooth","half")
TAGS = ("disputed","unknown","counter","related","other","duration","stagger")
ALARM = Struct("<HHH8B15d")
REUSE = Struct("<H4Bd")


def specs():
    r = Random("226/interval/unknown/paired")
    return [(s,PHASE[s%4],r.getrandbits(64)) for s in range(FIRST,FIRST+WORLDS)]


def check(freeze=False):
    require(study_id()==b.PROGRAM,"candidate")
    sources = (*FILES,"bench226.py","bench225.py","calendar226.py","duration226.py",
               "duration226_plan.md","duration226_stats.py","check_duration226.py",
               "core226.sha256","proof226.py","policy226.md","analysis225.py","audit219.py",
               "check225.py","factor_verify225.py","trials226_lock.json")
    return bind(NAME,contract(sources,dict(study=b.PROGRAM,rows=specs(),steps=N,cut=CUT,
                end=END,block=BLOCK,alarms=HORIZONS,ages=AGES,pulses=PULSES,
                horizons=LENGTHS,scores=SCORES,reps=REPS,draw=DRAW)),freeze)


def records(raw, fmt):
    return fmt.iter_unpack(b64decode(raw,validate=True))


def enroll(t):
    return CUT <= t < END and (t-CUT)%BLOCK >= OUTAGE


def wide(self, book, before, high, mode):
    _, detail = Duration226_original(self,book,before,high,mode)
    return tuple(before),detail


Duration226_original = Duration226.release


def intervene(a,w,line,kind,tools):
    """Operate on one private copy. Never grade the original with unchosen feedback."""
    start = a.t
    k = 1 if kind=="stop1" else 12
    active = (patch.object(Duration226,"release",wide)
              if kind=="wide12" else nullcontext())
    if kind!="wide12":
        a.mode226 = "noopen226"
    route, severity = [],[]
    with active:
        for part in line[start:start+k]:
            route.append(tick(a,w,part,tools))
            severity.append(int(max(w.gaps)>=.75))
    a.mode226 = b.FULL
    for part in line[start+k:start+192]:
        route.append(tick(a,w,part,tools))
        severity.append(int(max(w.gaps)>=.75))
    require(len(route)==192,"incomplete future")
    return dict(actions=pack(route),S=[sum(severity[:h]) for h in LENGTHS])


def forecast(q, buf):
    if not CUT < q.t <= END:
        return
    for s,ep in q.open.items():
        base, alt, begin, last, strong, mixed = ep
        if begin <= CUT or q.t-begin not in AGES:
            continue
        yes, no = q.signal(ep)
        values = q.forecast(s)+q.forecast(s,learn=False)+q.forecast(s,share=False)
        buf.extend(ALARM.pack(q.t,begin,last,SITE[s],base,alt,int(strong),int(mixed),
                              yes,no,q.t-begin,*values))


def simulate(spec):
    seed, pace, stream = spec
    require(pace==PHASE[seed%4],"pace")
    w,line,sig = world(seed)
    a = b.actor(b.FULL,stream)
    decisions = bytearray()
    predictions = bytearray()
    packets = bytearray()
    trigger = {}
    with monitored() as tools:
        first,_ = b.previous.warm(a,w,line,tools)
        b.allclear(a)
        tracker,v = clone(a,w)
        route = []
        for part in line[CUT:]:
            t = a.t
            log = tick(a,w,part,tools)
            route.append(log)
            # The actor stored these fields before executing the action.
            decisions.extend(b.wire(a))
            if enroll(t):
                item = a._report226
                for s,score,tag,yes,proof in item["evidence"]:
                    packets.extend(REUSE.pack(t+1,SITE[s],TAGS.index(tag),yes,proof,score))
                if item["released"]:
                    trigger.setdefault((t-CUT)//BLOCK,t)
            # Forecast after the receipt, for times strictly in the future.
            forecast(a.network222.duration,predictions)
        b.allclear(a)
        forks = []
        start = set(trigger.values())
        for t in range(CUT,END):
            if t in start:
                arms = {}
                for k in PULSES:
                    x,y = clone(tracker,v)
                    arms[k] = intervene(x,y,line,k,tools)
                first_code = route[t-CUT]
                for k in ("stop1","stop12"):
                    require(unpack(arms[k]["actions"],192)[0][2]|first_code[2]
                            ==unpack(arms[k]["actions"],192)[0][2],"embargo widened")
                forks.append(dict(at=t+1,batch=(t-CUT)//BLOCK,branches=arms))
            require(tick(tracker,v,line[t],tools)==route[t-CUT],"altered parent",t)
        paid = N+(END-CUT)+len(forks)*len(PULSES)*192
        require(sum(tools[1][z] for z in ("normal","familiar","direct"))==paid,
                "unmatched public calls")
        require(len(forks)<=EPOCHS,"overlap")
    encode = lambda x:b64encode(x).decode("ascii")
    return dict(calendar=sig,prefix=pack(first),actions=pack(route),detail=encode(decisions),
                new=a.report226(),teacher={k:y for k,y in a.network222.stats.items()
                                          if k.startswith("teacher_")},
                alarms=encode(predictions),offers=encode(packets),forks=forks,paid=paid)


if __name__=="__main__":
    cli = ArgumentParser()
    cli.add_argument("task",choices=("dev","freeze","run"))
    cli.add_argument("--workers",type=int,default=1)
    args = cli.parse_args()
    if args.task=="dev":
        for s in range(32600200,32600204):
            spec = s,PHASE[s%4],s+7
            r = simulate(spec)
            save_json(HERE/".runtime"/f"life{s}.json",[spec,r])
            print(s,len(r["forks"]),r["paid"],flush=True)
    else:
        seal = check(args.task=="freeze")
        print(seal,flush=True)
        if args.task=="run":
            collect(NAME,seal,specs(),simulate,args.workers)
