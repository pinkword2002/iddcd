"""Independent, integer-site replay. Does not import the subject or simulator.

The true calendar and unchosen futures exist only on this evaluation side.
Inputs are commands, debits, planning masks and claimed rights. Reconstruct
the 225 expiry and the direct anchor from paid deliveries. Learned expression
selection and gains are not inferred from the outcome.
"""
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
import gzip
from hashlib import sha256
from itertools import combinations, repeat
import json
from math import fsum
from pathlib import Path
from random import Random
from struct import Struct, pack

from audit_check221 import charges, ensure, step, signature
from audit225_check import WIRE, calendar as prior, itinerary
from audit226_check import Book as Personal
from audit227_exact import compare

HERE = Path(__file__).resolve().parent
MAIN, PREV, OLD, ANCHOR = "adaptive227", "adaptive226", "adaptive225", "anchor"
PARENTS = (MAIN, PREV, OLD, ANCHOR)
LOCAL, BOTH, ONCE = "local", "both", "once"
LEVELS = ("ordinary", "urgent")
FUTURES = ("return", "repeat", "hold")
EXTRA = Struct("<6I3B")
SEEDS = tuple(range(32750000, 32750120))


def calendar(seed):
    """Independently choose switch dates and pressure trajectories on integer sites."""
    plant, training, original = prior(seed)
    order = [(kind, f) for kind in LEVELS for f in ("return", "repeat", "hold", "return", "repeat")]
    Random("audit227/carry/"+str(seed)).shuffle(order)
    result = []
    for (role, closed, courses, _), keep in zip(original, order, strict=True):
        swapped, _, _ = courses["long16"][0]
        schedules = {}
        for stress in LEVELS:
            target = role if stress == "urgent" else 5
            denied = [(plant.origin, closed[0][1], target)]*20
            paths = {f: [] for f in FUTURES}
            for day in range(1,101):
                recurrent = any(a<=day<=b for a,b in ((21,36),(45,60),(69,84),(93,100)))
                for f in FUTURES:
                    alter = day<=12 or f=="hold" or (f=="repeat" and recurrent)
                    paths[f].append((swapped if alter else plant.origin, 0, target))
            ensure([sum(m[0]==swapped for m in paths[f]) for f in FUTURES]==[12,68,100],
                   "incorrect total exposure")
            schedules[stress] = denied, paths
        result.append((schedules,list(keep)))
    ensure(len(training)==1024 and len(result)==10 and len(plant.draw)>=2224, "bad time bounds")
    return plant, training, result


def valid(rights):
    return (0<=rights<32 and (not rights or rights&1)
            and (not rights&4 or rights&2) and (not rights&8 or rights&4))


