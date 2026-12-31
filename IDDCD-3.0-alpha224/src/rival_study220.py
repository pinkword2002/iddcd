"""Single-process selection, paired challenge and exact two-tick example."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from math import fsum
from pathlib import Path
from random import Random
from statistics import fmean
import sys

from bench217 import static_checks, check_cost
from rival219 import Rival219
from rival220 import Rival220
from scenes217 import SCENES, World217

DEVELOP = tuple(range(2208100, 2208116))
TEST = tuple(range(2208300, 2208332))
DEV_STEPS, TEST_STEPS = 896, 1536
OPTIONS = tuple(product((12, 24), (1.3, 1.75), (.45, .85)))
ARMS = ("rival220", "no_discount", "no_pause", "rival219")
N_BOOT, RNG = 20000, 2208990
FIELDS = ("D", "S", "L")
RESULTS = Path(__file__).with_name("rival_check220.json")


def require(x, *where):
    if not x:
        raise AssertionError(where)


def candidate(values):
    a = Rival220(714)
    a.PAUSE, a.LOCAL_WEIGHT, a.RETURN_COST = values
    return a


def policy(arm):
    if arm == "rival219":
        return Rival219(714)
    a = Rival220(714)
    if arm == "no_discount":
        a.RETURN_COST = 0.
    elif arm == "no_pause":
        a.PAUSE = 0
    else:
        require(arm == "rival220")
    return a


def run(a, seed, scene, n):
    w = World217(seed, scene)
    cmd = bytearray()
    high = longest = severe = hits = failures = 0
    gap = 0.
    for _ in range(n):
        o, d, rates, prior = w.public, w.gaps, w.rates, a.provisional
        act = a.decide(o, d)
        static_checks(a, a.last, act, o, prior)
        require(not a.queries and not a.queries215 and not a.refs and 0 <= a.last["tokens"] <= 256,
                "excess work")
        cmd.append(act)
        r = w.step(act, a.last["tokens"])
        loss, is_high = check_cost(o, d, rates, act, a.last["tokens"], r)
        closed = a.reg.closed
        a.receive(r)
        hit = any(r.intake)
        miss = a.last["kind"] == "trial" and not hit
        require(a.reg.closed - closed == int(hit or miss), "completion count")
        if miss:
            require(a.hold[r.site] == a.t + a.PAUSE, "pause")
        gap += loss
        severe += is_high
        hits += hit
        failures += miss
        high = high+1 if is_high else 0
        longest = max(longest, high)
    require(a.t == n and a.reg.closed == hits + failures and a.models.n == a.encoded,
            "accounting")
    return dict(D=gap/n, S=severe/n, L=longest, hits=hits, failed=failures,
                calls=a.calls, tokens=a.tokens, actions=sha256(cmd).hexdigest())


def score(row):
    return row["D"] + .25 * row["S"] + .05 * row["L"]/DEV_STEPS


def development():
    result = []
    for option in OPTIONS:
        part = [run(candidate(option), seed, scene, DEV_STEPS)
                for seed, scene in product(DEVELOP, SCENES)]
        row = {k: fmean(x[k] for x in part) for k in FIELDS}
        summary = dict(params=list(option), **row, score=score(row),
                       digest=sha256("".join(x["actions"] for x in part).encode()).hexdigest())
        print(option, row, score(row), file=sys.stderr, flush=True)
        result.append(summary)
    return result


def serialize(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)


if __name__ == "__main__" and sys.argv[1:] == ["--develop"]:
    print(serialize(development()))
    raise SystemExit


def two_tick(q):
    """Current station newly restored with probability q. C pays all charges.

    Need A is severe, need B can be served after one move. Report mean loss
    differences for retrying A now minus leaving to serve B over two ticks.
    """
    require(0 <= q <= 1, "probability")
    fee, move, amount = F(3, 1000), F(13, 10000), F(2, 5)
    severe = F(3, 4)
    def evaluate(recovered, retry):
        a, b, c = F(4, 5), F(1, 2), F(1, 10)
        burden = 0
        losses = F(0)
        for tick in range(2):
            if retry:
                if not tick:
                    c += fee
                    if recovered:
                        a -= amount
                elif not recovered:
                    c += fee
            elif not tick:
                c += move
            else:
                c += fee
                b -= amount
            losses += a + b + c
            burden += int(max(a, b, c) >= severe)
        return losses/10, F(burden, 2)
    d = s = F(0)
    for state, p in [(False, 1-q), (True, q)]:
        dr, sr = evaluate(state, True)
        db, sb = evaluate(state, False)
        d += p*(dr-db)
        s += p*(sr-sb)
    require(d == (F(4034, 10000)-q*F(803, 1000))/10 and s == -q, "two ticks")
    return {"D": float(d), "S": float(s)}


def examples():
    return {str(q):two_tick(q) for q in (F(0), F(3, 10), F(4, 5), F(1))}


def selected(rows):
    require([r["params"] for r in rows] == [list(p) for p in OPTIONS] and
            all(score(r) == r["score"] for r in rows), "selection input")
    choice = min(rows, key=score)["params"]
    require(choice == [Rival220.PAUSE, Rival220.LOCAL_WEIGHT, Rival220.RETURN_COST],
            "wrong frozen parameters", choice)
    return choice


def arms():
    # No need to compute and test an exact duplicate under a second name.
    if Rival220.PAUSE == Rival219.PAUSE and Rival220.LOCAL_WEIGHT == Rival219.LOCAL_WEIGHT:
        return ARMS[:-1]
    return ARMS


def protocol():
    return dict(development=list(DEVELOP), validation=list(TEST), scenes=list(SCENES),
                dev_steps=DEV_STEPS, test_steps=TEST_STEPS, arms=list(arms()),
                parameters=["pause", "local_weight", "return_cost"],
                score="D + 0.25*S + 0.05*L/n", half_life=Rival220.HALF_LIFE,
                actions_development=len(DEVELOP)*DEV_STEPS*len(SCENES)*len(OPTIONS),
                actions_validation=len(TEST)*TEST_STEPS*len(SCENES)*len(arms()),
                rng=RNG, bootstrap=N_BOOT, family=len(FIELDS)*(len(arms())-1),
                units="paired seed with five scenes", difference="rival220 minus comparator")


def summary(rows):
    require([(row["seed"],row["scene"]) for row in rows] == list(product(TEST, SCENES)),
            "unexpected population")
    by_seed = defaultdict(list)
    for row in rows:
        batch = row["results"]
        require(set(batch) == set(arms()), "wrong alternatives")
        for item in batch.values():
            require(len(bytes.fromhex(item["actions"])) == 32 and 0 <= item["D"] <= 1.
                    and 0 <= item["S"] <= 1. and 0 <= item["L"] <= round(item["S"]*TEST_STEPS)
                    and 0 <= item["hits"]+2*item["failed"] <= TEST_STEPS and
                    0 <= item["calls"] <= TEST_STEPS and 0 <= item["tokens"] <= 256*TEST_STEPS,
                    "invalid record")
        by_seed[row["seed"]].append(batch)
    sample = Random(RNG)
    indices = [sample.choices(range(len(TEST)),k=len(TEST)) for _ in range(N_BOOT)]
    tail = N_BOOT//(40*(len(arms())-1)*len(FIELDS))
    out = {"table":{}, "paired":{}}
    for arm in arms():
        out["table"][arm] = {k:fmean(row["results"][arm][k] for row in rows)
                              for k in (*FIELDS, "hits", "failed", "tokens", "calls")}
        if arm == "rival220":
            continue
        pair = {}
        for field in FIELDS:
            diffs = [fmean(item["rival220"][field] - item[arm][field]
                           for item in by_seed[seed]) for seed in TEST]
            resampled = sorted(fsum(diffs[i] for i in ix)/len(TEST) for ix in indices)
            pair[field] = dict(mean=fmean(diffs), interval=[resampled[tail],resampled[-1-tail]],
                               lower=sum(x<0 for x in diffs), higher=sum(x>0 for x in diffs),
                               tied=sum(x==0 for x in diffs))
        out["paired"][arm] = pair
    for arm, contrast in out["paired"].items():
        delta = [(r["results"]["rival220"]["D"]-r["results"][arm]["D"],
                  r["results"]["rival220"]["S"]-r["results"][arm]["S"]) for r in rows]
        contrast["worlds"] = dict(n=len(delta),
            mean_better_severe_worse=sum(d<-.01 and s>.01 for d,s in delta),
            mean_worse_severe_better=sum(d>.01 and s<-.01 for d,s in delta))
    return out


def study(dev):
    chosen = selected(dev)
    rows = []
    for seed,scene in product(TEST, SCENES):
        data = {arm:run(policy(arm),seed,scene,TEST_STEPS) for arm in arms()}
        rows.append(dict(seed=seed, scene=scene, results=data))
        if scene == SCENES[-1]:
            print("rival", seed, file=sys.stderr, flush=True)
    return dict(protocol=protocol(), exact=examples(), development=dev, chosen=chosen,
                rows=rows, summary=summary(rows))


def check(packet):
    require(packet["protocol"] == protocol() and not set(TEST).intersection(DEVELOP),
            "protocol")
    require(packet["exact"] == examples(), "counterexample")
    require(packet["chosen"] == selected(packet["development"]), "tuning")
    require(packet["summary"] == summary(packet["rows"]), "statistics")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--check"]:
        report = json.loads(RESULTS.read_text())
        check(report)
        print(serialize(report["summary"]))
    elif args == ["--study"]:
        print(serialize(study(development())))
    elif len(args)==2 and args[0] == "--continue":
        print(serialize(study(json.loads(Path(args[1]).read_text()))))
    else:
        raise SystemExit("Use --study, --check, --develop or --continue <dev.json>")
