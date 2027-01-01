"""Read-only Alpha 225 statistics audit. Python 3.12+, no project imports.

    python3 -BES cross225.py main
    python3 -BES cross225.py transfer
    python3 -BES cross225.py both --show

Each path's burdens are derived from commands, a rebuilt calendar and the cut.
The warning and the nomination gate use recorded pre-action evidence and
nomination counters. This does not re-run the controller or establish causality.
"""
import argparse
import gzip
import json
from base64 import b64decode
from collections import Counter
from functools import lru_cache
from hashlib import file_digest
from itertools import permutations
from math import fsum, isclose, sumprod
from pathlib import Path
from random import Random
from statistics import fmean
from struct import Struct

ROOT = Path(__file__).resolve().parent
LOCKS = {
    "trials225": "7591223e8576e3fe78e7543bb9674dc1f373850f1d5cbee8d4ccca40c6850487",
    "transfer225": "81747934c98d7cebc2638fafd2dec47ae8795b6c5ee7809aeba828e41daef0af",
}
FULL, BASE = "adaptive225", "adaptive224"
MAIN = (BASE, "native225", "local", "timer", "plain")
MECH = ("nohold225", "release225", "quieted225", "allhigh225", "no192_225", "norisk225", "sham225")
LONG = (BASE, "timer", "local", "nohold225", "no192_225")
CASES = ("pair", "cycle", "split", "relay")
GUARD = ("stable", "single12", "wide48")
SAMPLES = {
    "main":  (32520000, 128, 2240, CASES, (FULL, *MAIN, *MECH)),
    "guard": (32521000, 40, 3600, GUARD, (FULL, BASE, "timer", "nohold225")),
    "long":  (32522000, 40, 11200, CASES, (FULL, *LONG)),
}
LIMIT = dict(S=.010, C=.005, D=.005, L=25, Y=12)
PACKS = ("joint", "flat", "single", "sample", "positive", "first", "second", "blank")
ACTIONS = Struct("<HBI")
RATES = (.017, .013, .014, .012, .011)
COST = (0., .0013, .0013, .0013, .003, .003, .009)


def need(ok, *detail):
    if not ok:
        raise ValueError(detail)


def compare(expected, actual, path=""):
    """Compare only independently reconstructed fields of the named report."""
    if isinstance(expected, dict):
        need(isinstance(actual, dict) and expected.keys() <= actual.keys(), "fields", path)
        for k, v in expected.items():
            compare(v, actual[k], path+"."+k)
    elif isinstance(expected, (tuple, list)):
        need(isinstance(actual, list) and len(expected) == len(actual), "length", path)
        for i, v in enumerate(expected):
            compare(v, actual[i], path+"."+str(i))
    elif type(expected) is float:
        need(type(actual) in (int, float) and isclose(expected, actual, abs_tol=3e-12, rel_tol=0),
             "number", path, expected, actual)
    else:
        need(type(actual) == type(expected) and expected == actual, path, expected, actual)


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def assignments(transfer):
    if transfer:
        stream = Random("225/transfer/recipient")
        for i in range(128):
            draw = stream.getrandbits(64)
            for scene in ("cycle", "relay"):
                yield [32540000+i, scene, draw, 32520000+i]
    else:
        stream = Random("225/main-study/paired-streams")
        for name, (start, n, size, scenes, _) in SAMPLES.items():
            for i in range(n):
                draw = stream.getrandbits(64)
                for scene in ((scenes[i % 4],) if name == "long" else scenes):
                    yield [start+i, scene, draw, size, name]


def archives(folder, transfer):
    name = "transfer225" if transfer else "trials225"
    seal = LOCKS[name]
    need(digest(folder/(name+"_lock.json")) == seal, "protocol", name)
    with gzip.open(folder/(name+".jsonl.gz"), "rt", encoding="utf8") as data:
        for spec, raw in zip(assignments(transfer), data, strict=True):
            line = json.loads(raw)
            need(line["spec"] == spec and line["seal"] == seal, "trial identity", spec)
            yield spec, line["result"]