class Ledger(Personal):
    """Independent timer inherited from the 226 checker plus pre-hit modal counts."""
    def __init__(self):
        super().__init__()
        self.history = {}
        self.until = 0
        self.modal = {}
        self.recent = None
        self.last_trial = -12
        self.due = {}

    def intake(self, end, s, now):
        if now >= 0:
            old = self.role.get(s)
            if old is not None and old != now:
                self.until = end+12 if self.modal[s]==now else 0
                self.recent = (s,old,now,end)
            c = self.history.setdefault(s, Counter())
            c[now] += 1
            rankings = c.most_common(2)
            self.modal[s] = (rankings[0][0] if len(rankings)==1 or
                             rankings[0][1]>rankings[1][1] else None)
        super().intake(end, s, now)

    def anchor(self, t, lens):
        hidden = self.timer(t,lens)
        if t < self.until:
            hidden &= ~sum(1<<s for s, k in self.role.items() if self.modal[s]==k)
        return hidden

    def validate(self, t, arm, row, high, forced):
        code, mask, lens, hold, add, votes, before, release, legacy, proposal, base, offers, r, l, flags = row
        if arm == ANCHOR and t>=1024:
            ensure(mask==self.anchor(t,lens) and votes==mask and not hold and not add
                   and not any(row[6:]), "anchor discrepancy",t)
            return
        if t<1024 or arm in (PREV, OLD):
            if t<1024 or arm==OLD:
                ensure(not any(row[6:]), "unauthorized report")
            else:
                ensure(not (base|offers|l) and flags==int(bool(r&8)), "incorrect 226 fields")
            super().check(t, arm, row[:10]+(r,))
            return
        ensure(arm==MAIN and valid(r) and valid(l) and flags<256, "invalid 227 rights",t)
        group,local,trial,p80=(bool(flags&k) for k in (16,32,64,128))
        ensure(not (group and local) and (not trial or group or local) and (not p80 or trial)
               and (not group or not release) and (not forced or not trial or forced==LOCAL and group),
               "invalid assignment record",t)
        if group or local:
            ensure(t-self.last_trial>=12 and not high, "unsafe trial",t)
            self.last_trial=t
        if trial:
            self.due[t+12,"short"]=1
            self.due[t+48,"long"]=1
        program = bool(flags&1)
        known = sum(1<<s for s in self.role)
        newest = sum(1<<s for s,v in self.last.items() if v==t)
        screens = mask | legacy | proposal | base | before | offers | release
        ensure(not lens&~known and not screens & (lens | ~known | newest),
               "outside eligible old records",t)
        ensure(legacy==self.required(t,lens,OLD,high) and not legacy&~base
               and bool(flags&2)==high and bool(flags&4)==(not proposal),
               "urgency, expiry or old ballot",t)
        ensure(not offers&~proposal and not release&~offers and
               (not offers or l&4) and (not proposal or r&4) and
               (not release or program and l&8) and (not l&8 or program),
               "invalid exception",t)
        ensure(program==bool(r&8) and (not program or flags&8)
               and (not program or not votes) and (program or mask==base),
               "source without permission",t)
        ensure(before==(proposal if program else legacy)
               and hold==before&~release and mask==(hold|votes) and add==hold&~votes,
               "inconsistent execution",t)
        if forced:
            ensure(not l&8 and not release and (forced==LOCAL or not program),
                   "intervention crossed",t)


@dataclass(slots=True)
class Point:
    wire: tuple
    site: int
    served: int
    stale: int
    urgent: bool
    charge: int
    after: tuple


def unpack(raw, n, adaptive):
    lines = b64decode(raw["log"], validate=True)
    ensure(len(lines)==WIRE.size*n,"missing commands")
    if adaptive:
        details = b64decode(raw["more"], validate=True)
        ensure(len(details)==EXTRA.size*n, "missing rights")
        rights = EXTRA.iter_unpack(details)
    else:
        ensure("more" not in raw, "unexpected rights")
        rights = repeat((0,)*9,n)
    for entry, extra in zip(WIRE.iter_unpack(lines),rights,strict=True):
        yield entry+extra


