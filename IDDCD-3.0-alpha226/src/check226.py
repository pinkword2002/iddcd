"""Rebuild the physical outcomes, eligibility, receipts and the learned clock."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from analysis225 import finalize
from calibrate221 import calendar
from check225 import replay, measured, episodes
from data219 import HERE, digest, jsonline
from duration223 import calendar as long_calendar
from factor_verify225 import Reader, mask
from horizon224 import unpack
from lab225 import require, readback
from proof226 import verify
import bench226 as b


def inspect_versions(root, ticks, head, path, data):
    """Distinguish 'already valid' from 'changed, then valid again'.

    Only the external replay sees physical laws between successful receipts.
    Count exposures as well as the first visible reuse of each factual version.
    """
    reader = Reader(root)
    events = []
    plans = list(b.plans(data,path))
    changed = first = 0
    counts = Counter()
    for i,(mark,tick) in enumerate(zip(head+path,ticks,strict=True)):
        book = reader.versions.book
        site = reader.state[0]
        law = tick[2]
        wrong = mask(s for s,v in book.items() if v[0] != law[s])
        changed |= wrong
        if i>=b.CUT:
            plan = plans[i-b.CUT]
            require((plan["high"],plan["lens"]) == (reader.high(),mask(reader.scope())),
                    "mismatch in independently inferred scope or need",i)
            recent = plan["released"]
            put = recent & ~plan["mask"]
            require(recent & plan["before"] == recent, "not a release")
            for group,bits in (("screen",plan["before"]),("lift",recent),("visible",put),
                               ("first",put&~first),("urgent",put if reader.high() else 0)):
                if bits:
                    counts[group] += bits.bit_count()
                    counts[group+"_wrong"] += (bits & wrong).bit_count()
                    counts[group+"_intact"] += (bits & ~changed).bit_count()
                    counts[group+"_restored"] += (bits & ~wrong & changed).bit_count()
            first |= put
            if put and i+3<len(ticks):
                for s,entry in book.items():
                    if put>>s&1 and entry[0]==law[s]:
                        counts["four_eligible"] += 1
                        counts["four_wrong"] += any(ticks[j][2][s]!=entry[0] for j in range(i+1,i+4))
        if mark[1]&32:
            events.append((i+1,site,book.get(site,(None,))[0],law[site]))
            changed &= ~(1<<site)
            first &= ~(1<<site)
        reader.advance(mark,tick)
    for name in ("screen","lift","visible","first","urgent"):
        require(counts[name]==sum(counts[name+"_"+e] for e in ("wrong","intact","restored")),
                "false classification",name)
    result = verify(events,plans,steps=len(ticks),final=data["new"],teacher=data["teacher"])
    for k,v in result.items():
        if type(v) is int:
            counts["clock_"+k] += v
    require(counts["visible"]==data["new"]["release"]["visible"],"exposure")
    return counts


def check_one(task):
    spec,row = task
    seed,scene,stream,n,group = spec
    arms = b.STUDY[group][-1]
    require(set(row["arms"])==set(arms),"group")
    initial,ticks,*_ = (long_calendar if group=="long" else calendar)(seed,scene,n)
    pre = unpack(row["prefix"],b.CUT)
    root,_,_ = replay(pre,initial,ticks)
    counter = Counter()
    blocks = {}
    for m in arms:
        r = row["arms"][m]
        path = unpack(r["actions"],n-b.CUT)
        measured(r,path,pre,b.CUT,ticks,root)
        blocks[m] = episodes(path)
        require(("detail" in r)==(m==b.FULL),"unexpected detail")
        if m==b.FULL:
            counter = inspect_versions(initial,ticks,pre,path,r)
    expected = len(arms)*(n-b.CUT)+b.CUT*len(b.prefixes(arms))
    require(sum(row["routes"].get(k,0) for k in ("normal","familiar","direct"))==expected,
            "route totals")
    return group,counter,blocks,expected


def keys():
    return list(b.specs())


def archive(workers):
    seal = b.check()
    jobs = keys()
    totals = Counter()
    markers = defaultdict(Counter)
    runs = defaultdict(lambda: defaultdict(Counter))
    scopes = Counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for index,(group,metrics,series,visits) in enumerate(
                pool.map(check_one,zip(jobs,readback(b.NAME,seal,jobs),strict=True)),1):
            totals[group] += visits
            scopes[group] += 1
            markers[group].update(metrics)
            for name,val in series.items():
                runs[group][name].update(val)
            if index%64==0:
                print("physical",index,len(jobs),flush=True)
    for name,v in b.size().items():
        require(v["executed"]==totals[name] and scopes[name]==v["rows"],"incomplete check")
    return dict(archive=digest(HERE/(b.NAME+".jsonl.gz")),lock=seal,physical=totals,
                rows=scopes,screen=markers,episodes=runs,clock=digest(HERE/"proof226.py"))


def independent_start(workers):
    seal = b.check()
    specs = keys()
    jobs = [(s,row) for s,row in zip(specs,readback(b.NAME,seal,specs),strict=True)
            if s[0]==b.STUDY[s[-1]][0]]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        count = sum(pool.map(b.cold,*(zip(*jobs,strict=True))))
    return dict(archive=digest(HERE/(b.NAME+".jsonl.gz")),lock=seal,
                rows=[spec for spec,_ in jobs],executed=count,
                trajectories=sum(len(v["arms"]) for _,v in jobs))


if __name__=="__main__":
    cli = ArgumentParser()
    cli.add_argument("--workers",type=int,default=2)
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--sample",action="store_true")
    args = cli.parse_args()
    if args.sample:
        finalize("sample226.json",independent_start(args.workers),args.write)
    else:
        finalize("check226.json",archive(args.workers),args.write)
