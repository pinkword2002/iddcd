
"""Arithmetic and physical verifier. No actor, simulator or trajectory producer imported."""
from base64 import b64decode
from collections import Counter, namedtuple
from copy import deepcopy
from hashlib import sha256
from itertools import combinations
from math import fsum
from random import Random
from struct import Struct, pack

from audit_check221 import charges, step
from audit225_check import calendar as prior, itinerary
from audit227_check import Ledger
from data219 import load_rows
from .design import (SEEDS, CHANGES, PARENTS, DIRECT, LEAD, FUTURES, CASES, WARM, WAIT, OPEN,
                     ROUNDS, CONT, BASE_RUNS, EXTRA_CAP, DATA, REPORT, PLAN, N,
                     checked, key, seal, guard, read, store)

ORDER = Struct("<5I")
Point = namedtuple("Point","wire site before role charge after")
RISK = ("S","C","D","L","Y")


def calendar(seed):
    """Independent construction via integer locations and per-day assignments."""
    plant, dawn, old = prior(seed)
    urn = Random("239/carry/"+str(seed))
    tickets = [j%3 for j in range(10)]
    urn.shuffle(tickets)
    fourth = urn.randrange(3)
    names = list(FUTURES)
    names[0], names[fourth] = names[fourth], names[0]
    pressure = Random("239/stress/"+str(seed))
    high = [pressure.choice([True,False]) for _ in range(5)]
    episodes=[]
    for i,(u,block,versions,_) in enumerate(old):
        base=plant.origin
        pair=versions["long16"][0][0]
        v=pair[base.index(u)]
        z=sorted(k for k in range(5) if pair[base.index(k)]!=k and k not in (u,v))
        times=Random("239/slot/"+str(seed)+"/"+str(i))
        a,b=times.sample(z,2)
        # The first change consists of two 2-cycles. The second is a 4-cycle.
        ring=(u,a,v,b)
        novel=tuple(ring[(ring.index(k)+1)%4] if k in ring else k for k in base)
        guard(Counter(novel)==Counter(pair)==Counter(base) and
              sum(len({x,y,z})==3 for x,y,z in zip(base,pair,novel,strict=True))==16,
              "invalid third assignment")
        tension=u if high[u] else 5
        high[u]=not high[u]
        once=times.randrange(8,17,4)
        common=once+times.randrange(8,17,4)
        marks=[0]*common
        while len(marks)<100:
            marks.extend([1]*times.randrange(12,21,4))
            if len(marks)<100:
                marks.extend([0]*times.randrange(8,13,4))
        paths={}
        for name,active in zip(FUTURES,(base,pair,novel),strict=True):
            paths[name]=[(pair if n<once else active if flag else base,0,tension)
                         for n,flag in enumerate(marks[:100])]
        episodes.append(("relief" if tension==5 else "persist",names[tickets[i]],
                         [block[0]]*20,paths,common))
    guard(Counter((lvl,block[0][-1]) for lvl,_,block,_,_ in episodes)==
          {(lvl,j):1 for j in range(5) for lvl in ("relief","persist")} and
          sorted(Counter(s for _,s,*_ in episodes).values())==[3,3,4] and
          len(dawn)==1024 and len(plant.draw)>=2224,"calendar balance")
    uniforms=Random("signals/pristine/"+str(seed))
    plant.present=[([uniforms.random() for _ in range(21)][0]<.51) for _ in range(2224)]
    return plant,dawn,episodes


class Evidence(Ledger):
    """Independent judge from successful receipts before each choice, integer keys."""
    def __init__(self):
        super().__init__()
        self.exposed={}
        self.votes={}
        self.events=[]

    def intake(self,end,s,now):
        last=self.role.get(s)
        first=self.modal.get(s)
        if now>=0:
            if first is not None:
                fresh=[e for e in self.events if end-e[0]<12]
                if any((first==i) ^ (now==j) for _,i,j in fresh):
                    fresh=[]
                self.events=fresh+[(end,first,now)]
            if last is not None and last!=now:
                if now!=first:
                    self.votes.clear()
                else:
                    self.votes[s]=(end,last,now)
        super().intake(end,s,now)

    def direct(self,arm,t,lens):
        if arm=="anchor":
            return self.anchor(t,lens)
        group=[(a,b) for end,a,b in self.votes.values() if t<end+12]
        broad=len({b for _,b in group})>=2
        allowed=set().union(*group)
        predicted={a:b for end,a,b in self.events if t<end+12}
        guard(len(predicted)==len(set(predicted.values())),"inconsistent partial assignments")
        retained=0
        timer=self.timer(t,lens)
        for s,r in self.role.items():
            mark=1<<s
            if mark&lens or self.last[s]==t:
                continue
            prior_role=self.modal[s]
            release=False
            hide=False
            if arm=="partial":
                if prior_role in predicted:
                    release=predicted[prior_role]==r
                    hide=not release
                elif prior_role is not None:
                    hide=r in predicted.values()
            else:
                guard(arm=="witness","unknown direct arm")
                release=r==prior_role and (broad or r in allowed)
            if hide or (mark&timer and not release):
                retained|=mark
        return retained


