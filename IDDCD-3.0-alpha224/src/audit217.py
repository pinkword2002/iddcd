"""Independent reversal challenge, deliberately outside the development loop.

Only this evaluator sees the spatial schedule. It sends a public observation
and need vector, receives one action, then delivers one actually paid receipt.
No main-study result, latent regime or future result enters any controller.
"""
from argparse import ArgumentParser
from collections import Counter, deque
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from math import exp, log
from pathlib import Path
from random import Random
from statistics import fmean, quantiles
from unittest.mock import patch

from mind216 import Individual216
from prev212 import Habitat212, LABELS179, SITES212, development139
from rival216 import Rival216
from world213 import EvidencePort213

HERE = Path(__file__).resolve().parent
BASE = 714
SEEDS = range(2178100, 2178124)
TWINS = range(2178000, 2178008)
LINES = ("LGL", "GLG")
ARMS = ("adaptive217", "adaptive216", "mute12", "rival216")
STAGES = ("open", "local", "global", "recover")
STEPS = 1152
REPS = 20_000
DRAW_SEED = 2178488
ALL = frozenset(SITES212)
ARCS = {"normal": (("IN","C","P","U"),("U","P","C","ACT")),
        "familiar": (("IN","P","U"),("U","P","ACT")),
        "direct": (("IN","C","U"),("U","C","ACT"))}
DEFINITIONS = {
    "IDDCD-core-designs.md": "7b2a03f065878a78723df1ddb050668be5b463eac35791efd3ed199744cc6811",
    "IDDCD-six-way-interaction.md": "7de7a5013ddb02eef59803eadf09f53e42fa07fc0f3d4cb2974e97d803dceee7",
}


def require(ok, *where):
    if not ok:
        raise AssertionError(where)


class Mute12(Individual216):
    """Static 12-tick pause, no episodic recall. All other choices remain autonomous."""
    def __init__(self, seed=BASE):
        super().__init__(seed, mode="mute")

    def receive(self, r):
        super().receive(r)
        if not self.locked and self.last["kind"] == "trial" and not any(r.intake):
            self.hold[r.site] = self.t + 12


def make(arm):
    if arm == "adaptive217":
        from mind217 import Individual217
        return Individual217(BASE, mode=arm)
    if arm == "adaptive216":
        return Individual216(BASE)
    if arm == "mute12":
        return Mute12()
    if arm == "rival216":
        return Rival216(BASE)
    if arm == "rival217":
        from rival217 import Rival217
        return Rival217(BASE)
    raise ValueError("unknown policy")


def schedule(seed, line, law):
    """No script, RNG or controller seed is shared with the main trials.

    Each site sees exactly 24 blocked ticks in every 48-tick exposure.
    Same per-site marginal, different dependence between separate sites.
    """
    if line not in LINES or set(law) != ALL:
        raise ValueError("invalid exposure design")
    rng = Random("withheld217/spatial/" + str(seed))
    blank = frozenset()
    plan = [("open", blank)] * 192
    for tag, clean in zip(line, (96,96,192), strict=True):
        a = set()
        for j in range(5):
            peers = [s for s in SITES212 if law[s][0] == j]
            require(len(peers) == 4, "unbalanced services")
            a.update(rng.sample(peers, 2))
        a = frozenset(a)
        blocked = (a, ALL - a) if tag == "L" else (ALL, blank)
        stage = "local" if tag == "L" else "global"
        for _ in range(4):
            i = rng.randrange(2)
            for phase in (i, 1-i):
                plan.extend([(stage, blocked[phase])] * 24)
        plan.extend([("recover", blank)] * clean)
    require(len(plan)==STEPS, "exposure length")
    return tuple(plan)


def masked_step(world, command, tokens, disabled):
    # Override only the simulator's copy for this one click. Its ready light
    # in the agent's immutable pre-action packet remains untouched.
    if command in (4,5) and world.site in disabled:
        world.public = replace(world.public, ready=False)
    return world.step(command, tokens)


