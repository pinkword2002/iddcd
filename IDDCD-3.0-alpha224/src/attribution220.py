"""Post-discovery, new-seed mechanism audit. Never alter a frozen subject.

Run without arguments in this source directory. --ledger replays every physical
outcome and recomputes the paired intervals by an independent weighting method.
Only Python's standard library and the local, frozen IDDCD sources are used.
"""
from argparse import ArgumentParser
from collections import Counter, deque
import json
from math import fsum, isclose
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

import audit220 as audit
from audit217 import Budget, require
from data219 import HERE, digest, load_rows, save_json, save_rows
from mind220 import DEFAULT, Individual220
from prev212 import Habitat212

LOCK = "0171227fd57c044c79b9a95d3f99bd326a375b7f8aa58fc85a4a1f7b77441975"
PLAN = "4f920274303ca30f130da5891b5ee911f6e6ed52da73643bf38bb6fe79f95c50"
SEEDS = range(2207000,2207064)
CASES = ("restored","swapped")
ARMS = ("adaptive220","unprotected220","oldreturn220","oldmap220")
KEYS = ("D","S","U","T","N")
MARGINS = {k:audit.LIMITS[k] for k in KEYS}
REPS, DRAW = 50_000, 2207999
RAW = "attribution220.jsonl.gz"
REPORT = "attribution220.json"


def check_lock():
    audit.check_sources()
    lock = HERE/"frozen220.json"
    require(digest(lock)==LOCK and digest(HERE/"attribution_plan220.md")==PLAN,
            "plan or build has changed")
    files = json.loads(lock.read_bytes())["files"]
    verified = audit.sources()
    require(all(files[k]==v for k,v in verified.items()) and
            DEFAULT==(1.5,1.,.35,.50,.50,.8,4,10,16) and audit.STEPS==1920 and
            MARGINS==dict(D=.005,S=.01,U=0.,T=0.,N=.01), "unfrozen program")
    return dict(plan=PLAN,study=LOCK,script=digest(HERE/"attribution220.py"),
                seeds=list(SEEDS),cases=list(CASES),arms=list(ARMS),metrics=list(KEYS),
                bootstrap=REPS,draw=DRAW,steps=audit.STEPS,stream_offset=300)


def coin_stream(seed):
    require(seed in SEEDS or 2207800<=seed<2207900, "seed outside independent block")
    offset = -100 if 2207800<=seed<2207900 else 300
    return Random("IDDCD217/benefit/"+str(seed+offset))


class DisabledHistory(audit.PublicHistory):
    """The ablation computes urgency for recording, with no added bid premium."""
    def inspect(self,a,o,d,cmd,trial,n,known,holds):
        z = a._report220
        require(z["start"]==n and z["age"]==self.age and z["alias"] is None and
                z["anchor"]==tuple(j for j in range(5) if d[j]==max(d)),
                "wrong priority trace",n)
        if z["screen"]:
            self.screens += 1
            require(not z["enabled"] and not z["changed"] and z["ordinary"]==z["preferred"]
                    and z["ordinary"][1]==0. and z["priority"]==z["neutral"],
                    "disabled premium entered decision",n)
            self.verify_index(a,o,n,known,z,holds)
        if o.site in known and not o.ready:
            self.cooldown = max(self.cooldown,n-known[o.site][1])
        if not trial and cmd in (4,5) and o.site in self.failures:
            self.expected = a.return220.latest
            require(self.expected and self.expected[:2]==(o.site,n),
                    "missing pre-press prediction",n)
        require(self.expected==a.return220.latest,"changed pre-press prediction",n)


class Watch(audit.Watch):
    """Use the same accounting methods as the independent 220 challenge."""
    def __init__(self,arm,seed):
        self.arm = "adaptive219"  # inherited assignment and commitment contract
        self.budget = Budget()
        self.checks, self.service, self.recent = deque(maxlen=32),deque(maxlen=18),deque(maxlen=12)
        self.waiting, self.cross, self.known = {},{},{}
        self.draw = coin_stream(seed)
        self.last_cross = -6
        self.miss = self.pending = None
        self.history = DisabledHistory() if arm=="unprotected220" else audit.PublicHistory()


def trial(seed,case,arm):
    require(arm in ARMS and case in CASES, "bad cell")
    a = Individual220(714,mode=arm)
    a.benefit.coins = coin_stream(seed)
    book = Watch(arm,seed)
    w = Habitat212(seed,"pristine")
    initial = w.law
    steps = []
    with patch.object(Habitat212,"__getattribute__",audit.NoWorld.read), audit.record_calls() as calls:
        audit.NoWorld.test(w)

        def advance(length,shock=audit.CLEAR):
            for _ in range(length):
                frame,_ = book.observe(a,w,shock,calls,False)
                steps.append(frame)

        advance(audit.WARM)
        for u,v in audit.pairs(seed):
            advance(audit.DOWN,audit.affected(initial,u,v))
            if case=="swapped":
                w.law = audit.swap(initial,u,v)
            advance(audit.OPEN)
            w.law = initial
            advance(audit.COOL)
        advance(audit.END)
    require(a.arm==arm and a.params220==DEFAULT and a.t==audit.STEPS and
            a._recover()==(arm!="oldreturn220") and not a.return220.rechecked,
            "policy or map intervention changed", seed,case,arm)
    return dict(seed=seed,case=case,arm=arm,budget=book.finish(a),ledger=[x.code for x in steps],
                **audit.outcomes(seed,steps,[]))