def wire(raw,n,tagged):
    blob=b64decode(raw["log"],validate=True)
    guard(len(blob)==n*ORDER.size,"missing commands")
    names=raw["labels"]
    guard(isinstance(names,list) and bool(names)==tagged and len(names)==len(set(names)) and
          all(type(name) is str and len(name)<=256 for name in names),"invalid deviation key")
    seen=[]
    for code,mask,lens,rule,why in ORDER.iter_unpack(blob):
        guard(tagged and 1<=why<=len(names) or
              not tagged and not why and rule==mask,"unauthorized or missing comparison")
        if why and why not in seen:
            seen.append(why)
        yield code,mask,lens,rule,names[why-1] if why else ""
    guard(seen==list(range(1,1+len(names))),"noncanonical reason array")


def horizon(points):
    """Maximum severe run over any need (L), and a single continuing need (Y)."""
    l=y=z=0
    same=[0]*5
    for v in points:
        z=z+1 if max(v)>=.75 else 0
        l=max(l,z)
        for i,val in enumerate(v):
            same[i]=same[i]+1 if val>=.75 else 0
        y=max(y,*same)
    return dict(L=l,Y=y)


def episode(plant,state,book,t0,days,raw,arm,alt="native",trigger=0):
    guard(itinerary(days)==raw["calendar"],"altered schedule",arm,t0)
    plant.schedules[0]=[None]*t0+days
    bill=Counter()
    physical=sha256()
    totals=Counter()
    trace=[]
    reasons=Counter()
    planned=arm==LEAD and t0>=WARM
    for j,row in enumerate(wire(raw,len(days),planned)):
        code,mask,lens,rule,why=row
        t=t0+j
        site,before=state[:2]
        known=sum(1<<s for s in book.role)
        latest=sum(1<<s for s,k in book.last.items() if k==t)
        guard(not lens&~known and not (mask|rule)&(lens|latest|~known),
              "deleting an unseen, protected or most recent fact",arm,t)
        if t<WARM:
            guard(mask==rule==0,"teacher interference")
        elif arm in DIRECT:
            guard(mask==book.direct(arm,t,lens),"unreproducible direct rival",arm,t)
        if alt=="all" or alt=="once" and j+1==trigger:
            guard(rule==mask,"override ineffective")
        cmd,tokens=charges(code,book.log,bill,t)
        state,served,fill,fee=step(plant,0,t,state,cmd,tokens)
        physical.update(pack("<IBb7d",code,site,served,*state[1],fill,fee))
        cost=round(fee*1e6)
        guard(abs(fee-cost/1e6)<1e-12,"inconsistent fee")
        totals["microFee"]+=cost
        totals["steps"]+=1
        totals["deliveries"]+=served>=0
        totals["S"]+=max(state[1])>=.75
        totals["C"]+=max(state[1])>=1.
        if plant.present[t]:
            book.exposed[site]=t+11
        totals["residual"]+=not plant.present[t] and t<book.exposed.get(site,-1)
        if t>=WARM:
            stale=sum(1<<s for s,r in book.role.items() if days[j][0][s]!=r)&~lens
            high=max(before)>=.75
            totals["beforeHigh"]+=high
            totals["stale"]+=stale.bit_count()
            totals["visibleWrong"]+=(stale & ~mask).bit_count()
            totals["hiddenRight"]+=(mask & ~stale).bit_count()
            totals["hidden"]+=mask.bit_count()
            if planned:
                expose=rule&~mask
                hide=mask&~rule
                reasons[why]+=1
                for name,flag in (("deviation",mask!=rule),("expose",expose.bit_count()),
                                  ("hide",hide.bit_count()),("exposeWrong",(expose&stale).bit_count()),
                                  ("hideWrong",(hide&stale).bit_count())):
                    totals[name]+=flag
                    totals["high."+name]+=flag*high
        trace.append(Point(row,site,before,served,cost,state[1]))
        book.intake(t+1,site,served)
    guard(physical.hexdigest()==raw["physical"],"physical mismatch",arm,t0)
    guard((raw["severe"],raw["cap"])==(totals["S"],totals["C"]) and
          totals["stale"]+totals["hiddenRight"]==totals["visibleWrong"]+totals["hidden"],
          "inconsistent physical totals",arm,t0)
    residue,bvoice,conflict=raw["six"]
    guard(residue==totals["residual"] and 0<=conflict<=bvoice<=len(days),
          "six-position discrepancy",arm,t0)
    totals["attributed"]+=bvoice
    totals["disagreement"]+=conflict
    for k in ("calls","reads","checks","paid","tokens","references","normal","familiar","direct"):
        totals[k]+=bill[k]
    totals["D"]=fsum(fsum(p.after) for p in trace)
    totals.update(horizon(p.after for p in trace))
    return state,trace,totals,reasons


