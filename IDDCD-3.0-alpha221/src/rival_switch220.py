"""Paired post-discovery test. Only the evaluator manipulates hidden outages."""
from dataclasses import replace
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
import pickle
from random import Random
from statistics import fmean
from struct import pack
import sys

from bench217 import static_checks, check_cost
from prev212 import Habitat212, SITES212
from rival_study220 import policy, require, run, serialize
from scenes217 import World217


HERE = Path(__file__).resolve().parent
LOCKED = {
    "rival_switch_plan220.md": "0960043010aa9570ba2a270935fbf1895fc9907bccad218da0fceeec02a8ca6c",
    "rival220.py": "ad360c5d5d0033fa4037505f972db66cef462722e21a246a83f0dee2056292fc",
    "rival_study220.py": "f3d50f5300dec46ba789f35657bd92e0e4722c853ed2b082bfa8001be55e2b49",
}
SEEDS = tuple(range(2208400,2208464))
NATURAL = ("patch", "burst")
CONTROL = {"sync5": (20,False), "spread5": (20,True),
           "sync20": (80,False), "spread20": (80,True)}
CASES = NATURAL + tuple(CONTROL)
ARMS = ("rival220", "no_pause")
WARM, SHOCK, RECOVER = 160, 1280, 96
N = WARM + SHOCK + RECOVER
BOOT, RNG, FAMILY = 50_000, 2208499, 18
ALL = frozenset(SITES212)
EMPTY = frozenset()


def verify_sources():
    for name,digest in LOCKED.items():
        require(sha256((HERE/name).read_bytes()).hexdigest() == digest,
                "pre-study record or competitor changed",name)