def replay(plant, state, book, t0, ticks, raw, arm, rule=None, once=0):
    """Rebuild actions, receipts and personal evidence, auditing charges independently."""
    n = len(ticks)
    ensure(itinerary(ticks)==raw["calendar"], "changed pressure or service law")
    plant.schedules[0] = [None]*t0 + ticks
    bill, physical = Counter(), sha256()
    trace, stats = [],Counter()
    deficits = []
    for j, row in enumerate(unpack(raw,n,t0>=1024 and arm in (MAIN,PREV))):
        t,site = t0+j,state[0]
        urgent = max(state[1])>=.75
        code, mask, lens, _, _, votes, before, release, _, proposal, base, offers, _, _, flags = row
        forced = rule if rule in (LOCAL,BOTH) else BOTH if rule==ONCE and j+1==once else None
        book.validate(t,arm,row,urgent,forced)
        if flags&48:
            ensure(max(state[1])<.70, "close to urgent need")
        cmd, tokens = charges(code,book.log,bill,t)
        state, served, fill, fee = step(plant, 0, t, state, cmd, tokens)
        physical.update(pack("<IBb7d", code, site, served, *state[1], fill, fee))
        if t>=1024:
            # Only the independent scorer sees the true purposes at this tick.
            stale = sum(1<<s for s,k in book.role.items() if k!=ticks[j][0][s]) & ~lens
            passed = release & ~mask
            moved = mask ^ base
            cost = round(fee*1e6)
            ensure(abs(cost*1e-6-fee)<1e-12,"non-integral charge")
            trace.append(Point(row,site,served,stale,urgent,cost,state[1]))
            deficits.append(fsum(state[1]))
            stats["steps"] += 1
            stats["S"] += max(state[1])>=.75
            stats["C"] += max(state[1])==1.
            stats["beforeHigh"] += urgent
            stats["microFee"] += cost
            stats["deliveries"] += served>=0
            stats["wrongVisible"] += (stale&~mask).bit_count()
            stats["wrongHide"] += (mask&~stale).bit_count()
            stats["blocked"] += mask.bit_count()
            stats["stale"] += stale.bit_count()
            stats["passed"] += passed.bit_count()
            stats["veto"] += (release&votes).bit_count()
            stats["released"] += release.bit_count()
            stats["wrongOpen"] += (passed&stale).bit_count()
            stats["program"] += bool(flags&1)
            stats["emptyGroup"] += bool(flags&1) and not proposal
            stats["highGroup"] += bool(flags&1) and urgent
            stats["highPass"] += passed.bit_count()*urgent
            stats["highWrong"] += (passed&stale).bit_count()*urgent
            if arm == MAIN:
                stats["eligible"] += bool(flags&8)
                stats["reserved"] += bool(flags&48)
                stats["trialGroup"] += flags&80==80
                stats["trialLocal"] += flags&96==96
                stats["trialP80"] += bool(flags&128)
                stats["mature12"] += book.due.pop((t+1,"short"),0)
                stats["mature48"] += book.due.pop((t+1,"long"),0)
                stats["screenChanged"] += bool(moved)
                stats["emptyChanged"] += bool(moved) and not proposal
                stats["proposedLocal"] += offers.bit_count()
                stats["eligibleOpen"] += (offers & before & ~votes).bit_count()
                stats["outdatedAdded"] += (base&~mask&stale).bit_count()
                stats["freshAdded"] += (base&~mask&~stale).bit_count()
                stats["outdatedHidden"] += (mask&~base&stale).bit_count()
                stats["freshHidden"] += (mask&~base&~stale).bit_count()
                if passed:
                    roles = () if not book.recent else book.recent[1:3]
                    stats["matchingRole"] += sum(bool(passed & (1<<s)) and k in roles
                                                  for s,k in book.role.items())
        book.intake(t+1,site,served)
    ensure(physical.hexdigest()==raw["physical"], "reconstructed physical ledger mismatch",t0)
    if t0>=1024:
        stats["D"] = fsum(deficits)
        for name in ("reads","checks","paid","tokens","calls","normal","familiar","direct"):
            stats[name] += bill[name]
        ensure(stats["passed"]+stats["veto"]==stats["released"]
               and stats["wrongHide"]+stats["stale"]==stats["blocked"]+stats["wrongVisible"],
               "inconsistent errors")
    if n==100:
        ensure(stats["S"]==raw["severe"] and stats["C"]==raw["limit"],"incorrect burden")
        stats["windows"] += 1
        stats["everOpen"] += bool(stats["passed"])
        stats["everWrong"] += bool(stats["wrongOpen"])
    return state,trace,stats