def check_fee(o, gaps, drift, command, tokens, receipt, n):
    require((receipt.site, receipt.action, receipt.serial)==(o.site,command,n),
            "wrong receipt", n)
    cost = (.0013*(command in (1,2,3))+.003*(command in (4,5))+.009*(command==6)+.000012*tokens,
            .008*o.weather, 0., 0., .005*(o.help==1))
    require(cost==receipt.expense, "expense", n)
    independent = tuple(min(1.,max(0.,d+g+c-y)) for d,g,c,y in
                        zip(gaps, drift, cost, receipt.intake, strict=True))
    require(independent==receipt.gaps, "balance", n)
    return sum(independent)/5, int(max(independent)>=.75)


def usage(a):
    return a.calls, a.tokens, a.queries, a.queries215


class Budget:
    def __init__(self):
        self.paid = deque(maxlen=32)
        self.reads = deque(maxlen=32)
        self.counts = Counter()
        self.last = (0,0,0,0)

    def track(self, a, o, command, n):
        x = a.last
        now = usage(a)
        (calls,tokens,paid,reads) = [v-u for u,v in zip(self.last, now, strict=True)]
        self.last = now
        require(0<=x["expanded"]<=6 and 0<=x["valued"]<=7 and not a.scanned,
                "candidate budget", n)
        require(0<=calls==x["calls"]<=1 and 0<=tokens==x["tokens"]<=256,
                "text accounting", n)
        require(0<=reads<=1 and paid==int(command==6), "lookup or meter accounting", n)
        require(o.ready or command not in (4,5), "pressed despite unavailable signal", n)
        if o.meter is not None and o.ready:
            require(command==4+o.meter, "ignored commitment", n)
        require(len(a.refs)<=4 and len(a.refs)==len(set(a.refs)), "duplicate evidence", n)
        require(set(a.refs)<=set(k["seq"] for k in a.episodes)
                and all(1<=n-q<=96 for q in a.refs), "invalid citation", n)
        require(reads or not a.refs, "uncounted retrieval", n)
        self.paid.append(paid)
        self.reads.append(reads)
        c = self.counts
        c["peak_reads"] = max(c["peak_reads"],sum(self.reads))
        c["peak_paid"] = max(c["peak_paid"],sum(self.paid))
        require(c["peak_reads"]<=10 and c["peak_paid"]<=2,"rolling budget",n)
        c.update(calls=calls,tokens=tokens,paid=paid,reads=reads,references=len(a.refs),
                 expanded=x["expanded"],valued=x["valued"])
        return tokens


def classify_before(a):
    """Optional pre-feedback localization. Missing diagnostics can never count as hits."""
    v = getattr(a,"trace217",None)
    if v is None:
        return None
    label = v["scope"]["label"]
    require(label in ("unknown","clear","local","global") and label==v["used"],"bad label")
    return label


class Localization:
    """Descriptive only. An onset is two consecutive clicks at a blocked station.

    Take the label on the next decision, before more feedback. Follow each
    onset to its first completed opportunity at a different site, allowing
    at most 16 steps in the same 24-tick block. One open follow-up at a time.
    Separate correcting an error from merely retracting it. Missing/noncommittal
    labels and missing comparisons are retained, including at block boundaries.
    """
    def __init__(self):
        self.pending = None
        self.phases = {name:Counter() for name in ("local","global")}

    def observe(self, n, tag, blocked, site, retry, done, previous, label):
        # n is 1-based. The label announced this step describes observations
        # through n-1, never the result of n. Blocks align to 24-step boundaries.
        if previous is not None:
            start,stage,src,kind = previous
            c = self.phases[stage]
            if kind=="start":
                c["initial_"+label] += 1
                self.pending = (start,stage,src,label)
            else:
                first = self.pending[3]
                c["transition_"+first+"_"+label] += 1
                c["observed"] += 1
                if first in ("local","global") and first != stage:
                    c["wrong_followed"] += 1
                    if label==stage:
                        c["corrected"] += 1
                    elif label==first:
                        c["retained_error"] += 1
                    else:
                        c["withdrawn_only"] += 1
                if first==stage and label in ("local","global") and label!=stage:
                    c["acquired_error"] += 1
                self.pending = None
        if self.pending is not None:
            start,stage,src,_ = self.pending
            if n-start>16 or (n-1)//24!=(start-1)//24:
                self.phases[stage]["no_other"] += 1
                self.pending = None
            elif site!=src and done:
                return start,stage,src,"finish"
        if (self.pending is None and tag in self.phases and retry and site in blocked
                and (n-1)%24>0):
            self.phases[tag]["starts"] += 1
            return n,tag,site,"start"
        return None

    def finish(self):
        require(self.pending is None, "unfinished localization")
        out = {}
        for stage,c in self.phases.items():
            require(c["starts"]==c["observed"]+c["no_other"],"lost comparison")
            require(c["wrong_followed"]==c["corrected"]+c["retained_error"]+c["withdrawn_only"],
                    "lost initial errors")
            out[stage] = dict(c)
        return out