# Independent numeric reconstruction. A blocked site has service index -1.
def calendar(seed, base, ring, scene):
    regular = (base, -1)
    if scene in GUARD:
        center = Random(f"transfer220/district/{seed}").randrange(20)
        offsets = sorted(range(20), key=lambda j: (min(j, 20-j), j))
        closest = {}
        for j in offsets:
            s = ring[(j+center) % 20]
            closest.setdefault(base[s], s)
        width = dict(stable=0, single12=12, wide48=48)[scene]
        order = Random(f"transfer220/calendar/{seed}")
        pairs, rests = list(permutations(range(5), 2)), [24]*10 + [56]*10
        order.shuffle(pairs)
        order.shuffle(rests)
        out = [regular]*200
        for (a, b), rest in zip(pairs, rests, strict=True):
            off = [-1 if x in (a, b) else x for x in base]
            change = [a+b-x if x in (a, b) and (width == 48 or closest[x] == i) else x
                      for i, x in enumerate(base)]
            out.extend([(off, a)]*24 + [(change, -1)]*width + [regular]*(96-width+rest))
        return out+[regular]*200

    order = Random(f"audit221/order/{seed}")
    deck = list(range(5))
    order.shuffle(deck)
    blocks = [[deck[(a+d*j) % 5] for j in range(4)] for a in range(5) for d in range(1, 5)]
    order.shuffle(blocks)
    seq = [0]*10 + [1]*10
    Random(f"audit221/relay/{seed}").shuffle(seq)
    chooser = Random(f"audit221/split/{seed}")
    out = [regular]*192
    for (a,b,c,d), bit in zip(blocks, seq, strict=True):
        lead = [{a:b, c:d}.get(x, x) for x in base]
        off = [-1 if x in (a, c) else x for x in base]
        hide = [-1 if x in (b, d) else lead[i] for i, x in enumerate(base)]
        out.extend([(off, a)]*18 + [(hide, -1)]*12)
        back = {s for x in (b,d) for s in chooser.sample([i for i,t in enumerate(base) if t==x],2)}
        for h in range(2):
            stage = CASES[bit ^ h] if scene == "relay" else scene
            new = lead.copy()
            for s, x in enumerate(base):
                if x in (b,d):
                    to_a = s in back if stage == "split" else (x == b) == (stage == "pair")
                    new[s] = a if to_a else c
            out.extend([(new, -1)]*16)
        out.extend([regular]*34)
    return out+[regular]*128


def environment(seed, scene, n):
    road, rule, ext = [Random(f"{k}/pristine/{seed}") for k in ("map","rules","signals")]
    ring = list(range(20))
    road.shuffle(ring)
    edges = {}
    for i, s in enumerate(ring):
        ports = [ring[(i+1)%20], ring[i-1]]
        ports.append(road.choice([q for q in ring if q != s and q not in ports]))
        road.shuffle(ports)
        edges[s] = ports
    gaps = [rule.uniform(.11,.40) for _ in RATES]
    roles = list(range(5))*4
    rule.shuffle(roles)
    button = [rule.choice((4,5)) for _ in ring]
    rule.randrange(3)
    scenes = [CASES[(CASES.index(scene)+j)%4] for j in range(5)] if n==11200 else [scene]
    clock = []
    growth = RATES
    for label in scenes:
        for services, boost in calendar(seed, roles, ring, label):
            if clock and len(clock)%127 == 0:
                growth = [x*rule.uniform(.72,1.36) for x in RATES]
            z = [ext.random() for _ in range(21)]
            help_ = z[0] < .51 and z[13] < .84 and z[14] < .54
            drift = [v+.02 if i==boost else v for i,v in enumerate(growth)]
            clock.append((services, drift, .008*(z[15]<.18), .005*help_, .40+.17*z[16]))
    need(len(clock)==n, "length", seed, scene)
    return (ring[0], gaps), edges, button, clock


def simulate(encoded, state, env, start, end):
    raw = b64decode(encoded, validate=True)
    need(len(raw)==ACTIONS.size*(end-start), "path length")
    _, edges, button, clock = env
    s, previous = state
    gaps = previous.copy()
    streak = [0]*5
    S = C = L = Y = run = 0
    totals = []
    for t,(packed,flags,_) in enumerate(ACTIONS.iter_unpack(raw), start):
        cmd = packed & 7
        law, drift, wet, help_fee, volume = clock[t]
        k = law[s] if cmd==button[s] else -1
        fee = COST[cmd] + .000012*((packed>>3)&511)
        for i, cost in enumerate((fee,wet,0.,0.,help_fee)):
            x = gaps[i]+drift[i]+cost
            if k == i:
                x -= volume*(.7 if k==4 and not help_fee else 1.)
            gaps[i] = 0. if x<0 else 1. if x>1 else x
        if cmd in (1,2,3):
            s = edges[s][cmd-1]
        severe = max(gaps)>=.75
        if flags>>4 != severe+2*(k>=0):
            raise ValueError(("inconsistent receipt",t))
        totals.append(sum(gaps))
        if severe:
            S += 1
            C += 1. in gaps
            run += 1
            L = max(L,run)
            for j,x in enumerate(gaps):
                streak[j] = streak[j]+1 if x>=.75 else 0
            Y = max(Y,max(streak))
        elif run:
            run = 0
            streak = [0]*5
    return (s,gaps), dict(S=S, C=C, D=sum(totals)/(5*(end-start)), L=L, Y=Y)