def first(a,b,law1,law2):
    ensure(len(a)==len(b)==100,"different follow-up")
    for j,(x,y) in enumerate(zip(a,b,strict=True)):
        ensure(x.wire==y.wire and x.site==y.site and x.charge==y.charge
               and x.urgent==y.urgent,"action anticipated evidence",j+1)
        if x.served!=y.served:
            ensure(j>=12 and x.wire[0]&7 in (4,5) and
                   (x.served,y.served)==(law1[j][0][x.site],law2[j][0][x.site]),
                   "unexplained distinction")
            return j+1
        ensure(x.after==y.after,"gaps anticipated evidence")
    return 0


def dilemma(a,b,reveal):
    """Until first discriminating receipt, both actions must see the same personal data."""
    ensure(not reveal or reveal>=21, "premature receipt")
    count=Counter()
    for j in range(20,reveal or 100):
        x,y=a[j],b[j]
        ensure(x.wire==y.wire,"nonidentical proposals")
        _,mask,_,_,_,votes,before,release,_,_,base,offers,*_ = x.wire
        opposite = x.stale ^ y.stale
        for label,universe in (("factual",opposite),("held",opposite & before & ~votes),
                               ("offers",opposite & offers),("changed",opposite & (mask^base))):
            blocked,visible=universe&mask,universe&~mask
            count[label] += universe.bit_count()
            for name,m in (("Return",x),("Repeat",y)):
                count[label+"Hidden"+name] += (blocked&~m.stale).bit_count()
                count[label+"Visible"+name] += (visible&m.stale).bit_count()
                count[label+"WrongOpen"+name] += (release&visible&m.stale).bit_count()
            count[label+"Passed"] += (release&visible).bit_count()
    for label in ("factual","held","offers","changed"):
        ensure(count[label]==sum(count[label+d+future] for d in ("Hidden","Visible")
                                 for future in ("Return","Repeat"))
               and count[label+"Passed"]==count[label+"WrongOpenReturn"]+count[label+"WrongOpenRepeat"],
               "incorrect opposite classification")
        count[label+"Window"] += bool(count[label])
    return count


def contrasts(a,b):
    """Distinguish a change in state, command, price, evidence and physical burden."""
    def where(fn):
        return next((k for k,(x,y) in enumerate(zip(a,b,strict=True),1) if fn(x)!=fn(y)),0)
    dates = dict(mask=where(lambda x:x.wire[1]), command=where(lambda x:x.wire[0]&7),
                 costs=where(lambda x:x.charge), evidence=where(lambda x:(x.site,x.served)),
                 gaps=where(lambda x:x.after), screen=where(lambda x:x.wire[3]),
                 services=where(lambda x:(x.site,x.served) if x.served>=0 else None))
    return dates


def intervention(full,shadow,day):
    ensure(full[:day-1]==shadow[:day-1],"premature single decision change")
    x,y=full[day-1],shadow[day-1]
    a,b=x.wire,y.wire
    ensure(x.site==y.site and a[2]==b[2] and a[8:12]==b[8:12] and a[1]!=a[10]
           and a[-1]&1 and not b[-1]&1 and b[1]==a[10],
           "wrong one-step counterfactual",day)
    dates=contrasts(full,shadow)
    ensure(dates["mask"]==day and (not dates["command"] or dates["command"]>=day),
           "unfaithful decision replay")
    return dict(day=day, old_mask=a[10], mask=a[1], released=a[7], site=x.site,
                full=a[0]&7, baseline=b[0]&7, high=x.urgent, first=dates)