def trial(seed, line, plan, arm):
    a = make(arm)
    env = Habitat212(seed, "pristine")
    bill = Budget()
    actions = bytearray()
    stages = {s:Counter() for s in STAGES}
    runs = []
    streak = longest = 0
    total = bad = 0
    previous = None
    pending = None
    recent = None
    recovery = None
    localization = Localization()
    prior = None
    check_queue = deque(maxlen=32)
    checks = peak = 0
    for n,(stage,disabled) in enumerate(plan,1):
        o,gaps,rates = env.public,env.gaps,env.rates
        cmd = a.decide(o,gaps)
        actions.append(cmd)
        tokens = bill.track(a,o,cmd,n)
        retry = a.last["kind"]=="trial"
        first = cmd in (4,5) and not retry
        require(retry==(pending is not None), "pending second click", n)
        if retry:
            require(pending==(o.site,9-cmd), "wrong alternate", n)
        label = classify_before(a)
        if label is not None:
            launched = int(a.trace217["started"])
            require(not launched or (cmd in (1,2,3) and recent==o.site), "unearned check", n)
            check_queue.append(launched)
            peak = max(peak,sum(check_queue))
            checks += launched
            require(peak<=4, "extra cross-check", n)
        r = masked_step(env,cmd,tokens,disabled)
        gap,severe = check_fee(o,gaps,rates,cmd,tokens,r,n)
        hit = any(r.intake)
        require(not hit or (o.site not in disabled and cmd==4+env.law[o.site][1]),
                "service leak", n)
        a.receive(r)
        require(a.t==n==env.t, "clock")
        state = stages[stage]
        state.update(ticks=1,gap_sum=gap,high=severe,deliveries=int(hit),first=int(first),
                     trial=int(retry),double_miss=int(retry and not hit),
                     immediate=int(first and o.site==recent))
        if label is not None:
            if stage in ("local","global"):
                state["reported_"+label] += 1
            prior = localization.observe(n,stage,disabled,o.site,retry,retry or hit,prior,label)
        pending = (o.site,cmd) if first and not hit and r.after.ready else None
        recent = o.site if retry and not hit else None
        if stage != previous and stage=="recover":
            recovery = dict(start=n,first_success=None,length=0)
            runs.append(recovery)
        if stage=="recover":
            recovery["length"] += 1
            if hit and recovery["first_success"] is None:
                recovery["first_success"] = n-recovery["start"]+1
        total += gap
        bad += severe
        streak = (streak+1) if severe else 0
        longest = max(streak,longest)
        previous = stage
    require(len(actions)==STEPS and [x["length"] for x in runs]==[96,96,192], "exposure")
    require(a.models.n==sum(x["first"] for x in stages.values()),"extra learning")
    c = dict(bill.counts)
    require(usage(a)==bill.last,"unbilled actions")
    if arm=="adaptive217":
        progress = a.progress217()
        require(checks==progress["chosen"]["cross"]==(
                    progress["verified"]+progress["abandoned"]+progress["pending_check"]),
                "unsettled cross-check")
    else:
        progress = None
    return dict(gap=total/STEPS,severe=bad/STEPS,longest=longest,localization=localization.finish(),
                peak_checks=peak,progress=progress,
                actions=sha256(actions).hexdigest(),stages={s:dict(v) for s,v in stages.items()},
                immediate=sum(x["immediate"] for x in stages.values()),recovery=runs,
                first_relief=fmean(r["first_success"] or r["length"]+1 for r in runs),**c)