def normalized(row, n):
    return dict(row,S=row["S"]/n,C=row["C"]/n)


def paths(spec, record):
    """Resolve trajectory sharing only for the same initial history AND command log."""
    receiver = len(spec)==4
    cut, n = (768,2240) if receiver else (1024,spec[3])
    env = environment(*spec[:2], n)
    pre = record["history"] if receiver else {"prefix":record["prefix"]}
    states = {x:simulate(x,env[0],env,0,cut)[0] for x in set(pre.values())}
    observed, cache = {}, {}
    for method, data in record["arms"].items():
        head = pre["joint" if method in ("open","stop") else method] if receiver else pre["prefix"]
        key = head, data["actions"]
        if key not in cache:
            cache[key] = simulate(key[1],states[head],env,cut,n)[1]
        observed[method] = cache[key]
        compare(normalized(cache[key],n-cut),data["metrics"],f"{spec}/{method}")
    return observed


@lru_cache(maxsize=3)
def weights(n, seed, repeats):
    """Bootstrap using frequencies of selected worlds, one row per replicate."""
    rng = Random(seed)
    out = []
    for _ in range(repeats):
        freq = bytearray(n)
        for _ in range(n):
            freq[rng.randrange(n)] += 1
        out.append(bytes(freq))
    return out


def interval(delta, unit, freq, family):
    ordered = sorted(sumprod(delta, r) for r in freq)
    # Inclusive percentile, with the lower and upper ranks obtained by symmetry.
    d = 40*family
    i, rem = divmod(len(ordered)-1,d)
    def edge(a,b):
        return ((d-rem)*a+rem*b)/(d*len(delta)*unit)
    return [edge(ordered[i],ordered[i+1]),edge(ordered[-1-i],ordered[-2-i])]


def contrast(worlds, coeff, nstep, seed, family, key="S", guard=False, repeats=50_000):
    """worlds maps a world (or donor) to its equally weighted scenes."""
    if not worlds:
        return None
    width = len(next(iter(worlds.values())))
    ids = sorted(worlds)
    need(width and all(len(worlds[i]) == width for i in ids), "unbalanced pairing")
    changes = []
    for i in ids:
        per_scene = [sum(w*arms[m][key] for m,w in coeff.items()) for arms in worlds[i]]
        changes.append(fmean(per_scene) if key=="D" else sum(per_scene))
    unit = width*nstep if key in ("S","C") else 1 if key=="D" else width
    n = len(ids)
    lo,hi = interval(changes,unit,weights(n,seed,repeats),family)
    limit = LIMIT[key] if guard else 0.
    worst,best = max(changes),min(changes)
    result = dict(n=n,family=family,mean=fmean(changes)/unit,interval=[lo,hi],
                  lower=sum(v<0 for v in changes),equal=changes.count(0),
                  higher=sum(v>0 for v in changes),margin=limit,strict=not guard,
                  passed=hi<=limit if guard else hi<limit,improved=hi<0,worse=lo>0,
                  max=worst/unit,min=best/unit,best_seed=ids[changes.index(best)],
                  worst_seed=ids[changes.index(worst)])
    if key=="S":
        result.update(over_point=sum(x*100>unit for x in changes),
                      below_point=sum(x*100 < -unit for x in changes))
    return result


def means(worlds, arm, n):
    paths = [normalized(row[arm],n) for block in worlds.values() for row in block]
    return {key:fmean(row[key] for row in paths) for key in LIMIT}