def reveal(left,right,laws,other):
    for day,(a,b) in enumerate(zip(left,right,strict=True),1):
        guard((a.wire,a.site,a.before,a.charge)==(b.wire,b.site,b.before,b.charge),
              "anticipated a receipt or used unobserved allocation",day)
        if a.role!=b.role:
            guard(a.wire[0]&7 in (4,5) and
                  (a.role,b.role)==(laws[day-1][0][a.site],other[day-1][0][b.site]),
                  "unearned distinction")
            return day
        guard(a.after==b.after,"changed need before evidence")
    return 0


def merge(parts):
    total=Counter()
    for r in parts:
        total.update(r)
    total["D"]=fsum(q["D"] for q in parts)
    for k in ("L","Y"):
        total[k]=max(q[k] for q in parts)
    return dict(total)


def effect(native,alternate,trigger,alt):
    """Earliest actual change, not inferred from the controller's label."""
    for k,(x,y) in enumerate(zip(native,alternate,strict=True),1):
        if alt=="once" and k<trigger:
            guard(x==y,"changed prior payment before single intervention")
        if alt=="once" and k==trigger:
            guard(x.wire[1]!=x.wire[3] and y.wire[1]==x.wire[3] and x.wire[2]==y.wire[2],
                  "did not override exactly the first natural deviation")
    def first(f):
        return next((i for i,(a,b) in enumerate(zip(native,alternate,strict=True),1)
                     if f(a)!=f(b)),0)
    mask=first(lambda p:p.wire[1])
    command=first(lambda p:p.wire[0]&7)
    role=first(lambda p:p.role)
    if alt=="once":
        guard(mask==trigger,"first intervention not matched")
    return [mask,command,role]