def grouped(seed):
    law = Habitat212(seed, "pristine").law
    rows = {}
    for line in LINES:
        plan = schedule(seed,line,law)
        rows[line] = {arm:trial(seed,line,plan,arm) for arm in ARMS}
    return dict(seed=seed,pairs=rows)


def summarize(rows):
    """The paired resample unit is the seed, not the time step, line or station."""
    require([r["seed"] for r in rows]==list(SEEDS),"sample changed")
    by_arm = {}
    for arm in ARMS:
        item = [row["pairs"][line][arm] for row in rows for line in LINES]
        measures = ("gap","severe","longest","first_relief","immediate",
                    "calls","tokens","reads","paid","expanded","valued")
        averaged = {k:fmean(r[k] for r in item) for k in measures}
        phases = {}
        for s in STAGES:
            # Pool exposure time. The two lines jointly have equal numbers of
            # local and global exposure ticks for each world seed.
            x = sum((Counter(r["stages"][s]) for r in item),Counter())
            phases[s] = dict(ticks=x["ticks"],gap=x["gap_sum"]/x["ticks"],
                             severe=x["high"]/x["ticks"],service=x["deliveries"]/x["ticks"],
                             immediate=x["immediate"],double_miss=x["double_miss"],
                             reported={k[9:]:v for k,v in x.items() if k.startswith("reported_")})
        localized = {tag:dict(sum((Counter(r["localization"][tag]) for r in item),Counter()))
                     for tag in ("local","global")}
        by_arm[arm] = dict(**averaged,phases=phases,localization=localized,peak_paid=max(x["peak_paid"] for x in item),
                           peak_reads=max(x["peak_reads"] for x in item),
                           no_recovery=sum(q["first_success"] is None for r in item for q in r["recovery"]))
        for m in ("gap","severe"):
            require(abs(sum(x[m]*x["ticks"] for x in phases.values())/(len(item)*STEPS)
                        -averaged[m])<1.e-10, "stage reconstruction",arm,m)
    rng = Random(DRAW_SEED)
    n = len(rows)
    draws = [[rng.randrange(n) for _ in range(n)] for _ in range(REPS)]
    tests = {}
    for other in ARMS[1:]:
        table = {}
        for metric in ("gap","severe"):
            d = [fmean(r["pairs"][line][ARMS[0]][metric]-r["pairs"][line][other][metric]
                       for line in LINES) for r in rows]
            b = [sum(map(d.__getitem__,pick))/n for pick in draws]
            q = quantiles(b, n=240, method="inclusive")
            table[metric] = dict(delta=fmean(d),lower=sum(v<0 for v in d),
                                 equal=d.count(0.),higher=sum(v>0 for v in d),
                                 interval=[q[0],q[-1]],passed=q[-1]<0.)
        tests[other] = dict(**table,joint=all(v["passed"] for v in table.values()))
    return dict(actions=len(rows)*len(LINES)*len(ARMS)*STEPS,means=by_arm,paired=tests)


def supplement(rows):
    """Post-plan challenger. Never alter or add rows to the primary family."""
    records = []
    for r in rows:
        k = r["seed"]
        law = Habitat212(k,"pristine").law
        pair = {line:trial(k,line,schedule(k,line,law),"rival217") for line in LINES}
        records.append(dict(seed=k,pairs=pair))
    return dict(records=records,summary=secondary(rows,records))


def secondary(rows, challengers):
    require([r["seed"] for r in rows]==[r["seed"] for r in challengers]==list(SEEDS),
            "additional pairing")
    result = {}
    for metric in ("gap","severe","first_relief","longest","immediate"):
        other = [fmean(x["pairs"][line][metric] for line in LINES) for x in challengers]
        differences = [fmean(x["pairs"][line]["adaptive217"][metric] for line in LINES)-y
                       for x,y in zip(rows,other,strict=True)]
        result[metric] = dict(rival217=fmean(other),delta=fmean(differences),
                              lower=sum(d<0 for d in differences),higher=sum(d>0 for d in differences))
    return dict(actions=len(challengers)*len(LINES)*STEPS,means=result)


