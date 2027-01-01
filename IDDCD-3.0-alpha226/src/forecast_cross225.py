"""Independent numerical reader for the Alpha 225 forecast study.

Uses only the two public result files and the standard library. Reconstructs
outcomes from stored severe-need flags, not the simulator or its stats code.
No claims about the physical origin of those flags, omitted earlier ballots,
or inaccessible internal pre-draw states. Bootstrap units are worlds.
"""
import argparse
import base64
from collections import Counter, deque
from fractions import Fraction as Q
import gzip
from hashlib import sha256
import json
from math import exp, fsum, isfinite, sqrt
from pathlib import Path
from random import Random
from struct import Struct

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "forecast225.jsonl.gz"
REFERENCE = ROOT / "forecast_stats225.json"
OUTPUT = ROOT / "forecast_cross225.json"
LOCK = "2b6e5ff8da286dc575c619e7ea266a3bd3e35b344c9f189c7e8daa01c4adeeb3"
REPS, BOOT, EPS = 50_000, 32530713, 2.e-12
FORECAST = ("mse192-mse0","mse192-mse12","mse192-mse48","mseMerged-mseRaw")
POLICY = ("learn-base","long-equal","long-medium")
WIRE = Struct("<HBI")


def must(condition, *where):
    if not condition:
        raise ValueError(where)


def same(actual, expected, *where):
    must(isfinite(actual) and isfinite(expected) and abs(actual - float(expected)) <= EPS,
         *where, actual, float(expected))


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def no_duplicates(items):
    obj = dict(items)
    must(len(items)==len(obj), "duplicate field")
    return obj


def mean(xs):
    return sum(xs,Q(0)) / len(xs)


def equal_weight(records):
    keys = records[0].keys()
    must(all(x.keys()==keys for x in records), "inconsistent units")
    return {k:mean([x[k] for x in records]) for k in keys}


def path(blob, size, past=()):
    raw = base64.b64decode(blob,validate=True)
    must(len(raw)==WIRE.size*size, "trajectory length")
    rows = list(WIRE.iter_unpack(raw))
    quota = [deque() for _ in range(3)]
    last = -100
    for t,(bill,flags,hidden) in enumerate(list(past[-31:])+rows):
        cmd,event = bill%8, flags%8
        look, start = bill//4096%8, bill//32768
        must(cmd<=6 and flags<64 and event<=4 and hidden<2**20 and
             look==(event==3) and start==(event==4) and
             (not start or cmd in (1,2,3)) and (flags&8==0 or event in (2,4)), "wire",t)
        if event in (2,4):
            must(t-last>=6, "overlapping checks")
            last = t
        for q,used,limit in zip(quota,(cmd==6,look,start),(2,10,4),strict=True):
            if used:
                q.append(t)
                while q[0] <= t-32:
                    q.popleft()
                must(len(q)<=limit,"budget")
    return rows