def reconstruct(seed,arm,history,env=None):
    guard(arm in PARENTS and set(history)=={"prefix","episodes"},"unexpected trajectory")
    plant,training,events=env or calendar(seed)
    book=Evidence()
    state,_,prefix,_=episode(plant,plant.root,book,0,training,history["prefix"],arm)
    names=("native",*CHANGES) if arm==LEAD else ("native",)
    by={k:{c:[] for c in CASES} for k in names}
    tally=Counter()
    windows=[]
    spine=[]
    spine_gaps=[]
    observed=Counter()
    costs=Counter()
    all_steps=WARM
    for i,(record,(p,carry,blocked,schedules,common)) in enumerate(
            zip(history["episodes"],events,strict=True)):
        start=WARM+i*(WAIT+OPEN)
        guard([p,carry,common]==[record[k] for k in ("pressure","carry","common")],
              "changed preassigned branch",seed,i)
        state,pts,tot,_=episode(plant,state,book,start,blocked,record["gap"],arm)
        all_steps+=WAIT
        spine.append(tot)
        spine_gaps.extend(q.after for q in pts)
        outcomes=record["branches"]
        trace={}
        measures={}
        next_state=None
        marker=record["trigger"]
        guard(type(marker) is int and 0<=marker<=common and (arm==LEAD or not marker)
              and set(outcomes)==set(names)-({"once"} if not marker else set()),
              "unmatched intervention branches")
        firsts={}
        for alt in names:
            if alt=="once" and not marker:
                trace[alt]=trace["native"]
                firsts[alt]=firsts["native"]
                measures[alt]=measures["native"]
                continue
            trace[alt]={}
            measures[alt]={}
            row=outcomes[alt]
            guard(set(row["paths"])==set(FUTURES),"incomplete futures")
            for f,path in schedules.items():
                personal=deepcopy(book)
                out,seen,totals,reason=episode(plant,state,personal,start+WAIT,path,
                                                row["paths"][f],arm,alt,marker)
                all_steps+=OPEN
                if alt=="native":
                    observed.update(reason)
                    if carry==f:
                        next_state=out,personal
                        spine.append(totals)
                        spine_gaps.extend(q.after for q in seen)
                trace[alt][f]=seen
                measures[alt][f]=totals
            pairs={a+"/"+b:reveal(trace[alt][a],trace[alt][b],schedules[a],schedules[b])
                   for a,b in combinations(FUTURES,2)}
            guard(pairs==row["first"] and all(v>common or not v for v in pairs.values()),
                  "future known too early")
            firsts[alt]=pairs
            tally["pairs"]+=len(pairs)
            tally["unrevealed"]+=sum(not v for v in pairs.values())
        if arm==LEAD:
            effects={}
            for f in FUTURES:
                factual=trace["native"][f]
                onset=next((day for day,pt in enumerate(factual[:common],1)
                            if pt.wire[1]!=pt.wire[3]),0)
                guard(marker==onset,"unstable trigger")
                for alt in CHANGES:
                    effects.setdefault(alt,{})[f]=effect(factual,trace[alt][f],marker,alt)
            windows.append(dict(pressure=p,carry=carry,common=common,trigger=marker,
                                reveal=firsts,effects=effects,
                                losses={a:[measures[a][f]["S"] for f in FUTURES] for a in names}))
        for name in names:
            for f,stats in measures[name].items():
                by[name][p+"."+f].append(stats)
        guard(next_state is not None,"missing continued trajectory")
        state,book=next_state
    scores={}
    for label,acc in by.items():
        guard(all(len(vals)==5 for vals in acc.values()),"unbalanced challenge")
        block={k:merge(items) for k,items in acc.items()}
        block["overall"]=merge(list(block.values()))
        guard(block["overall"]["steps"]==ROUNDS*OPEN*3,"horizon error")
        scores[arm if label=="native" else label]=block
    continuous=merge(spine)
    continuous.update(horizon(spine_gaps))
    continuous["D"]=fsum(map(fsum,spine_gaps))
    guard(continuous["steps"]==len(spine_gaps)==CONT,"broken continuation")
    scores[arm]["continuous"]=continuous
    return dict(n=all_steps,scores=scores,windows=windows,observed=dict(observed),
                checks=dict(tally),prefix=dict(prefix))


def result(row,seed,stamp):
    guard(row["seed"]==seed and row["lock"]==stamp and row["key"]==key(seed)
          and set(row["history"])==set(PARENTS),"wrong pair")
    cohort=row["history"]
    env=calendar(seed)
    n=0
    scores={}
    checks=Counter()
    for arm in PARENTS:
        guard(cohort[arm]["prefix"]==cohort[LEAD]["prefix"],"unequal training")
        evidence=reconstruct(seed,arm,cohort[arm],env)
        n+=evidence["n"]
        scores.update(evidence["scores"])
        checks.update(evidence["checks"])
        if arm==LEAD:
            windows=evidence["windows"]
            observed=evidence["observed"]
    extra=sum(bool(e["trigger"]) for e in windows)*OPEN*3
    guard(n==BASE_RUNS+extra and extra<=EXTRA_CAP,"wrong number of trials")
    return dict(seed=seed,n=n,scores=scores,checks=dict(checks),windows=windows,observed=observed)


def verify():
    from .analysis import summary
    stamp=checked()
    groups=[result(raw,seed,stamp) for raw,seed in zip(load_rows(DATA),SEEDS,strict=True)]
    guard(len(groups)==N and stamp==checked(),"missing or changed experiment")
    return dict(seal=stamp,protocol=seal(PLAN),data=seal(DATA),**summary(groups))


if __name__=="__main__":
    store(REPORT,verify())
    print("Physical and statistical checks matched",seal(REPORT))