def snapshot(a):
    """Independent immutable description for rejected receipts or duplicated intents.

    Include stochastic state, not only externally visible metrics. Exclude the
    immutable inherited lookup bank like the production codec, without using it.
    """
    bank = a.port.bank
    def walk(v):
        if v is bank:
            return ("lookup-bank",)
        k = type(v).__name__
        if isinstance(v,Random):
            return k,v.getstate()
        if isinstance(v,dict):
            return k,tuple((walk(i),walk(j)) for i,j in v.items())
        if isinstance(v,(tuple,list,deque)):
            return k,getattr(v,"maxlen",None),tuple(walk(x) for x in v)
        if isinstance(v,(set,frozenset)):
            return k,frozenset(walk(x) for x in v)
        if hasattr(v,"__dict__"):
            return k,walk(vars(v))
        if hasattr(type(v),"__slots__"):
            return k,tuple((i,walk(getattr(v,i))) for i in type(v).__slots__)
        return k,v
    return walk(a)


def invalid(a, receipt):
    before = snapshot(a)
    try:
        a.receive(receipt)
    except (ValueError,RuntimeError):
        require(before==snapshot(a),"rejected packet altered state",receipt.serial)
        return
    raise AssertionError(("accepted invalid packet",receipt.serial))


def denial(*args, **kwargs):
    raise AssertionError("agent attempted hidden environment lookup")


def check_six(a,o,cmd,n,signals,stats):
    v = a.perspectives()
    require(v["stamp"]==(a.epoch,n,o.site) and v["self_model"]["action"]==cmd,
            "stale perspective",n)
    s = v["six"]
    require(len(s)==6 and s[1] is None and s[5] is None,"unobserved state invented")
    require(s[2] is o.present and s[3] is (not o.present and not o.trace),
            "environment confused with observer",n)
    stats["residual"] += int(not o.present and o.trace)
    report = a.last.get("attributed")
    if report is None:
        require(s[4] is None, "invented testimony", n)
    else:
        require((s[4]>.5)==bool(report),"speaker position changed",n)
        stats["attributed"] += 1
        stats["disagreement"] += int(s[0] is not None and s[0]!=.5 and (s[0]>.5)!=bool(report))
    origins = v["objective"]["sources"]
    require(len(origins)==len(set(origins)),"duplicate vote",n)
    route = a.last["route"]
    require(v["route"]==ARCS[route],"invalid path",n)
    require(len(signals)<=1 and sum(p["tokens"] for p in signals)==a.last["tokens"] and
            sum(p["calls"] for p in signals)==a.last["calls"],"signal bill",n)
    if route=="familiar":
        require(not signals,"reopened current signal on familiar path",n)
    if route=="direct":
        require(cmd!=6 and len(signals)==1 and signals[0]["route"]=="direct" and
                len(signals[0]["trace"])<=1,"incorrect direct path",n)
    stats[route] += 1


def compare_scope(history,t,observed):
    """Reconstruct public evidence from receipts, not from the learner's buffers."""
    unique = {}
    for k,s,failure in reversed(history):
        if k<=t-18:
            break
        unique.setdefault(s,(k,failure))
    misses = sorted((k,s) for s,(k,f) in unique.items() if f)
    latest = max((k for k,f in unique.values() if not f),default=-1)
    anchor,where = misses[-1] if misses else (None,None)
    votes = []
    odds = 0.
    p = .5
    label = "clear" if latest>=0 else "unknown"
    if misses:
        for s,(k,fail) in unique.items():
            if s==where or fail and k<latest:
                continue
            value = 1.47 if fail else (-1.96 if k>anchor else -.55)
            odds += value * 2**((k-t)/11)
            votes.append((k,s,fail))
        p = 1./(1+exp(-min(2.75,max(-2.75,odds))))
        label = "global" if p>=.72 else "local" if p<=.32 else "unknown"
    if observed is not None:
        require(observed["anchor"]==where and observed["at"]==anchor and
                observed["observed"]==len(unique) and observed["failed_sites"]==len(misses)
                and observed["support"]==tuple(k for k,s in misses) and
                observed["witnesses"]==tuple(sorted(votes)) and
                observed["label"]==label and abs(observed["p_global"]-p)<1.e-14,
                "unearned or unfounded evidence",t)
    return label,p