def severe(rows):
    return sum((flags//16)%2 for _,flags,_ in rows)


def names(n):
    # Least-significant bit is the LEFTMOST displayed authorization.
    return tuple(format(k,"0%db"%n)[::-1] for k in range(1<<n))


def lottery(p):
    out = {z:Q(1) for z in names(len(p))}
    for z in out:
        for bit,q in zip(z,p,strict=True):
            out[z] *= q if bit=="1" else 1-q
    must(all(v>0 for v in out.values()) and sum(out.values())==1,"assignment mass")
    return out


def effect(mass, burden, j):
    """E[S|slot j off] minus E[S|slot j on], conditioning by the actual lottery."""
    def conditional(bit):
        keys = [z for z in mass if z[j]==bit]
        return sum(mass[z]*burden[z] for z in keys)/sum(mass[z] for z in keys)
    return conditional("0")-conditional("1")


def risk(mass, costs, q, j, baseline, pools):
    """Exact moments of the inverse-propensity score and its group average."""
    target = effect(mass,costs,j)
    direct = {z:(baseline-costs[z])*(int(z[j])-q)/(q*(1-q)) for z in mass}
    pooled = {}
    for members in set(pools.values()):
        total = sum(mass[k] for k in members)
        center = sum(mass[k]*direct[k] for k in members)/total
        for z in members:
            must(z not in pooled and pools[z]==members,"nonpartition")
            pooled[z] = center
    must(set(pooled)==set(mass),"missing class")
    def square(x):
        must(sum(mass[z]*x[z] for z in mass)==target,"credit orientation")
        return sum(mass[z]*(x[z]-target)**2 for z in mass)
    a,b = square(direct),square(pooled)
    rem = sum(mass[z]*(direct[z]-pooled[z])**2 for z in mass)
    must(a-b==rem and rem>=0,"variance decomposition")
    return dict(mseRaw=a,mseMerged=b), direct, pooled


def relative_rank(draw, p, picked):
    must(0<=draw<1 and (draw<p)==(picked=="1"),"lottery bit")
    return draw/p if picked=="1" else (draw-p)/(1-p)


def arm(group, at, factual, original):
    t, ids, probs, chosen, tape = group["event"]
    n = len(ids)
    codes = names(n)
    trials = group["trials"]
    pred = group["forecast"]
    pre = pred["estimates"]
    must(t==at and n in (1,2) and len(set(ids))==n==len(probs)==len(tape)==len(pre)
         and chosen in codes and set(trials)==set(codes) and all(.15<u<.8 for u in probs)
         and all(len(row)==5 and all(isfinite(x) for x in row) and
                 all(abs(row[i])<=.12 for i in (0,3,4)) for row in pre), "opening",at)
    must(pred["origin"]==severe(factual[:t]), "future leakage in origin")
    anchor = Q(severe(factual[t-192:t])+8,232)
    same(pred["base"],anchor,"frozen anchor")
    must(trials[chosen]["current"]==group["event"], "natural draw")
    weights = tuple(map(Q,probs))
    mass = lottery(weights)
    tracks, pools = {}, {}
    for z in codes:
        row = trials[z]
        move,final = row["current"],row["final"]
        must(move[:3]==group["event"][:3] and move[3]==z and
             len(move[4])==len(row["short"])==n, "changed first slate")
        for i,p in enumerate(probs):
            u = relative_rank(tape[i],p,chosen[i])
            v = relative_rank(move[4][i],p,z[i])
            same(u,v,"quantile mismatch")
        tracks[z] = path(row["actions"],192,factual[t-31:t])
        if original and chosen==z:
            must(tracks[z]==factual[t:t+192],"factual mismatch")
        must(final["ids"]==ids and final["pre"]==pre and final["start"]==t+1
             and final["stop"]==t+192 and len(final["raw"])==len(final["credit"])==n,
             "outcome clock or pre-draw prediction",t)
        same(final["base"], anchor, "forecast changed")
        same(final["means"],Q(severe(tracks[z]),192),"S denominator")
        ix = final["match"]
        must(all(type(k) is int and 0<=k<len(codes) for k in ix) and
             ix==sorted(set(ix)) and codes.index(z) in ix, "response class")
        pools[z] = tuple(codes[k] for k in ix)
    for z in codes:
        for k in pools[z]:
            must(pools[z]==pools[k] and tracks[z]==tracks[k],"incompatible class",at,z,k)
    costs = {z:Q(severe(r),192) for z,r in tracks.items()}
    errors = []
    for j,q in enumerate(weights):
        metrics,direct,merged = risk(mass,costs,q,j,anchor,pools)
        for z in codes:
            end = trials[z]["final"]
            same(end["raw"][j],direct[z],"raw credit")
            same(end["credit"][j],merged[z],"conditional credit")
        errors.append(metrics)
    return mass,costs,tracks,errors


def select(scores,cost):
    best = max(scores)
    return mean([cost[z] for z,s in zip(("10","01"),scores,strict=True) if s==best])


def window(case,factual,counts):
    at,groups = case["at"],case["by"]
    must(1344<=at<=2048 and set(groups)=={"learn","base"},"condition")
    exposed,baseline = groups["learn"],groups["base"]
    on,off = exposed["event"],baseline["event"]
    must(on[:2]==off[:2] and on[4]==off[4] and exposed["forecast"]==baseline["forecast"],
         "different history")
    pre = exposed["forecast"]["estimates"]
    n = len(pre)
    p,y,live,errors = arm(exposed,at,factual,True)
    q,b,control,_ = arm(baseline,at,factual,False)
    for new,old,entry in zip(on[2],off[2],pre,strict=True):
        # Odds ratio of probabilities after removing the 15% floor and 80% cap.
        odds = (old-.15)/(.80-old)*exp(max(-1.08,min(1.08,72*entry[0])))
        same(new,(.15+.80*odds)/(1+odds),"policy shift")
    for z in p:
        must(live[z][:12]==control[z][:12],"premature probability effect",at,z)
        if p==q:
            must(live[z]==control[z],"inactive probability intervention",at,z)
    counts["windows"] += 1
    counts["width"+str(n)] += 1
    counts["branches"] += 2*len(p)
    counts["slots"] += n
    counts["merged_branches"] += sum(len(x["final"]["match"])>1 for side in groups.values()
                                      for x in side["trials"].values())
    counts["different_factual_lottery"] += on[3]!=off[3]
    counts["distinct_costs"] += len(set(y.values()))>1
    history = {z:Q(severe(live[z][:48]),48) for z in p}
    tail = {z:Q(severe(live[z][48:]),144) for z in p}
    members = []
    for j,item in enumerate(pre):
        # Columns 1 and 2 measure a different burden and cannot enter this ranking.
        u,s,m = map(Q,(item[0],item[3],item[4]))
        effect192 = effect(p,y,j)
        early,late = effect(p,history,j),effect(p,tail,j)
        must(4*effect192==early+3*late,"temporal decomposition")
        a,c,h = abs(u)>EPS,abs(effect192)>EPS,abs(early)>EPS
        counts["nonzero_forecast"] += a
        counts["nonzero_target"] += c
        counts["signal_pair"] += a and c
        counts["right_sign"] += a and c and u*effect192>0
        counts["early_192_reverse"] += h and c and early*effect192<0
        counts["late_only"] += not h and abs(late)>EPS
        members.append(dict(errors[j],mse192=(u-effect192)**2,mse0=effect192**2,
                            mse12=(s-effect192)**2,mse48=(m-effect192)**2,
                            mean_forecast=u,mean_target=effect192,mae192=abs(u-effect192),
                            mean_abs_target=abs(effect192),mean_abs_late=abs(late)))
    result = equal_weight(members)
    result.update(learn=sum(p[z]*y[z] for z in p),base=sum(q[z]*b[z] for z in p),
                  composition=sum((p[z]-q[z])*(y[z]+b[z])/2 for z in p),
                  learning=sum((p[z]+q[z])*(y[z]-b[z])/2 for z in p))
    must(result["learn"]-result["base"]==result["composition"]+result["learning"],
         "behavior decomposition")
    pair = None
    if n==2:
        pair = dict(long=select([x[0] for x in pre],y),equal=mean([y["10"],y["01"]]),
                    medium=select([x[4] for x in pre],y))
    return result,pair


def read_subject(row,totals):
    factual = path(row["factual"],2240)
    cases = row["tests"]
    seen = set()
    windows,pair = [],None
    earliest = 1344
    steps = 2240
    for case in cases:
        must(case["at"]>=earliest,"overlapping windows")
        earliest = case["at"]+12
        one,selection = window(case,factual,totals)
        width = 1 if selection is None else 2
        must(width not in seen,"repeated width")
        seen.add(width)
        windows.append(one)
        if selection is not None:
            pair = selection
        steps += 1+192*(2<<width)
    if cases:
        steps += cases[-1]["at"]+1
    must(sum(row["routes"].get(k,0) for k in ("normal","direct","familiar"))==steps,
         "actions charged")
    totals["executed"] += steps
    totals["worlds_without_single"] += 1 not in seen
    totals["worlds_without_pair"] += 2 not in seen
    totals["worlds_without_any"] += not seen
    return equal_weight(windows) if windows else None,pair


def read_data(source):
    worlds,pairs,counts = {},{},Counter()
    rng = Random("225/marginal-value/holdout")
    expected = {32530000+j:[32530000+j,("pair","cycle","split","relay")[j%4],rng.getrandbits(64)]
                for j in range(128)}
    with gzip.open(source,"rt",encoding="utf8") as f:
        for line in f:
            entry = json.loads(line,object_pairs_hook=no_duplicates)
            k = entry["spec"][0]
            must(entry["seal"]==LOCK and entry["spec"]==expected.pop(k,None),"world",k)
            full,duo = read_subject(entry["result"],counts)
            if full is not None:
                worlds[k] = full
            if duo is not None:
                pairs[k] = duo
    must(not expected and worlds and len(pairs)==counts["width2"],"world coverage")
    counts["physical_replay"] = 128*2240 + counts["branches"]*192
    return worlds,pairs,counts


def quantile(ordered,q):
    t = (len(ordered)-1)*q
    a = int(t)
    b = min(a+1,len(ordered)-1)
    return ordered[a]*(b-t)+ordered[b]*(1-b+t)


def bootstrap(group,comparisons,seed,reps=REPS):
    """Resample sorted subject keys with replacement, sharing indices across contrasts."""
    ids = sorted(group)
    n = len(ids)
    if not ids:
        return dict.fromkeys(comparisons)
    columns = {}
    samples = {name:[] for name in comparisons}
    for name in comparisons:
        a,b = name.split("-")
        columns[name] = [float(group[i][a]-group[i][b]) for i in ids]
    rng = Random(seed)
    for _ in range(reps):
        indices = [rng.randrange(n) for j in range(n)]
        for k,values in columns.items():
            samples[k].append(fsum(map(values.__getitem__,indices))/n)
    results = {}
    for k,x in columns.items():
        family = 4 if k in FORECAST else 3
        data = sorted(samples[k])
        lo,hi = (quantile(data,t) for t in (.025/family,1-.025/family))
        results[k] = dict(n=n,mean=fsum(x)/n,family=family,interval=[lo,hi],
                          passed=hi<0,worse=lo>0,lower=sum(d<0 for d in x),
                          higher=sum(d>0 for d in x),equal=x.count(0.),
                          near_zero=sum(abs(d)<=EPS for d in x),
                          robust_lower=sum(d < -EPS for d in x),
                          robust_higher=sum(d > EPS for d in x))
    return results


def calculate(worlds,pairs,counts,reps=REPS):
    primary = bootstrap(worlds,(*FORECAST,POLICY[0]),BOOT,reps)
    primary.update(bootstrap(pairs,POLICY[1:],BOOT+1,reps))
    av = {k:float(v) for k,v in equal_weight(list(worlds.values())).items()}
    two = {k:float(v) for k,v in equal_weight(list(pairs.values())).items()} if pairs else {}
    return dict(worlds=len(worlds),two_worlds=len(pairs),counts=dict(counts),means=av,
                pair_means=two,rmse={k:sqrt(v) for k,v in av.items() if k.startswith("mse")},
                forecast_family={k:primary[k] for k in FORECAST},
                behavior_family={k:primary[k] for k in POLICY})


def compare(ours,reported):
    """Numerical tolerance applies to interpretation of rounded boundary values only."""
    warnings = []
    for k in ("worlds","two_worlds"):
        must(ours[k]==reported[k],"denominator",k)
    for k,n in ours["counts"].items():
        must(n==reported["counts"][k],"counter",k,n,reported["counts"][k])
    for section in ("means","pair_means","rmse"):
        for k,v in ours[section].items():
            same(reported[section][k],v,section,k)
    for section in ("forecast_family","behavior_family"):
        must(ours[section].keys()==reported[section].keys(),"comparison set",section)
        for k,primary in ours[section].items():
            seen = reported[section][k]
            if primary is None:
                must(seen is None,"no eligible worlds",k)
                continue
            must(seen["family"]==primary["family"] and seen["n"]==primary["n"]
                 and seen["strict"] is True and seen["margin"]==0,"family or size",k)
            same(seen["mean"],primary["mean"],"paired mean",k)
            for a,b in zip(seen["interval"],primary["interval"],strict=True):
                same(a,b,"paired interval",k)
            lo,hi = seen["interval"]
            must(seen["improved"]==seen["passed"]==(hi<0) and seen["worse"]==(lo>0),
                 "decision threshold",k)
            if seen["passed"]!=primary["passed"] or seen["worse"]!=primary["worse"]:
                warnings.append([k,"floating point at interval zero"])
            must(seen["lower"]+seen["higher"]+seen["equal"]==primary["n"]
                 and 0<=seen["equal"]<=primary["near_zero"]
                 and seen["lower"]>=primary["robust_lower"]
                 and seen["higher"]>=primary["robust_higher"],"paired signs",k)
            if (seen["lower"],seen["higher"])!=(primary["lower"],primary["higher"]):
                warnings.append([k,"floating point in tied worlds"])
    return warnings


def check():
    ours = calculate(*read_data(SOURCE))
    reported = json.loads(REFERENCE.read_bytes(),object_pairs_hook=no_duplicates)
    fingerprint = sha(SOURCE)
    must(reported["archive"]==fingerprint and reported["lock"]==LOCK,"different source")
    warnings = compare(ours,reported)
    return dict(ours,archive=fingerprint,lock=LOCK,reference=sha(REFERENCE),reader=sha(Path(__file__)),
                replicates=REPS,paired_seeds=[BOOT,BOOT+1],absolute_tolerance=EPS,
                rounding_notes=warnings,
                scope="Stored flags, assignment probabilities, scores and intervals only")


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    action = cli.add_mutually_exclusive_group()
    action.add_argument("--write",action="store_true")
    action.add_argument("--check",action="store_true")
    args = cli.parse_args()
    result = check()
    data = json.dumps(result,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+"\n"
    if args.write:
        OUTPUT.write_text(data,encoding="utf8")
    if args.write or args.check:
        must(OUTPUT.read_text(encoding="utf8")==data,"changed cross-check")
    print(result["worlds"],result["two_worlds"],result["rounding_notes"])
    for section in ("forecast_family","behavior_family"):
        for name,x in result[section].items():
            print(name, (x["mean"],x["interval"],x["passed"]) if x else None)