def main_report(source, donations, repeats=50_000):
    groups = {name:{} for name in (*SAMPLES,*GUARD)}
    for spec,record in source:
        world,scene,_,_,group = spec
        need(set(record["arms"])==set(SAMPLES[group][4]),"arms",spec)
        scores = paths(spec,record)
        groups[group].setdefault(world,[]).append(scores)
        if group=="guard":
            groups[scene][world] = [scores]
        elif group=="main" and scene=="pair":
            donations[world] = record["arms"][FULL]["donation"]

    estimates = {}
    for group,(_,_,total,_,arms) in SAMPLES.items():
        worlds = groups[group]
        count = sum(map(len, worlds.values()))
        estimates[group] = {m:dict(paths=count,post_steps=count*(total-1024),
                             metrics=means(worlds,m,total-1024)) for m in arms}

    def trial(name, ref, family, metric="S", guard=False):
        group = "guard" if name in GUARD else name
        n = SAMPLES[group][2]-1024
        stream = {"main":32529890, "guard":32529891, "long":32529892}[group]
        row = contrast(groups[name], {FULL:1,ref:-1}, n, stream, family, metric, guard, repeats)
        return dict(row,comparator=ref,group=group,metric=metric)

    primary = {c:trial("main",c,5) for c in MAIN}
    mechanism = {c:trial("main",c,7) for c in MECH}
    longterm = {c:trial("long",c,5) for c in LONG}
    protection = {f"{g}.{m}":trial(g,BASE,24,m,True)
                  for g in ("main",*GUARD,"long") for m in LIMIT if (g,m)!=("main","S")}
    unresolved = [k for k,v in protection.items() if not v["passed"]]
    base, native, long = [row["passed"] for row in
                          (primary[BASE],primary["native225"],longterm[BASE])]
    gate = dict(all_main=all(r["passed"] for r in primary.values()),against224=base,
                against_native=native,long224=long,guard_passed=24-len(unresolved),
                unresolved=unresolved,promotion_discussion=base and native and long and not unresolved)
    return dict(estimates=estimates,decision=gate,comparisons=dict(primary=primary,
                mechanism=mechanism,longterm=longterm,protection=protection))


def warning(evidence):
    states = set()
    eligible = []
    for ident, high, score, support in evidence:
        need(type(high) is bool and (ident,high) not in states and 0<=score<=1
             and 0<=support<=1.25/.06+1e-9, "evidence")
        states.add((ident,high))
        if support>=3:
            eligible.append(score)
    need(all((ident,not high) in states for ident,high in states), "missing stratum")
    return dict(exposed=len(states)//2,coverage=len(eligible),risk=max(eligible,default=None),
                flag=any(q>=.45 for q in eligible))


def recipient(spec, row, offers):
    """Recreate plan aliases from unscored packets and the 768-step warning."""
    donor = spec[-1]
    previous = offers.setdefault(donor,row["donor"])
    need(previous==row["donor"], "donor mismatch", donor)
    packets = {m:previous[m] for m in ("joint","flat","single","positive","blank")}
    joint = packets["joint"]
    rules = joint["rules"]
    sample = Random(f"225/random-pair/{donor}").sample(previous["all"]["rules"],len(rules))
    packets.update(first=dict(joint,links=[],rules=rules[:1]),
                   second=dict(joint,links=[],rules=rules[1:]),
                   sample=dict(joint,links=[],rules=sorted(sample)))
    link = bool(joint["links"])
    need(packets==row["packets"] and packets["flat"]==dict(joint,links=[])
         and len(rules)<=2 and (not link or (joint["links"]==[[0,1]] and len(rules)==2)),
         "packet mismatch",spec)
    alert = warning(row["evidence"])
    need(alert==row["warning"], "warning",spec)
    source = {m:m for m in ("open","stop")}
    source["alert"] = "stop" if alert["flag"] else "open"
    for m in PACKS:
        source[m] = next(x for x in PACKS if packets[m]==packets[x])
    names = set(source.values())
    need(row["aliases"]=={k:v for k,v in source.items() if k!=v}
         and set(row["arms"])==names and set(row["history"])==names-{"open","stop"}
         and row["history"]["joint"]==row["history"][source["flat"]], "alias",spec)
    observed = paths(spec,row)
    scores = {m:observed[v] for m,v in source.items()}
    changed = row["arms"]["joint"]["info"]["changed_pair"]
    need((changed and link) or
         (not changed and row["arms"]["joint"]["actions"]==row["arms"][source["flat"]]["actions"]),
         "relationship bypass",spec)
    return scores,link,changed,alert


def alert_summary(observations):
    """Tabulate losses per receiver situation. No independent-world claim for these."""
    def ratio(a,b):
        return a/b if b else None
    out = {}
    for name in ("all","rated","abstained"):
        rows = [(score,harm) for score,harm in observations
                if name=="all" or (name=="rated")== (score is not None)]
        flags = [(risk is not None and risk>=.45, harm) for risk,harm in rows]
        confusion = Counter(("t" if flag==harm else "f")+("p" if flag else "n")
                            for flag,harm in flags)
        tp,fp,tn,fn = [confusion[k] for k in ("tp","fp","tn","fn")]
        out[name] = dict(n=len(rows),base_rate=ratio(tp+fn,len(rows)),
                         warning=dict(tp=tp,fp=fp,tn=tn,fn=fn,precision=ratio(tp,tp+fp),
                                      recall=ratio(tp,tp+fn),false_alarm=ratio(fp,fp+tn)))
        if name=="rated":
            # Mann-Whitney via average ranks within tie groups.
            levels = Counter(rows)
            wins = positives = negatives = 0
            for risk in sorted(set(s for s,h in rows)):
                n0,n1 = levels[risk,False],levels[risk,True]
                wins += n1*(negatives+n0/2)
                positives += n1
                negatives += n0
            out[name]["auc"] = ratio(wins,positives*negatives)
    out["coverage"] = ratio(out["rated"]["n"],len(observations))
    return out