class IndependentCredit:
    """Recompute propensity and credit from the history of actual assignments."""
    def __init__(self):
        self.coin = Random("IDDCD217/benefit/714")
        self.prior = []
        self.scores = []
        self.gaps = []
        self.pending = {}
        self.support = []
        self.audit = Counter()

    def prior_stats(self,key):
        rows = [v for v in self.scores if v[0][:len(key)]==key]
        terms = [(0.96**i,a,y,g) for i,(_,a,y,g) in enumerate(reversed(rows))]
        w = sum(z[0] for z in terms)
        b = sum(weight*value for weight,a,y,value in terms)
        outputs = []
        for choice in (False,True):
            mass = sum(x[0] for x in terms if x[1]==choice)
            amount = sum(x[0]*x[2] for x in terms if x[1]==choice)
            outputs.append((mass,amount))
        return w,b,outputs

    def inspect(self,a,n,d):
        report = a.trace217
        compare_scope(self.support,n-1,report["scope"])
        offer = report["offer"]
        if offer is None:
            require(not report["started"] and not a.trace216["read"],"unassigned invocation")
            return
        ctx = offer["ctx"]
        choice = offer["chosen"]
        k = offer["kind"]
        self.audit["offered_"+k] += 1
        self.audit["chosen_"+k] += int(choice)
        require(offer["start"]==n and ctx[0]==k and offer["initial"]==sum(d)/5,
                "bad assignment timestamp")
        require(choice==bool(report["started"] if k=="cross" else a.trace216["read"]),
                "assignment did not match actual invocation")
        group,pooled,broad = self.prior_stats((k,))
        mass,s,by_ctx = self.prior_stats(ctx)
        q = (s+9*pooled/(group+15))/(mass+9)
        m = [(local_y+6*shared_y/(6+shared_n))/(6+local_n) for
             (shared_n,shared_y),(local_n,local_y) in zip(broad,by_ctx,strict=True)]
        p0 = offer["p0"]
        p = 1/(1+exp(-(log(p0/(1-p0))+max(-2.7,min(2.7,68*q)))))
        p = min(.90,max(.10,p))
        require(offer["chosen"]==(self.coin.random()<p) and
                max(abs(offer[name]-value) for name,value in (
                    ("m0",m[0]),("m1",m[1]),("mass",mass),("p",p),("q",q)))<1.e-12,
                "post-feedback assignment",n)
        self.pending[n+11] = offer

    def commit(self,a,n,r,closed):
        self.gaps.append(sum(r.gaps)/5)
        if closed:
            pre,x = compare_scope(self.support,n,None)
            self.support.append((n,r.site,not any(r.intake)))
            post,y = compare_scope(self.support,n,None)
            actual = a._judgment217
            require((actual["before"],actual["after"])==(pre,post) and
                    abs(actual["prior"]-x)+abs(actual["current"]-y)<1.e-13,"bad revision")
        else:
            require(a._judgment217 is None,"spurious revision")
        outcome = a.benefit.last
        if n not in self.pending:
            require(outcome is None,"unexpected credit",n)
            return
        offer = self.pending.pop(n)
        reward = offer["initial"]-fmean(self.gaps[-12:])
        ctx,choice = offer["ctx"],offer["chosen"]
        p,m1,m0 = offer["p"],offer["m1"],offer["m0"]
        aug1 = m1 + int(choice)*(reward-m1)/p
        aug0 = m0 + int(not choice)*(reward-m0)/(1-p)
        gamma = aug1-aug0
        require(outcome["stop"]==n and outcome["count"]==12 and
                all(outcome[k]==v for k,v in offer.items()) and
                abs(gamma-outcome["gamma"])<1.e-12 and abs(reward-outcome["reward"])<1.e-14,
                "credit for unobserved outcome",n)
        self.scores.append((ctx,choice,reward,gamma))
        self.audit["graded_"+ctx[0]] += 1