def reconstruct(seed,arm,history):
    plant,training,events = calendar(seed)
    book=Ledger()
    state,_,_=replay(plant,plant.root,book,0,training,history["training"],arm)
    steps=1024
    rules = (arm,LOCAL,BOTH) if arm==MAIN else (arm,)
    scores = {r:{f"{q}.{f}":Counter() for q in LEVELS for f in FUTURES} for r in rules}
    scores[arm]["continuous"]=Counter()
    note = dict(pairs={q:Counter() for q in LEVELS}, once={q:Counter() for q in LEVELS},
                flips=[], prefix=Counter(), discrepancies={})
    if arm==MAIN:
        scores[ONCE]={f"{q}.{f}":Counter() for q in LEVELS for f in FUTURES[:2]}
    for i,((schedules,keep),episode) in enumerate(zip(events,history["episodes"],strict=True)):
        ensure(keep==episode["keep"] and set(episode["pressures"])==set(LEVELS),
               "changed schedule")
        t0=1024+i*120
        chosen=None
        for stress in LEVELS:
            block,futures=schedules[stress]
            record=episode["pressures"][stress]
            trigger=record["trigger"]
            offered=set(rules)|({ONCE} if trigger else set())
            ensure(arm==MAIN or not trigger,"spurious one-step replay")
            ensure(set(record["run"])==offered,"unregistered counterfactual")
            start=deepcopy(book)
            checkpoint,_,denied=replay(plant,state,start,t0,block,record["block"],arm)
            steps+=20
            if stress==keep[0]:
                scores[arm]["continuous"].update(denied)
            baseline,once={},{}
            for rule in (*rules,ONCE):
                if rule==ONCE and not trigger:
                    if arm==MAIN:
                        for future in FUTURES[:2]:
                            scores[ONCE][f"{stress}.{future}"]["S"]+=baseline[future][1]["S"]
                    continue
                names=FUTURES[:2] if rule==ONCE else FUTURES
                observed=record["run"][rule]
                ensure(set(observed["paths"])==set(names),"missing future")
                traces={}
                for future in names:
                    tag=f"{stress}.{future}"
                    lead=deepcopy(start)
                    settled,path,metrics = replay(plant,checkpoint,lead,t0+20,futures[future],
                                                  observed["paths"][future],arm,rule,trigger)
                    steps+=len(path)
                    traces[future]=path
                    if rule==arm:
                        baseline[future]=(path,metrics)
                        if keep==[stress,future]:
                            chosen=settled,lead
                            scores[arm]["continuous"].update(metrics)
                    else:
                        original,base=baseline[future]
                        times=contrasts(original,path)
                        ref=note["discrepancies"].setdefault(f"{tag}/{rule}",Counter())
                        ref.update({k:int(v>0) for k,v in times.items()})
                        ref.update(windows=1, benefit=int(base["S"]<metrics["S"]),
                                   harm=int(base["S"]>metrics["S"]),
                                   same=int(base["S"]==metrics["S"]))
                        if rule==ONCE:
                            evidence=intervention(original,path,trigger)
                            once[future]=(evidence,base["S"],metrics["S"])
                    scores[rule][tag].update(metrics if rule!=ONCE else {"S":metrics["S"]})
                firsts={f"{x}/{y}":first(traces[x],traces[y],futures[x],futures[y])
                        for x,y in combinations(names,2)}
                ensure(firsts==observed["first"],"incorrect observation date")
                if rule==MAIN:
                    when=firsts["return/repeat"]
                    note["prefix"][f"{stress}.{when}"]+=1
                    note["pairs"][stress].update(dilemma(traces["return"],traces["repeat"],when))
                    for f in FUTURES[:2]:
                        day=next((d for d in range(13,21) if traces[f][d-1].wire[-1]&1 and
                                  traces[f][d-1].wire[1]!=traces[f][d-1].wire[10]),0)
                        ensure(day==trigger,"selective or missed one-shot window")
            if trigger:
                first_case,left,right=once["return"]
                second_case,c,d=once["repeat"]
                ensure(all(first_case[k]==second_case[k] for k in first_case if k!="first"),
                       "one-shot perceived a future difference")
                changes=first_case["full"]!=first_case["baseline"]
                flip=(left-right)*(c-d)<0
                note["once"][stress].update(active=1, direct=int(changes), high=int(first_case["high"]),
                                            flips=int(flip), directFlips=int(flip and changes))
                if flip:
                    note["flips"].append(dict(seed=seed,episode=i+1,pressure=stress,
                        trigger=trigger,returnPath=[left,right],repeatPath=[c,d],
                        first=first_case,repeatFirst=second_case["first"]))
        ensure(chosen is not None,"missing carry")
        state,book=chosen
    triggers=sum(x["active"] for x in note["once"].values())
    ensure(steps==7424+(12000+200*triggers if arm==MAIN else 0),"audit count",steps)
    ensure(scores[arm]["continuous"]["steps"]==1200,"continuous horizon")
    for rule,grid in scores.items():
        for tag,r in grid.items():
            if rule!=ONCE and tag!="continuous":
                ensure(r["windows"]==10 and r["steps"]==1000,"incorrect paired sample")
    return scores,note,steps


