"""Execute paired pressure trajectories without exposing the intervention schedule.

python3 -BES -m audit239.run --pilot        # dev-only proxy until candidate frozen
python3 -BES -m audit239.run --plan         # precommit independent code
python3 -BES -m audit239.run --seal FILES   # bind the separately frozen candidate
python3 -BES -m audit239.run --run          # resume or verify
python3 -BES -m audit239.run --cold         # first independent world from birth
python3 -BES -m audit239.run --check        # short check after cross and direct
"""
from argparse import ArgumentParser
import ast
from base64 import b64encode
from collections import Counter
from itertools import combinations
from random import Random
from struct import Struct
from time import process_time
from unittest.mock import patch

import audit225 as old
from audit221 import (CLEAR, Habitat212, NoWorld, SITES212, Shock, Witness,
                      clone,record_calls)
from data219 import load_rows,save_rows
from mind227 import Individual227
from .challenger import Challenger
from .design import (BASE, CACHE, DATA, REPORT, SEEDS, DEV, PLAN, LOCK,
                     LEAD, PARENTS, CHANGES, FUTURES, ELEVATIONS, WARM, WAIT, OPEN, ROUNDS,
                     checked, config, key, seal, guard, read, store, quick)

ITEM = Struct("<5I")
SIX = ("residual","attributed","disagreement")


def design(seed, origin):
    training, supplied = old.design(seed, origin)
    deck = [FUTURES[i%3] for i in range(ROUNDS)]
    carry_rng=Random(f"239/carry/{seed}")
    carry_rng.shuffle(deck)
    replacement=carry_rng.choice(FUTURES)
    deck=[replacement if f==FUTURES[0] else FUTURES[0] if f==replacement else f for f in deck]
    population=Random(f"239/stress/{seed}")
    urgent={u:population.randrange(2) for u in range(5)}
    seen=Counter()
    phases=[]
    for i, ((outage,paths,_),carry) in enumerate(zip(supplied, deck, strict=True)):
        label=outage[2].pressure
        high=seen[label]==urgent[label]
        seen[label]+=1
        altered=paths["long16"][0][1]
        nxt={origin[s][0]:altered[s][0] for s in SITES212}
        first=nxt[label]
        secondary=sorted(u for u,v in nxt.items() if u!=v and u not in (label,first))
        schedule=Random(f"239/slot/{seed}/{i}")
        a,b=schedule.sample(secondary,2)
        roles={label:a,first:b,a:first,b:label}
        third={s:(roles.get(k,k),j) for s,(k,j) in origin.items()}
        for k in (altered,third):
            guard(Counter(r for r,_ in k.values())=={r:4 for r in range(5)}
                  and sum(origin[s]!=k[s] for s in SITES212)==16
                  and all(origin[s][1]==k[s][1] for s in SITES212),"allocation mismatch")
        guard(all(len({origin[s][0],altered[s][0],third[s][0]}) in (1,3)
                  for s in SITES212),"not a third purpose")
        closed=[(WAIT,origin,outage[2])]
        stress=Shock(pressure=label) if high else CLEAR
        lead=schedule.choice((8,12,16))
        common=lead+schedule.choice((8,12,16))
        paths={f:[(lead,altered,stress),(common-lead,origin,stress)] for f in FUTURES}
        date=common
        while date<OPEN:
            length=min(OPEN-date,schedule.choice((12,16,20)))
            for f,k in zip(FUTURES,(origin,altered,third),strict=True):
                paths[f].append((length,k,stress))
            date+=length
            if date<OPEN:
                length=min(OPEN-date,schedule.choice((8,12)))
                for path in paths.values():
                    path.append((length,origin,stress))
                date+=length
        guard(all(sum(n for n,_,_ in path)==OPEN for path in paths.values()),"horizon")
        phases.append((ELEVATIONS[int(high)],carry,closed,paths,common))
    guard(seen=={r:2 for r in range(5)} and len(training)==25,"balanced challenge")
    return training,phases


class Proxy(Individual227):
    """Development fixture only. Never used on a formal trajectory."""
    _one=False
    def force_rule_once(self):
        self._one=True

    def _choices227(self,*args):
        oldmode=self.mode227
        try:
            if self._one:
                self.mode227="rule227"
            return super()._choices227(*args)
        finally:
            self.mode227=oldmode
            self._one=False

    @property
    def trace239(self):
        q=self._report227
        target=q["baseline"]
        if q["eligible"]:
            target=tuple(s for s in q["proposed"] if not q["qualified"] or s not in q["offers"])
        return dict(rule=target,actual=q["actual"],reason="dev-only")