def protocol(seed, arm="adaptive217", steps=384):
    """Use public packets only. Check timing of plans, accepted facts, and retries."""
    a = make(arm)
    w = Habitat212(seed,"pristine")
    plan = schedule(seed,"LGL" if seed%2 else "GLG",w.law)
    bill = Budget()
    count = Counter()
    messages = []
    requests = []
    original = EvidencePort213.read
    def record(self,*args,**kwargs):
        r = original(self,*args,**kwargs)
        messages.append(deepcopy(r))
        return r
    def lookup(site,before):
        require(before==a.t+1,"memory cutoff")
        requests.append((site,before))
        return [x["id"] for x in reversed(a.episodes)]
    active = 0
    review = IndependentCredit() if arm=="adaptive217" else None
    for n,(_,disabled) in enumerate(plan[:steps],1):
        obs,d,rates = w.public,w.gaps,w.rates
        before = a.trust.report()["updates"]
        require(a.models.n==a.encoded==count["first"],"duplicate press evidence",n)
        messages.clear()
        requests.clear()
        check_packet = n in (1,32,64,129,193,208,241,301,383)
        reads = a.queries215
        with (patch.object(Habitat212,"__getattribute__",denial),
              patch.object(EvidencePort213,"read",record)):
            cmd = a.decide(obs,d,lookup=lookup)
            check_packet = check_packet or (a.queries215>reads and active<2)
            if a.queries215>reads:
                active += 1
            old = snapshot(a) if check_packet else None
            require(cmd==a.decide(obs,d,lookup=lookup),"duplicate changed intent",n)
            if check_packet:
                require(old==snapshot(a),"duplicate mutated state",n)
                count["state_matches"] += 1
        require(a.queries215-reads==len(requests)<=1,"unbilled request",n)
        if requests:
            require(requests[0][0]==obs.site,"unexpected lookup",n)
        check_six(a,obs,cmd,n,messages,count)
        if review is not None:
            review.inspect(a,n,d)
        tokens = bill.track(a,obs,cmd,n)
        require(a.models.n==a.encoded==count["first"],"future label",n)
        require(a.trust.report()["updates"]==before,"unconfirmed report",n)
        r = masked_step(w,cmd,tokens,disabled)
        check_fee(obs,d,rates,cmd,tokens,r,n)
        if check_packet:
            invalid(a,replace(r,serial=n+1))
            if n>1:
                invalid(a,replace(r,serial=n-1))
        first = cmd in (4,5) and a.last["kind"]!="trial"
        hit = any(r.intake)
        credit = int((hit or cmd==6) and a._query is not None)
        with patch.object(Habitat212,"__getattribute__",denial):
            a.receive(r)
        if review is not None:
            review.commit(a,n,r,hit or a.last["kind"]=="trial")
        expected = count["first"] + first
        require(a.t==n and a.encoded==a.models.n==expected,"label accounting",n)
        require(a.trust.report()["updates"]==before+credit,"testimony accounting",n)
        if cmd in (4,5):
            cf = a.counterfactual()
            require(cf["would_serve"] is None and cf["bounds"]==(0.,1.),
                    "unsampled intervention claimed",n)
        if check_packet:
            invalid(a,r)
            count["rejected_packets"] += 2+int(n>1)
        count.update(first=int(first),second=int(cmd in (4,5) and not first),
                     verified_reports=credit,press_misses=int(cmd in (4,5) and not hit))
        require(a.wm.feedback==count["first"]+count["second"],"inconsistent world updates")
        require(usage(a)==bill.last,"usage changed after settlement")
    require(a.explain()["development"]==development139()==dict(realization=None,transcendence=None),
            "unmeasured development claimed")
    if review is not None:
        require(len(review.scores)==a.progress217()["credited"] and
                len(review.pending)==a.progress217()["unfinished"] and
                len(review.support)==a.progress217()["judgments"],"incomplete accounting")
        count["outstanding"] = len(review.pending)
        count["closed"] = len(review.support)
        count.update(review.audit)
    return dict(seed=seed,steps=steps,**dict(bill.counts),**dict(count))