def check_row(row):
    c = row["budget"]
    require(len(row["ledger"])==audit.STEPS and len(row["windows"])==audit.BLOCKS and
            all(type(x) is int and 0<=x<32768 for x in row["ledger"]) and
            sum(c.get(r,0) for r in ("normal","direct","familiar"))==audit.STEPS and
            c.get("peak_checks",0)<=4 and c["peak_reads"]<=10 and c["peak_paid"]<=2,
            "incomplete physical history")
    z = row["scores"]
    require(0<=z["D"]<=1. and 0<=z["S"]<=1. and 0<=z["U"]<=1. and
            0<=z["T"]<=audit.OPEN and 0<=z["N"]<=1. and all(
                z[k]==fmean(x[k] for x in row["windows"]) for k in ("U","T","N")),
            "impossible score")
    require([(x["u"],x["v"]) for x in row["windows"]]==audit.pairs(row["seed"]),
            "shifted pressure calendar")


def validate(rows):
    order = [(s,c,m) for s in SEEDS for c in CASES for m in ARMS]
    require([(r["seed"],r["case"],r["arm"]) for r in rows]==order,
            "missing or unordered trajectories")
    lookup = dict(zip(order,rows,strict=True))
    for row in rows:
        check_row(row)
    for seed in SEEDS:
        for case in CASES:
            left,right = (lookup[seed,case,arm] for arm in ("adaptive220","oldmap220"))
            require(dict(left,arm="oldmap220")==right, "map negative control failed", seed,case)
        for arm in ARMS:
            left,right = (lookup[seed,case,arm] for case in CASES)
            i = audit.WARM+audit.DOWN
            require(left["ledger"][:i]==right["ledger"][:i] and
                    left["windows"][0]["initial"]==right["windows"][0]["initial"],
                    "pre-intervention histories differ",seed,arm)
    return lookup


def delta(x,y,k):
    if k in ("T","S"):
        den = audit.BLOCKS if k=="T" else audit.STEPS
        return round((x[k]-y[k])*den)/den
    return x[k]-y[k]


def distribution(data,draws,tests,margin=None):
    n = len(data)
    idx = int(.025*len(draws)/tests)
    require(idx>0,"too few resamples")
    samples = sorted(fsum(map(data.__getitem__,s))/n for s in draws)
    lo,hi = samples[idx],samples[-idx-1]
    result = dict(mean=fmean(data),lo=lo,hi=hi,lower=sum(x<0. for x in data),
                  higher=sum(x>0. for x in data),equal=data.count(0.),
                  sign="loss" if lo>0. else "gain" if hi<0. else "open")
    if margin is not None:
        result.update(margin=margin,passed=hi<0. if margin==0. else hi<=margin)
    return result


def summarize(rows):
    index = validate(rows)
    n = len(SEEDS)
    rng = Random(DRAW)
    draws = [bytes(rng.randrange(n) for _ in range(n)) for _ in range(REPS)]
    means = {c:{m:audit.describe([index[s,c,m] for s in SEEDS]) for m in ARMS} for c in CASES}
    primary,secondary = {},{c:{} for c in CASES}
    for m in ARMS[1:]:
        primary[m] = {}
        for c in CASES:
            secondary[c][m] = {}
        for key in KEYS:
            dz = []
            for c in CASES:
                x = [delta(index[s,c,ARMS[0]]["scores"],index[s,c,m]["scores"],key)
                     for s in SEEDS]
                secondary[c][m][key] = distribution(x,draws,30,MARGINS[key])
                dz.append(x)
            pair = [y-x for x,y in zip(*dz,strict=True)]
            primary[m][key] = distribution(pair,draws,15)
    decisions = Counter(q["sign"] for group in primary.values() for q in group.values())
    return dict(means=means,interaction=primary,contrasts=secondary,signs=dict(decisions),
                worlds=len(rows),actions=len(rows)*audit.STEPS,
                negative_control=len(SEEDS)*len(CASES))


def reconstruct(row,inputs):
    """Build physical transitions from integer-indexed maps and paid commands."""
    init,ticks = inputs
    frames,_,peak,used = audit.replay(init,ticks,row["ledger"],0,row["case"]=="swapped")
    bill = row["budget"]
    require(peak==[bill.get(k,0) for k in ("peak_paid","peak_reads","peak_checks")] and
            used==[bill.get(k,0) for k in ("paid","reads","checks")] and
            bill["tokens"]==sum((q>>3)&511 for q in row["ledger"]),
            "trajectory costs differ")
    computed = audit.outcomes(row["seed"],frames,[])
    require(computed=={k:row[k] for k in computed}, "physical receipt mismatch")
    return frames