def verify(data,lock):
    manifest=json.loads(lock.read_bytes())
    seal=signature(lock)
    ensure(manifest["worlds"]==list(SEEDS) and manifest["key"]==32759991
           and manifest["arms"]==list(PARENTS) and manifest["fixed"]==5003520,
           "wrong audit population")
    for name,value in manifest["files"].items():
        ensure(signature(HERE/name)==value,"altered audit source",name)
    totals,worlds={},[]
    pairs,once={q:Counter() for q in LEVELS},{q:Counter() for q in LEVELS}
    prefixes,differences,flips=Counter(),{},[]
    physical=0
    allocation=Random(32759991)
    with gzip.open(data,"rt",encoding="utf8") as reader:
        for seed in SEEDS:
            row=json.loads(next(reader))
            ensure(row["seed"]==seed and row["key"]==allocation.getrandbits(64)
                   and row["lock"]==seal and set(row["history"])==set(PARENTS),
                   "incorrect subject",seed)
            ensure(all(row["history"][p]["training"]==row["history"][MAIN]["training"]
                       for p in PARENTS),"unmatched prefix")
            compact={}
            for arm in PARENTS:
                scores,note,steps=reconstruct(seed,arm,row["history"][arm])
                physical+=steps
                for control,grid in scores.items():
                    compact[control]={}
                    for tag,stats in grid.items():
                        record=totals.setdefault(control,{}).setdefault(tag,Counter())
                        record.update(stats)
                        compact[control][tag]={name:stats[name] for name in
                                               (("S",) if control==ONCE else ("S","C","D"))}
                if arm==MAIN:
                    prefixes.update(note["prefix"])
                    flips.extend(note["flips"])
                    for level in LEVELS:
                        pairs[level].update(note["pairs"][level])
                        once[level].update(note["once"][level])
                        once[level]["worlds"]+=int(note["once"][level]["active"]>0)
                        once[level]["flipWorlds"]+=int(note["once"][level]["flips"]>0)
                    for label,z in note["discrepancies"].items():
                        differences.setdefault(label,Counter()).update(z)
            worlds.append(dict(seed=seed,scores=compact))
        ensure(next(reader,None) is None, "trailing data")
    extra=sum(v["active"] for v in once.values())*200
    ensure(extra<=480000 and physical==5003520+extra,"unexpected number of decisions")
    return dict(lock=seal, archive=signature(data), study=manifest["study"], fixed=5003520,
                physical=physical, extra=extra, subjectCount=len(worlds), byWorld=worlds,
                totals=totals, ambiguous=pairs, oneStep=once, flipped=flips,
                reveal=prefixes, interventions=differences, **compare(worlds))


if __name__=="__main__":
    args=ArgumentParser(description=__doc__)
    args.add_argument("--archive", type=Path, default=HERE/"audit227.jsonl.gz")
    flags=args.parse_args()
    result=verify(flags.archive,HERE/"audit227_lock.json")
    ensure(json.loads((HERE/"audit227.json").read_bytes())==result,"replayed values differ")
    print("Matched",result["physical"],"decisions and all",sum(result["family"].values()),"contrasts")