def make(arm,stream,proxy=False):
    from mind226 import Individual226
    from rival226 import Rival226
    from rival227 import Rival227
    kw=dict(stream=stream,teacher_steps=WARM)
    guard(arm in PARENTS,"unknown policy")
    if arm==LEAD:
        if proxy:
            return Proxy(714,**kw)
        from mind239 import Individual239
        return Individual239(714,**kw)
    if arm=="adaptive226":
        return Individual226(714,mode=arm,**kw)
    if arm in ("anchor","witness","partial"):
        return {"anchor":Rival226,"witness":Rival227,"partial":Challenger}[arm](714,**kw)
    return Individual227(714,mode=arm,**kw)


def fork(parent):
    a,w,p=clone(*parent)
    b=parent[0]
    guard(a.pending is None and a is not b and a.wm is not b.wm
          and a.network222 is not b.network222 and a.network222.rng is not b.network222.rng
          and w is not parent[1] and p.known is not parent[2].known,"unisolated branch")
    return a,w,p


class Monitor(old.Gate):
    """Observe only true calls. Compare the final mask to actual hidden facts."""
    def __init__(self,arm):
        # "adaptive224" requests the 221-navigation collector only. Never
        # equate the legacy 225 hold decomposition with a new rule decision.
        super().__init__("adaptive224")
        self.arm=arm

    def advance(self,state,shock,calls,twins):
        a=state[0]
        self.day+=1
        force=(self.kind=="all" or self.kind=="once" and self.at==self.day)
        if force:
            guard(self.arm==LEAD and a.t>=WARM,"unauthorized injection")
            NoWorld.call(a.force_rule_once)
        frame,wire,seen=super().advance(state,shock,calls,twins)
        code,mask,lens=old.PACK.unpack(wire)[:3]
        compare,why=mask,0
        if self.arm==LEAD and a.t>WARM:
            packet=NoWorld.call(getattr,a,"trace239")
            guard(mask==old.bits(packet["actual"]),"incorrect recorded action mask")
            compare=old.bits(packet["rule"])
            guard(not compare & lens and (not force or compare==mask),"incorrect rule override")
            reason=packet["reason"]
            guard(type(reason) is str and len(reason)<=256,"unknown deviation reason")
            why=self.labels.setdefault(reason,len(self.labels)+1)
        return frame,ITEM.pack(code,mask,lens,compare,why),seen


def segment(state,schedule,gate,calls,length,kind="native",at=0):
    gate.kind,gate.day,gate.at,gate.labels=kind,0,at,{}
    meter=state[2].bill.counts
    before=[meter.get(k,0) for k in SIX]
    records=bytearray()
    stream=[]
    data=[]
    stamps=[]
    packet=[]
    for count,law,shock in schedule:
        state[1].law=law.copy()
        stamps.append(old.fingerprint(law,shock)*count)
        for _ in range(count):
            f,record,u=gate.advance(state,shock,calls,length==OPEN)
            records.extend(record)
            data.append(f)
            if length==OPEN:
                stream.append(u)
                code,mask,lens,compare,why=ITEM.unpack(record)
                # Compare reasons, not their arbitrary interning IDs.
                packet.append((code,mask,lens,compare,tuple(gate.labels)[why-1] if why else ""))
    guard(len(data)==length and len(records)==length*ITEM.size,"partial segment")
    summary=dict(log=b64encode(records).decode("ascii"),labels=list(gate.labels),
                 physical=old.physical_hash(data),calendar=old.sha256(b"".join(stamps)).hexdigest(),
                 severe=sum(max(f.gaps)>=.75 for f in data),cap=sum(max(f.gaps)>=1 for f in data),
                 six=[meter.get(k,0)-v for k,v in zip(SIX,before,strict=True)])
    return summary,(stream,packet)


def onset(pairs,common):
    days=[next((i for i,x in enumerate(path[1][:common],1) if x[1]!=x[3]),0)
          for path in pairs.values()]
    guard(min(days)==max(days),"branch-dependent trigger")
    return days[0]


def challenge(state,seed,arm,phases,gate,calls):
    records=[]
    for i,(level,carry,block,paths,common) in enumerate(phases):
        gap,_=segment(state,block,gate,calls,WAIT)
        guard(state[0].t==WARM+i*(WAIT+OPEN)+WAIT,"broken trial clock")
        trial=dict(pressure=level,carry=carry,common=common,gap=gap,trigger=0,branches={})
        child=None
        for mode in (("native",*CHANGES) if arm==LEAD else ("native",)):
            if mode=="once" and not trial["trigger"]:
                continue
            outcomes,stream={},{}
            for future in FUTURES:
                branch=fork(state)
                outcomes[future],stream[future]=segment(
                    branch,paths[future],gate,calls,OPEN,mode,trial["trigger"])
                if mode=="native" and future==carry:
                    child=branch
            first={x+"/"+y:old.distinguish(stream[x],stream[y]) for x,y in combinations(FUTURES,2)}
            guard(all(not day or day>common for day in first.values()),
                  "distinguished future before allocation diverged")
            if arm==LEAD and mode=="native":
                trial["trigger"]=onset(stream,common)
            trial["branches"][mode]=dict(paths=outcomes,first=first)
        guard(child is not None and state[0].t==WARM+i*(WAIT+OPEN)+WAIT,"parent mutation")
        records.append(trial)
        state=child
    return records