def transfer_report(source, offers, repeats=50_000):
    worlds, linked, counts, warnings = {},{},Counter(),[]
    comparators = ("flat","single","sample","positive","blank")
    changed = different = steps = 0
    for spec, row in source:
        donor = spec[-1]
        scores, link, nominations, alert = recipient(spec,row,offers)
        worlds.setdefault(donor,[]).append(scores)
        if link:
            linked.setdefault(donor,[]).append(scores)
        steps += 768*len(row["history"])+1472*len(row["arms"])
        changed += nominations
        different += scores["joint"]["S"] != scores["flat"]["S"]
        for m in comparators:
            counts[m] += row["packets"][m]!=row["packets"]["joint"]
        harm = 100*(scores["open"]["S"]-scores["stop"]["S"]) > 1472
        warnings.append((alert["risk"], harm))
    need(all(len(v)==2 for v in worlds.values()) and all(len(v)==2 for v in linked.values()),
         "paired recipient scenes")
    def test(coeff, subset=False, safety=False):
        r = contrast(linked if subset else worlds,coeff,1472,32540989+subset,
                     5 if safety else 8,repeats=repeats)
        return dict(r,coefficients=coeff) if r else None
    inherit = {}
    for m in comparators:
        valid = counts[m]>0 and (m!="flat" or changed>0)
        inherit["joint-"+m] = test({"joint":1,m:-1}) if valid else None
    for m in ("first","second"):
        inherit["joint-"+m] = test({"joint":1,m:-1},True)
    inherit["joint-interaction"] = test(dict(joint=1,first=-1,second=-1,blank=1),True)
    risk = {a+"-"+b:test({a:1,b:-1},safety=True)
            for a,b in (("joint","open"),("joint","stop"),("alert","open"),
                        ("alert","stop"),("stop","blank"))}
    arms = (*PACKS,"alert","open","stop")
    return dict(inheritance=inherit,protection=risk,warning=alert_summary(warnings),
                n_recipient_environments=len(warnings),logical=2240*11*len(warnings),steps=steps,
                means={m:means(worlds,m,1472) for m in arms},
                linked=dict(pairs=len(linked),recipients=2*len(linked)) if linked else {},
                pathways=dict(link=len(linked)*2,changed_pairs=changed,changed_S=different))


def run(folder, study, raw_only=False, show=False):
    donors = {}
    for receiver, name, report in ((False,"trials225","stats225"),(True,"transfer225","transfer_stats225")):
        if study!="both" and receiver!=(study=="transfer"):
            continue
        rows = archives(folder,receiver)
        data = transfer_report(rows,donors) if receiver else main_report(rows,donors)
        data.update(archive=digest(folder/(name+".jsonl.gz")),lock=LOCKS[name])
        families = ({"inheritance":data["inheritance"],"protection":data["protection"]}
                    if receiver else data["comparisons"])
        if receiver and study=="both":
            data["donors_archive"] = digest(folder/"trials225.jsonl.gz")
        if not raw_only:
            expected = json.loads((folder/(report+".json")).read_bytes())
            compare(data,expected,report)
            actual = expected if receiver else expected["comparisons"]
            for label, values in families.items():
                need(set(actual[label]) == set(values), "unregistered comparison",label)
        print(name, "recomputed" if raw_only else "matched",
              {k:sum(x is not None for x in v.values()) for k,v in families.items()},
              "of",sum(map(len,families.values())),"scheduled comparisons",flush=True)
        if show:
            print(json.dumps(data,indent=2,allow_nan=False))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("study",nargs="?",choices=("main","transfer","both"),default="both")
    cli.add_argument("--root",type=Path,default=ROOT)
    cli.add_argument("--show",action="store_true",help="also print independent estimates")
    cli.add_argument("--raw-only",action="store_true",help="recompute without the statistics JSON")
    args = cli.parse_args()
    run(args.root,args.study,args.raw_only,args.show)
