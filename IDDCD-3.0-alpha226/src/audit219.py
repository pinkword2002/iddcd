"""Independent falsification study for IDDCD Alpha 219. Pure Python 3.12.

All calendar interventions and branch copies live in this evaluator. A policy
sees only one local public packet, its needs and one paid receipt per step.
The read-only offline corpus is shared, never the simulator or learned state.
"""
from argparse import ArgumentParser
from collections import Counter, deque
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path
from random import Random
from statistics import fmean

from audit217 import (Budget, DEFINITIONS, Mute12, check_fee, check_six,
                      compare_scope, require, usage)
from audit218 import clone, record_calls
from mind218 import Individual218
from prev212 import Habitat212, SITES212

HERE = Path(__file__).resolve().parent
PLAN = "e53dba71c891a2d13d9794d5b67a8ec7cd0e1b56c84d2d98602784cfbe35a942"
SEEDS = range(2195000, 2195128)
CASES = ("aligned", "offset")
ARMS = ("adaptive219", "passive219", "adaptive218", "mute12")
FIELDS = ("D", "S", "L", "Q")
REPS, DRAW = 50_000, 2195999
WARM, SPAN, BLOCKS, END = 192, 48, 25, 192
STEPS = WARM + SPAN * BLOCKS + END
H, E = 12, 6
ALL = frozenset(SITES212)
INDEX = {s:i for i,s in enumerate(SITES212)}


def check_sources():
    for f, expected in {**DEFINITIONS, "audit_plan219.md":PLAN}.items():
        require(sha256((HERE/f).read_bytes()).hexdigest()==expected, "source changed", f)


def stream(seed):
    if seed in SEEDS:
        return seed + 300
    require(2195800 <= seed < 2195900, "unknown development seed", seed)
    return seed - 100


def make(arm, seed):
    require(arm in ARMS, "unknown policy")
    if arm == "mute12":
        return Mute12(714)
    if arm == "adaptive218":
        return Individual218(714, mode=arm, stream=stream(seed))
    from mind219 import Individual219
    return Individual219(714, mode=arm, stream=stream(seed))


@dataclass(frozen=True, slots=True)
class Shock:
    blocked: frozenset = frozenset()
    pressure: int | None = None


def roles(law):
    require(set(law)==ALL,"invalid site map")
    by_role = tuple(tuple(k for k in SITES212 if law[k][0]==j) for j in range(5))
    require(all(len(group)==4 for group in by_role),"unbalanced map")
    return by_role