def fork_service(w,blocked):
    """Alternative station accessible by a real exit. Nothing feeds back."""
    fork = deepcopy(w)
    site = fork.site
    move = masked_step(fork,1,0,blocked)
    require(fork.site!=site and move.after.ready,"new site unavailable in test")
    key = fork.law[fork.site][1] + 4
    return any(masked_step(fork,key,0,blocked).intake)


def twin(seed,arm="adaptive217"):
    """Externally distinct situations that give the same first two failures.

    The evaluator checks a never-chosen path in an isolated copy. Continue both
    actual histories for 48 steps, tagging the first distinguishing receipt.
    """
    envs = [Habitat212(seed,"pristine") for _ in range(2)]
    minds = [make(arm) for _ in envs]
    home = envs[0].site
    scopes = [frozenset([home]),ALL]
    require(home==envs[1].site,"mismatched initial condition")
    pair = fork = diverged = None
    decisions = [[],[]]
    outcomes = [[],[]]
    for tick in range(1,49):
        issued = []
        receipts = []
        for i,(a,w,mask) in enumerate(zip(minds,envs,scopes,strict=True)):
            o,d,rates = w.public,w.gaps,w.rates
            cmd = a.decide(o,d)
            details = deepcopy((a.last,a.perspectives(),getattr(a,"trace217",{})))
            issued.append((cmd,details))
            decisions[i].append(classify_before(a))
            tokens = a.last["tokens"]
            r = masked_step(w,cmd,tokens,mask)
            check_fee(o,d,rates,cmd,tokens,r,tick)
            a.receive(r)
            receipts.append(r)
            if cmd in (4,5):
                outcomes[i].append([tick,int(any(r.intake))])
        if diverged is None:
            require(issued[0]==issued[1],"same history, different pre-feedback intent",tick)
            if receipts[0]!=receipts[1]:
                require(any(receipts[0].intake) and not any(receipts[1].intake)
                        and receipts[0].site!=home,"unsupported distinction",tick)
                diverged = tick
            else:
                if pair is None and minds[0].last["kind"]=="trial" and receipts[0].site==home:
                    require(not any(receipts[0].intake),"bad pair",tick)
                    pair = tick
                    fork = [fork_service(w,b) for w,b in zip(envs,scopes,strict=True)]
                    require(fork==[True,False],"no latent contrast")
                    require(snapshot(minds[0])==snapshot(minds[1]),"one-site observational alias",tick)
    require(pair is not None and (diverged is None or pair<diverged),"no home pair",seed)
    return dict(seed=seed,first_double_miss=pair,other_site_can_serve=fork,
                first_different_receipt=diverged,identical_decisions_through=diverged or 48,
                calls=decisions,press_results=outcomes)


def run():
    require(tuple(LABELS179)==("生理","安全","认可","尊重","满足他人"),"needs")
    for path,digest in DEFINITIONS.items():
        require(sha256((HERE/path).read_bytes()).hexdigest()==digest,"definition changed",path)
    protocols = [protocol(s) for s in TWINS]
    aliases = [twin(s) for s in TWINS]
    rounds = [grouped(s) for s in SEEDS]
    return dict(definitions=DEFINITIONS,protocol=protocols,twins=aliases,extra=supplement(rounds),
                records=rounds,summary=summarize(rounds),resamples=REPS,draw_seed=DRAW_SEED)


def main():
    p = ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    args = p.parse_args()
    result = run()
    args.out.mkdir(exist_ok=True,parents=True)
    (args.out/"audit217.json").write_text(json.dumps(result,sort_keys=True,allow_nan=False,
                                                    ensure_ascii=False,indent=2)+"\n")
    print(result["summary"]["paired"])


if __name__=="__main__":
    main()