def tapes(seed):
    gen = Random("fixed-pause220/" + str(seed))
    offset = gen.randrange(80)
    sites = gen.sample(SITES212,len(SITES212))
    trial = {}
    require(len(ALL)==20)
    for name,(period,stagger) in CONTROL.items():
        duration = period//4
        cycle = tuple(frozenset(site for i,site in enumerate(sites)
                                if (t+offset-i*stagger*(period//20))%period < duration)
                      for t in range(period))
        require(SHOCK%period==0 and all(sum(s in mask for mask in cycle)==duration
                                     for s in sites), "site margins")
        require(all(len(mask)==5 for mask in cycle) if stagger
                else all(mask==EMPTY or mask==ALL for mask in cycle),"synchronicity")
        for s in sites:
            # Exactly one rising and one falling edge on the circular clock.
            require(sum((s in cycle[t])!=(s in cycle[t-1]) for t in range(period))==2,
                    "wrong duration")
        trial[name] = (EMPTY,)*WARM + cycle*(SHOCK//period) + (EMPTY,)*RECOVER
        require(len(trial[name])==N and duration*(SHOCK//period)==320)
    return trial


def tape_digest(mask):
    return sha256(b"".join(bytes(s in x for s in SITES212) for x in mask)).hexdigest()


def condition(seed, name, arm, schedule):
    """A single run. The controller receives neither the tape nor its time."""
    a = policy(arm)
    natural = name in NATURAL
    first,stop = (0,N) if natural else (WARM,WARM+SHOCK)
    if natural:
        require(schedule is None)
        world = World217(seed,name)
    else:
        require(name in CONTROL and len(schedule)==N)
        world = Habitat212(seed,"stress")
    background = sha256()
    actions = bytearray()
    active_high = high = longest = denied = hits = 0
    cumulative = post_loss = 0.
    post_high = 0
    warm_digest = None
    for t in range(N):
        o,d,rates,prior = world.public,world.gaps,world.rates,a.provisional
        # Audit only. Include the whole exogenous draw and rule/edge tables.
        # Never pass these fingerprints, event calendars or hidden tables to a policy.
        background.update(pack("<26d",*rates,*world.draw))
        background.update(pickle.dumps((world.law,world.edges),protocol=5))
        if t == WARM:
            warm_digest = sha256(actions).hexdigest()
        act = a.decide(o,d)
        static_checks(a,a.last,act,o,prior)
        require(0<=a.last["tokens"]<=256 and a.queries==a.queries215==0 and not a.refs)
        actions.append(act)
        if not natural and act in (4,5) and o.site in schedule[t]:
            world.public = replace(o,ready=False)
        r = world.step(act,a.last["tokens"])
        gap,critical = check_cost(o,d,rates,act,a.last["tokens"],r)
        a.receive(r)
        if not natural and o.site in schedule[t]:
            require(not any(r.intake),"blocked service succeeded")
        if first <= t < stop:
            cumulative += gap
            high += critical
            active_high = active_high+1 if critical else 0
            longest = max(longest,active_high)
            denied += int(a.last["kind"]=="trial" and not any(r.intake))
            hits += int(any(r.intake))
        elif t>=stop:
            post_loss += gap
            post_high += critical
    require(a.encoded == a.models.n and a.t == world.t == N)
    rec = dict(D=cumulative/(stop-first), S=high/(stop-first), L=longest, high=high,
               failed=denied, hits=hits, actions=sha256(actions).hexdigest(),
               tokens=a.tokens, calls=a.calls, background=background.hexdigest(),
               prefix=warm_digest)
    if not natural:
        rec.update(post_D=post_loss/RECOVER,post_S=post_high/RECOVER)
    return rec


def world(seed):
    timelines = tapes(seed)
    result = dict(seed=seed,
                  tapes={key:tape_digest(val) for key,val in timelines.items()},
                  records={name:{arm:condition(seed,name,arm,timelines.get(name))
                                 for arm in ARMS} for name in CASES})
    validate(result)
    return result


def validate(row):
    seed,records = row["seed"],row["records"]
    require(row["tapes"]=={k:tape_digest(v) for k,v in tapes(seed).items()})
    require(set(records)==set(CASES) and all(set(records[k])==set(ARMS) for k in CASES))
    fingerprints = set()
    for case,state in records.items():
        n = N if case in NATURAL else SHOCK
        for r in state.values():
            require(0<=r["D"]<=1 and 0<=r["L"]<=r["high"]<=n and r["S"]==r["high"]/n
                    and 0<=2*r["failed"]+r["hits"]<=n and 0<=r["tokens"]<=256*N and
                    0<=r["calls"]<=N,"record")
            if case in CONTROL:
                require(0<=r["post_D"]<=1 and 0<=r["post_S"]<=1)
            for key in ("actions","background","prefix"):
                require(len(bytes.fromhex(r[key]))==32,"digest")
            fingerprints.add(r["background"])
    require(len(fingerprints)==1,"unpaired exogenous draws, service or transition laws")
    for arm in ARMS:
        require(len({records[c][arm]["prefix"] for c in CONTROL})==1,
                "different pre-period actions")


def criteria():
    return dict(locked=LOCKED, seeds=list(SEEDS), cases=list(CASES), arms=list(ARMS),
                warm=WARM, shock=SHOCK, recovery=RECOVER, bootstrap=BOOT, rng=RNG,
                family=FAMILY, paired="seed", steps=N, per_site=320,
                actions=N*len(CASES)*len(ARMS)*len(SEEDS))


def differences(records):
    d = {name:{key:v[ARMS[0]][key]-v[ARMS[1]][key] for key in ("D","S")}
         for name,v in records.items()}
    for length in ("5","20"):
        d["spread_minus_sync"+length] = {k:d["spread"+length][k]-d["sync"+length][k]
                                          for k in ("D","S")}
    d["interaction"] = {k:d["spread_minus_sync20"][k]-d["spread_minus_sync5"][k]
                        for k in ("D","S")}
    return d


def summary(rows):
    require([x["seed"] for x in rows]==list(SEEDS),"seed/follow-up mismatch")
    for row in rows:
        validate(row)
    deltas = [differences(row["records"]) for row in rows]
    require(len(deltas[0])*2==FAMILY)
    gen = Random(RNG)
    samples = [gen.choices(range(len(SEEDS)), k=len(SEEDS)) for _ in range(BOOT)]
    tail = BOOT//(40*FAMILY)
    comparisons = {}
    for label in deltas[0]:
        results = comparisons[label] = {}
        for field in ("D","S"):
            values = [r[label][field] for r in deltas]
            dist = sorted(fsum(values[i] for i in ix)/len(SEEDS) for ix in samples)
            results[field] = dict(mean=fmean(values), interval=[dist[tail],dist[-1-tail]],
                                  lower=sum(x<0 for x in values), higher=sum(x>0 for x in values))
    averages = {}
    for name in CASES:
        fields = ("D","S","L","hits","failed") + (("post_D","post_S") if name in CONTROL else ())
        averages[name] = {a:{k:fmean(row["records"][name][a][k] for row in rows) for k in fields}
                          for a in ARMS}
    reversal = {k: comparisons["patch"][k]["interval"][1]<0
                and comparisons["burst"][k]["interval"][0]>0 for k in ("D","S")}
    return dict(average=averages, contrasts=comparisons, reversal=reversal,
                complete=all(reversal.values()))


def study():
    verify_sources()
    rows = []
    for seed in SEEDS:
        rows.append(world(seed))
        print("rival switch",seed,file=sys.stderr,flush=True)
    return dict(design=criteria(), rows=rows, results=summary(rows))


def check(packet):
    verify_sources()
    require(packet["design"]==criteria() and packet["results"]==summary(packet["rows"]),
            "reconstruction failed")


def smoke():
    verify_sources()
    seed = 2208390
    x = world(seed)
    for case in NATURAL:
        for arm in ARMS:
            result = x["records"][case][arm]
            ref = run(policy(arm),seed,case,N)
            require(all(v==result[k] for k,v in ref.items()), "natural changed")
    print("Smoke test passed")


if __name__=="__main__":
    if sys.argv[1:]==["--study"]:
        print(serialize(study()))
    elif sys.argv[1:]==["--check"]:
        table = json.loads((HERE/"rival_switch220.json").read_bytes())
        check(table)
        print(serialize(table["results"]["contrasts"]))
    elif sys.argv[1:]==["--smoke"]:
        smoke()
    else:
        raise SystemExit("Use --study, --check or --smoke")