def calendar(seed, case, law):
    """Matched station-by-time marginals, opposite outage and pressure coupling."""
    require(case in CASES,"wrong calendar")
    rng = Random("IDDCD/independent219/"+str(seed))
    groups = roles(law)
    clear = Shock()
    plan = [clear]*WARM
    for _ in range(BLOCKS//5):
        for u in rng.sample(range(5),5):
            v = rng.choice([j for j in range(5) if j!=u])
            outage = u if case=="aligned" else v
            half = frozenset(s for j in range(5) if j not in (u,v)
                             for s in rng.sample(groups[j],2))
            down = half.union(groups[outage])
            plan.extend([Shock(ALL,u)]*6 + [Shock(down,u)]*12
                        + [Shock(ALL-down)]*12 + [clear]*18)
    plan += [clear]*END
    require(len(plan)==STEPS, "wrong schedule length")
    return tuple(plan)


def settle(w, cmd, tokens, shock):
    """Apply this step's pressure only, preserving the world's own base-rate clock."""
    o, d, rates, n = w.public, w.gaps, w.rates, w.t+1
    role,key = w.law[o.site]
    expected = o.ready and cmd==4+key and o.site not in shock.blocked
    if cmd in (4,5) and o.site in shock.blocked:
        w.public = replace(o, ready=False)
    if shock.pressure is not None:
        w.rates = tuple(x + (.02 if i==shock.pressure else 0.)
                        for i,x in enumerate(rates))
    charged = w.rates
    r = w.step(cmd,tokens)
    # Habitat212 refreshes base drift at every multiple of 127, including
    # steps inside a pressure pulse. A fresh value must survive this wrapper.
    if n%127:
        w.rates = rates
    require(any(r.intake)==expected and (not expected or r.intake[role]>0),
            "incorrect physical delivery",n)
    gap,high = check_fee(o,d,charged,cmd,tokens,r,n)
    return r,gap,high


@dataclass(frozen=True, slots=True)
class Tick:
    r: object
    D: float
    S: int
    closed: bool
    doubled: bool
    offer: tuple | None
    chosen: bool


def near(x,y):
    return isclose(x,y,abs_tol=2e-13,rel_tol=0.)


class Ledger:
    """Check allocation and delayed credit using an independent draw stream."""
    def __init__(self, arm, seed):
        self.arm = arm
        self.budget = Budget()
        self.checks = deque(maxlen=32)
        self.service = deque(maxlen=18)
        self.recent = deque(maxlen=H)
        self.waiting = {}
        self.draw = Random("IDDCD217/benefit/"+str(stream(seed)))
        self.last_cross = -E
        self.miss = self.pending = None

    def allocation(self,a,o,d,cmd,n,read,force):
        stats = self.budget.counts
        if self.arm=="mute12":
            require(not read and force is None,"unexpected lookup or intervention",n)
            return None, False
        v = a._view
        compare_scope(self.service,n-1,v["scope"])
        offer = v["offer"]
        cross = bool(offer and offer["kind"]=="cross")
        chosen = bool(cross and offer["chosen"])
        require(chosen == v["started"] and
                read == int(bool(offer and offer["kind"]=="recall" and offer["chosen"])),
                "unassigned launch or recall",n)
        require(force is None or cross, "forced ineligible allocation",n)
        if offer is not None:
            p = offer["p"]
            actual = self.draw.random()<p
            require(.1<=p<=.9 and offer["chosen"]==(actual if force is None else force)
                    and offer["start"]==n and offer["initial"]==sum(d)/5.,
                    "wrong probability, lottery or initial gap", n)
            self.waiting[n] = (offer["kind"], offer["chosen"], p,
                               offer["m1"], offer["m0"], offer["initial"])
        self.checks.append(int(chosen))
        stats["peak_checks"] = max(stats["peak_checks"],sum(self.checks))
        require(stats["peak_checks"]<=4,"cross-check budget",n)
        z = a._choice218
        att = getattr(a,"_choice219",None)
        if not cross:
            require(z is None and att is None,"stale decision",n)
            return None, False
        require(self.arm!="passive219" and self.miss==o.site and o.ready and
                n-self.last_cross>=E and (not chosen or cmd in (1,2,3)),
                "ineligible launch",n)
        self.last_cross = n
        stats.update(offers=1,checks=int(chosen))
        require(z and z["start"]==n and z["origin"]==o.site and z["target"]!=o.site
                and z["chosen"]==chosen and z["p"]==p and z["target"]==v["target"],
                "eligibility trace",n)
        change = gain = None
        if self.arm=="adaptive219":
            require(att and att["start"]==n and att["chosen"]==chosen and att["p"]==p
                    and 0.<=att["p_change"]<=1. and isfinite(att["gain"]),
                    "invalid ex ante prediction",n)
            change,gain = att["p_change"],att["gain"]
        return (p,change,gain,INDEX[z["target"]],z["deadline"],
                tuple(z["cdf"]),tuple(z["check_cdf"])),chosen

    def credit(self,a,D,n):
        if self.arm=="mute12":
            return
        self.recent.append(D)
        since = n-H+1
        offer = self.waiting.pop(since,None)
        result = a.benefit.last
        if offer is None:
            require(result is None,"unearned delayed label",n)
            return
        tag,take,p,m1,m0,initial = offer
        reward = initial-sum(self.recent)/H
        gamma = m1-m0+(reward-(m1 if take else m0))/(p if take else p-1.)
        require(result and result["start"]==since and result["stop"]==n and
                result["kind"]==tag and result["chosen"]==take and
                near(result["reward"],reward) and near(result["gamma"],gamma),
                "credit leakage or misalignment",n)

    def tick(self,a,w,shock,calls,force=None):
        o,d,n = w.public,w.gaps,w.t+1
        reads = a.queries215
        calls.clear()
        cmd = a.decide(o,d) if force is None else a.decide(o,d,force217=force)
        c = self.budget.counts
        check_six(a,o,cmd,n,calls,c)
        tokens = self.budget.track(a,o,cmd,n)
        trial = a.last["kind"]=="trial"
        require(trial==(self.pending is not None) and
                (not trial or self.pending==(o.site,9-cmd) and cmd in (4,5)),
                "second key commitment",n)
        offer,take = self.allocation(a,o,d,cmd,n,a.queries215-reads,force)
        before = a.reg.closed
        r,gap,high = settle(w,cmd,tokens,shock)
        success = any(r.intake)
        closed = success or trial
        double = trial and not success
        self.pending = (o.site,cmd) if cmd in (4,5) and not closed else None
        self.miss = o.site if double else None
        if closed:
            self.service.append((n,o.site,double))
        a.receive(r)
        require(a.t==n==w.t and a.reg.closed==before+int(closed)
                and usage(a)==self.budget.last, "clock or service mismatch",n)
        self.credit(a,gap,n)
        c.update(moves=int(cmd in (1,2,3)),success=int(success),failed=int(double))
        return Tick(r,gap,high,closed,double,offer,take)


def priorities(gaps):
    order = sorted(range(5), key=lambda j:(-gaps[j],j))
    return order[0],order[-1]


def run_branch(state, force, urgent, least, window, calls, original):
    a,w,book = state
    home = w.site
    prefix = [book.tick(a,w,h,calls,force if i==0 else None)
              for i,h in enumerate(window[:E])]
    require(prefix[0].offer==original.offer and prefix[0].chosen==force and
            all(x.offer is None for x in prefix[1:]), "nonidentical offer or overlap")
    groups = roles(w.law)
    future = []
    # Both stress futures start at the *same* state after the sixth receipt.
    for role in (urgent,least):
        b,y,c = clone(a,w,book)
        blocked = frozenset(groups[role])
        future.append([c.tick(b,y,replace(shock,blocked=blocked),calls)
                       for shock in window[E:]])
    after = [book.tick(a,w,h,calls) for h in window[E:]]
    seventh = after[0]
    for path in future:
        require((path[0].r.action,path[0].r.site,path[0].chosen,path[0].offer)==
                (seventh.r.action,seventh.r.site,seventh.chosen,seventh.offer),
                "seventh decision foresees hidden supply",seventh.r.serial)
    path = prefix+after
    def arrival(hit):
        return next((j for j,x in enumerate(prefix,1)
                     if x.r.site!=home and (any(x.r.intake) if hit else x.closed)),E+1)
    d = [fmean(x.D for x in prefix+tail) for tail in [after]+future]
    commands = "".join(str(x.r.action) for x in path)
    alt = ["".join(str(x.r.action) for x in q) for q in future]
    return dict(T=arrival(False),hit=arrival(True),cmd=commands,tail=alt,
                D=d,U=fmean(x.r.gaps[urgent] for x in path)),path


def probes(state, seed, case, window, calls, original):
    require(len(window)==H and original.offer,"wrong intervention window")
    p,change,gain,target = original.offer[:4]
    d = state[1].gaps
    u,v = priorities(d)
    skip,left = run_branch(clone(*state),False,u,v,window,calls,original)
    launch,right = run_branch(state,True,u,v,window,calls,original)
    gains = [a-b for a,b in zip(skip["D"],launch["D"],strict=True)]
    row = dict(seed=seed,case=case,tick=original.r.serial,p=p,p_change=change,gain=gain,
               chosen=original.chosen,target=target,gaps=list(d),urgent=u,least=v,
               skip=skip,launch=launch,G=gains)
    return row,(right if original.chosen else left)


def block_slot(t):
    block,j = divmod(t-WARM,SPAN)
    if 0<=block<BLOCKS and ((block%2==0 and j<12) or (block%2==1 and 12<=j<30)):
        return block
    return None


def trial(seed,case,arm):
    a,w,book = make(arm,seed),Habitat212(seed,"pristine"),Ledger(arm,seed)
    plan = calendar(seed,case,w.law)
    fact,stress = [],[]
    taken = set()
    forks,replay = [],deque()
    run = longest = 0
    with record_calls() as calls:
        for t,h in enumerate(plan):
            b = block_slot(t)
            inspect = arm=="adaptive219" and b is not None and b not in taken
            pre = clone(a,w,book) if inspect and book.miss is not None else None
            x = book.tick(a,w,h,calls)
            if inspect and x.offer:
                require(not replay and pre is not None,"missing or overlapping fork",t+1)
                f,path = probes(pre,seed,case,plan[t:t+H],calls,x)
                forks.append(f)
                replay.extend(path)
                taken.add(b)
            if replay:
                require(x==replay.popleft(),"factual mismatch after fork",t+1)
            fact.append(x)
            if h.pressure is not None:
                stress.append(x.r.gaps[h.pressure])
            run = run+1 if x.S else 0
            longest = max(longest,run)
    costs = dict(book.budget.counts)
    require(not replay and len(stress)==18*BLOCKS,"missing windows")
    if arm in ("passive219","mute12"):
        require(not costs.get("checks",0),"unearned active check")
    if arm!="mute12":
        p = a.progress217()
        require(p["chosen"]["cross"]==costs.get("checks",0)==
                p["verified"]+p["abandoned"]+p["pending_check"] and
                len(book.waiting)==p["unfinished"],"unsettled checks")
    cmd = "".join(str(x.r.action) for x in fact)
    warm = [(x.r.action,x.r.gaps,x.r.intake,x.r.expense,x.offer,x.chosen)
            for x in fact[:WARM+6]]
    digest = sha256(json.dumps(warm,separators=(",",":")).encode()).hexdigest()
    return dict(seed=seed,case=case,arm=arm,cmd=cmd,D=fmean(x.D for x in fact),
                S=fmean(x.S for x in fact),L=longest,Q=fmean(stress),warm=digest,
                costs=costs),forks


def gain_floor(x,y):
    """Worst expected regret over two futures for the optimal first coin."""
    if x*y>=0:
        return 0.
    return abs(x*y)/(abs(x)+abs(y))


def describe(group):
    if not group:
        return {"n":0}
    def early(f):
        return f["launch"]["T"]<f["skip"]["T"]
    def changed(f,stop=H):
        return f["launch"]["cmd"][1:stop]!=f["skip"]["cmd"][1:stop]
    def crossed(f):
        x,y = f["G"][1:]
        return min(x,y)<-.01 and max(x,y)>.01
    def priority_loss(f):
        return f["G"][0]>.01 and f["launch"]["U"]-f["skip"]["U"]>.01
    def example(subset):
        if not subset:
            return None
        f = subset[0]
        return [f["seed"],f["case"],f["tick"]]
    def worst(f):
        x,y = f["G"][1:]
        return max(max(x,y)*(1.-f["p"]),-min(x,y)*f["p"])
    ahead = [f for f in group if early(f)]
    harm = [f for f in ahead if f["G"][0]<-.01]
    trade = [f for f in group if priority_loss(f)]
    flips = [f for f in group if crossed(f)]
    strong = [f for f in flips if early(f) and changed(f,E)]
    shift = fmean(int(changed(f)) for f in group)
    def error(fn):
        return fmean(fn(f)**2 for f in group)
    return dict(n=len(group),p=fmean(f["p"] for f in group),
        actual=sum(f["chosen"] for f in group),changed=sum(changed(f) for f in group),
        p_change=fmean(f["p_change"] for f in group),observed=shift,
        brier=error(lambda f:f["p_change"]-changed(f)),constant=shift*(1.-shift),
        mse=error(lambda f:f["gain"]-f["G"][0]),zero=error(lambda f:f["G"][0]),
        mean_estimate=fmean(f["gain"] for f in group),G=fmean(f["G"][0] for f in group),
        success={k:sum(f[k]["hit"]<=E for f in group) for k in ("launch","skip")},
        evidence={k:sum(f[k]["T"]<=E for f in group) for k in ("launch","skip")},
        earlier=len(ahead),earlier_changed=sum(changed(f) for f in ahead),
        earlier_gain=sum(f["G"][0]>.01 for f in ahead),
        earlier_loss=len(harm),first_earlier_loss=example(harm),
        conflict=len(trade),first_conflict=example(trade),
        flips=len(flips),first_flip=example(flips),strong=len(strong),first_strong=example(strong),
        mean_bound=fmean(gain_floor(*f["G"][1:]) for f in flips) if flips else None,
        mean_worst=fmean(worst(f) for f in flips) if flips else None)


def paired(rows):
    indexed = {(r["seed"],r["case"],r["arm"]):r for r in rows}
    require(len(indexed)==len(rows)==len(SEEDS)*len(CASES)*len(ARMS),
            "duplicate or incomplete trajectories")
    n = len(SEEDS)
    m = len(CASES)*(len(ARMS)-1)*len(FIELDS)
    rng = Random(DRAW)
    draws = [bytes(rng.randrange(n) for _ in range(n)) for _ in range(REPS)]
    tail = int(.025*REPS/m)
    require(tail>0,"too few draws")
    estimates = []
    for case in CASES:
        for against in ARMS[1:]:
            for key in FIELDS:
                d = [indexed[k,case,ARMS[0]][key]-indexed[k,case,against][key] for k in SEEDS]
                if key=="S":
                    d = [round(q*STEPS)/STEPS for q in d]
                values = sorted(sum(d[j] for j in pick)/n for pick in draws)
                lo,hi = values[tail],values[-tail-1]
                passed = hi<0 if key in ("D","Q") else hi<=(.01 if key=="S" else 25.)
                estimates.append(dict(case=case,against=against,measure=key,
                    delta=fmean(d),lo=lo,hi=hi,wins=sum(q<0 for q in d),losses=sum(q>0 for q in d),
                    verdict="better" if hi<0 else "worse" if lo>0 else "open",passed=passed))
    return estimates


def validate(rows,forks):
    expected = [(s,c,a) for s in SEEDS for c in CASES for a in ARMS]
    require([(r["seed"],r["case"],r["arm"]) for r in rows]==expected,"sample order")
    data = {(r["seed"],r["case"],r["arm"]):r for r in rows}
    for seed in SEEDS:
        for arm in ARMS:
            require(len({data[seed,c,arm]["warm"] for c in CASES})==1,
                    "hidden calendar visible before first difference",seed,arm)
    for r in rows:
        c = r["costs"]
        require(c.get("peak_checks",0)<=4 and c["peak_reads"]<=10 and c["peak_paid"]<=2
                and sum(c.get(k,0) for k in ("normal","familiar","direct"))==STEPS
                and len(r["cmd"])==STEPS and set(r["cmd"])<=set("0123456")
                and all(0<=r[k]<=1 for k in ("D","Q","S")) and 0<=r["L"]<=STEPS,
                "invalid trajectory")
    order = [(f["seed"],CASES.index(f["case"]),f["tick"]) for f in forks]
    require(order==sorted(order),"probe order")
    slots = set()
    for f in forks:
        t = f["tick"]-1
        s,c = f["seed"],f["case"]
        b = block_slot(t)
        require(b is not None and (s,c,b) not in slots,"selection violation")
        slots.add((s,c,b))
        require(.1<=f["p"]<=.9 and 0<=f["p_change"]<=1 and isfinite(f["gain"]) and
                (f["urgent"],f["least"])==priorities(f["gaps"]),
                "corrupt forecast or need order")
        off,on = f["skip"],f["launch"]
        actual = on if f["chosen"] else off
        require(actual["cmd"]==data[s,c,ARMS[0]]["cmd"][t:t+H] and on["cmd"][0] in "123",
                "inconsistent assignment")
        for arm in (off,on):
            require(2<=arm["T"]<=arm["hit"]<=E+1 and len(arm["D"])==3 and
                    all(0<=x<=1 for x in arm["D"]) and 0<=arm["U"]<=1 and
                    len(arm["cmd"])==H and len(arm["tail"])==2 and
                    all(len(cmd)==H-E and cmd[0]==arm["cmd"][E] for cmd in arm["tail"]),
                    "invalid probe tail or evidence")
        require(f["G"]==[x-y for x,y in zip(off["D"],on["D"],strict=True)],
                "wrong signed effect")


def aggregate(rows,forks):
    validate(rows,forks)
    estimates = paired(rows)
    means = {}
    subsets = {}
    for case in CASES:
        means[case] = {}
        for a in ARMS:
            group = [r for r in rows if r["case"]==case and r["arm"]==a]
            mean = {k:fmean(x[k] for x in group) for k in FIELDS}
            mean["checks"] = sum(x["costs"].get("checks",0) for x in group)
            means[case][a] = mean
    for case in ("all",*CASES):
        sub = [f for f in forks if case=="all" or f["case"]==case]
        slots = BLOCKS*len(SEEDS)*(len(CASES) if case=="all" else 1)
        subsets[case] = dict(empty=slots-len(sub),all=describe(sub),
                             active=describe([f for f in sub if f["chosen"]]))
    peak = {k:max(r["costs"].get(k,0) for r in rows)
            for k in ("peak_paid","peak_reads","peak_checks")}
    return dict(main_steps=len(rows)*STEPS,probe_steps=len(forks)*2*(H+2*(H-E)),
                peak=peak,means=means,estimates=estimates,wide=all(x["passed"] for x in estimates),
                probes=subsets)


def run():
    check_sources()
    rows,forks = [],[]
    for seed in SEEDS:
        for case in CASES:
            for arm in ARMS:
                row,sub = trial(seed,case,arm)
                rows.append(row)
                forks.extend(sub)
        if (seed-SEEDS.start+1)%4==0:
            print("completed", seed-SEEDS.start+1, "of", len(SEEDS), flush=True)
    return dict(plan=PLAN,seeds=list(SEEDS),stream_offset=300,draw_seed=DRAW,reps=REPS,
                results=aggregate(rows,forks),trajectories=rows,forks=forks)


def main():
    p = ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--check",action="store_true",help="replay and compare with archive")
    group.add_argument("--quick",action="store_true",help="rebuild all statistics without a simulation")
    p.add_argument("--out",type=Path,default=HERE/"audit219.json")
    args = p.parse_args()
    check_sources()
    if args.quick:
        x = json.loads(args.out.read_text(encoding="utf-8"))
        require((x["plan"],x["seeds"],x["stream_offset"],x["draw_seed"],x["reps"])
                ==(PLAN,list(SEEDS),300,DRAW,REPS),"study metadata changed")
        require(x["results"]==aggregate(x["trajectories"],x["forks"]),
                "statistics differ")
    else:
        x = run()
        raw = json.dumps(x,ensure_ascii=False,allow_nan=False,sort_keys=True,
                         separators=(",",":"))+"\n"
        if args.check:
            require(raw==args.out.read_text(encoding="utf-8"),"full results differ")
        else:
            args.out.write_text(raw,encoding="utf-8")
    print(json.dumps(x["results"],ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