def trial(seed,arm,proxy=False):
    guard(not proxy or seed in DEV,"development proxy in blind run")
    actor=make(arm,key(seed),proxy)
    state=(actor,Habitat212(seed,"pristine"),Witness())
    warm,phases=design(seed,state[1].law.copy())
    gate=Monitor(arm)
    with (old.cached(),gate.wrap(),patch.object(Habitat212,"__getattribute__",NoWorld.read),
          record_calls() as calls):
        NoWorld.test(state[1])
        prefix,_=segment(state,warm,gate,calls,WARM)
        guard(actor.teacher222 is None and not actor.network222.examples
              and not actor.network222.imitation,"tutor retained")
        episodes=challenge(state,seed,arm,phases,gate,calls)
    return dict(prefix=prefix,episodes=episodes)


def study_row(seed,stamp,proxy=False):
    folder=CACHE/stamp
    history={}
    for arm in PARENTS:
        f=folder/f"{seed}-{arm}.jsonl.gz"
        if not f.exists():
            rec=dict(seed=seed,key=key(seed),lock=stamp,arm=arm,history=trial(seed,arm,proxy))
            save_rows(f,[rec])
        r,=load_rows(f)
        guard(r["arm"]==arm and r["seed"]==seed and r["key"]==key(seed)
              and r["lock"]==stamp,"invalid actor shard")
        history[arm]=r["history"]
        guard(history[arm]["prefix"]==history[LEAD]["prefix"],"prefix mismatch",arm)
    return dict(seed=seed,key=key(seed),lock=stamp,history=history)


def experiment(stamp):
    begin=process_time()
    for i,seed in enumerate(SEEDS,1):
        yield study_row(seed,stamp)
        print("completed",i,"of",len(SEEDS),"CPU",round(process_time()-begin,2),flush=True)


def cold():
    first=next(load_rows(DATA))
    stamp=checked()
    guard(first["lock"]==stamp and first["seed"]==SEEDS.start,"inconsistent archive")
    for arm in PARENTS:
        fresh=trial(SEEDS.start,arm)
        guard(fresh==first["history"][arm],"fresh run changed",arm)
        print("matched",arm,flush=True)


def closure(paths):
    pending=list(paths)
    files={}
    while pending:
        name=pending.pop()
        if name in files:
            continue
        path=BASE/name
        guard(path.is_file() and path.resolve().is_relative_to(BASE),"invalid source",name)
        files[name]=seal(path)
        if path.suffix!=".py":
            continue
        for node in ast.walk(ast.parse(path.read_bytes())):
            if isinstance(node,ast.Import):
                roots=[k.name.split(".")[0] for k in node.names]
            elif isinstance(node,ast.ImportFrom) and node.module:
                roots=[node.module.split(".")[0]]
            else:
                continue
            for root in roots:
                item=root+".py"
                if (BASE/item).is_file():
                    pending.append(item)
    return files


def main():
    p=ArgumentParser(description=__doc__)
    job=p.add_mutually_exclusive_group(required=True)
    for mode in ("pilot","plan","run","cold","check"):
        job.add_argument("--"+mode,action="store_true")
    job.add_argument("--seal",nargs="+",metavar="FILE")
    p.add_argument("--index",type=int,choices=range(len(DEV)),default=0)
    p.add_argument("--arm",choices=PARENTS)
    p.add_argument("--final",action="store_true",help="use the actual subject on development data")
    opt=p.parse_args()
    if opt.pilot:
        seed=DEV[opt.index]
        for name in (PARENTS if opt.arm is None else (opt.arm,)):
            start=process_time()
            record=trial(seed,name,not opt.final)
            from .replay import reconstruct
            result=reconstruct(seed,name,record)
            print(seed,name,"steps",result["n"],"CPU",round(process_time()-start,2),flush=True)
        return
    if opt.plan:
        store(PLAN,config())
        print("protocol",seal(PLAN))
        return
    if opt.seal:
        guard(read(PLAN)==config(),"changed protocol")
        store(LOCK,dict(protocol=seal(PLAN),files=closure(["mind239.py",*opt.seal])))
    lock=checked()
    if opt.run:
        if not DATA.exists():
            save_rows(DATA,experiment(lock))
        from .replay import verify
        store(REPORT,verify())
        print("verified",seal(DATA),seal(REPORT))
    elif opt.cold:
        cold()
    elif opt.check:
        print("verified file links",quick())
    else:
        print("study",lock)


if __name__=="__main__":
    main()