def direct_scores(frames,seed):
    """Different summation and indexing from audit.outcomes, using actual receipts."""
    rows = [x.gaps for x in frames]
    n = len(rows)
    amount = sum(sum(col) for col in zip(*rows,strict=True))
    high = sum(any(q>=.75 for q in row) for row in rows)
    focus,remainder,wait = 0.,0.,0
    for b,(u,_) in enumerate(audit.pairs(seed)):
        i = 216+80*b
        path = frames[i:i+32]
        service = [j for j,x in enumerate(path) if x.need==u]
        wait += min(service,default=32)
        focus += sum(x.gaps[u] for x in path)
        remainder += sum(sum(x.gaps)-x.gaps[u] for x in path)
    return dict(D=amount/(5*n),S=high/n,U=focus/640,T=wait/20,N=remainder/2560)


def reweight(output,alt):
    """Second route to all 45 means and endpoints. Use integer multiplicities."""
    count = len(SEEDS)
    r = Random(DRAW)
    weights = []
    for _ in range(REPS):
        w = bytearray(count)
        for i in range(count):
            w[r.randint(1,count)-1] += 1
        weights.append(w)
    errors = []

    def check(values,reported,family):
        resampled = sorted(sum(map(float.__mul__,values,w))/count for w in weights)
        cutoff = REPS//(40*family)
        predicted = [sum(values)/count,resampled[cutoff],resampled[REPS-cutoff-1]]
        errors.extend(abs(v-reported[k]) for v,k in zip(predicted,("mean","lo","hi"),strict=True))

    for m in ARMS[1:]:
        for key in KEYS:
            for c in CASES:
                observed = [alt[s,c,ARMS[0]][key]-alt[s,c,m][key] for s in SEEDS]
                check(observed,output["contrasts"][c][m][key],30)
            # Subtract changes within strategy first, unlike the main estimator.
            def shift(seed,arm):
                return alt[seed,"swapped",arm][key]-alt[seed,"restored",arm][key]
            diffs = [shift(s,ARMS[0])-shift(s,m) for s in SEEDS]
            check(diffs,output["interaction"][m][key],15)
    require(len(errors)==135 and max(errors)<1.e-11, "intervals disagree",max(errors))
    return max(errors)


def verify_ledger(rows,output):
    data = validate(rows)
    values = {}
    for seed in SEEDS:
        inputs = audit.calendar(seed)
        for m in ARMS:
            pair = []
            for c in CASES:
                row = data[seed,c,m]
                series = reconstruct(row,inputs)
                direct = direct_scores(series,seed)
                require(all(isclose(v,row["scores"][k],abs_tol=1.e-11,rel_tol=0.)
                        for k,v in direct.items()), "independent scoring error",seed,c,m)
                values[seed,c,m] = direct
                pair.append(series)
            for x,y in zip(*pair,strict=True):
                if x!=y:
                    require(x.code==y.code and x.site==y.site and x.need>=0 and
                            y.need>=0 and x.need!=y.need, "covert foresight",seed,m)
                    break
    return reweight(output,values)


def run():
    for i,s in enumerate(SEEDS,1):
        for c in CASES:
            for m in ARMS:
                yield trial(s,c,m)
        if i%4==0:
            print("attribution220",i,"/",len(SEEDS),flush=True)


def verify(folder,mode):
    location = Path(folder)
    archive,path = location/RAW,location/REPORT
    config = check_lock()
    if mode=="run":
        rows = list(run())
        output = summarize(rows)
        require(config==check_lock(),"study changed during simulation")
        save_rows(archive,rows)
        save_json(path,dict(config=config,results=output,digest=digest(archive)))
        return output
    saved = json.loads(path.read_bytes())
    require(saved["config"]==config and saved["digest"]==digest(archive),
            "metadata or archive changed")
    rows = list(load_rows(archive))
    if mode=="sample":
        validate(rows)
        for record in rows[:len(CASES)*len(ARMS)]:
            require(record==trial(record["seed"],record["case"],record["arm"]),
                    "sample differs")
        return saved["results"]
    if mode=="check":
        for record,fresh in zip(rows,run(),strict=True):
            require(record==fresh,"full replication mismatch")
    if mode=="ledger":
        error = verify_ledger(rows,saved["results"])
        print("Independent maximum interval discrepancy",error,flush=True)
    output = summarize(rows)
    require(output==saved["results"] and config==check_lock(),"summaries differ")
    return output


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=HERE)
    grp = p.add_mutually_exclusive_group()
    for name in ("sample","quick","ledger","check"):
        grp.add_argument("--"+name,action="store_const",const=name,dest="mode")
    opt = p.parse_args()
    out = verify(opt.out,opt.mode or "run")
    print(out["worlds"],"worlds",out["actions"],"actions",out["signs"])

