"""A blinded time sample comparing one protected decision with its withdrawal.

Only this evaluator branches a world. Predictions never see either future.
The reference is the continuous factual run, including unresponsive ticks.
For a subset the same marginals are also paired two different ways.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict, namedtuple
from copy import deepcopy
from hashlib import sha256
import json
from math import fsum, isclose
from pathlib import Path
from random import Random
from statistics import fmean
from struct import Struct

from bench217 import static_checks, check_cost, check
from bench219 import draws, bounds
from check218 import calendar, physical
from data219 import HERE, digest, save_rows, load_rows, save_json
from prev212 import SITES212
from scenes217 import SCENES, World217

PLAN = "f18306e858a986c0b1c19910429bb810e7fb1b770b66458a231e88e33312e951"
SEEDS = tuple(range(2210000, 2210064))
STEPS, BLOCK, H, REPS = 1024, 8, 32, 50_000
WINDOWS = (12, H)
GROUPS = ("all", "severe")
OUTCOMES = ("F", "O", "D", "S")
FAMILY = len(WINDOWS) * len(GROUPS) * len(OUTCOMES)
TOL = .01
INDEX = {s: i for i, s in enumerate(SITES212)}
INDEX[None] = 20
RAW = "conflict220.jsonl.gz"
REPORT = "conflict220.json"
ROW = Struct("!5d")
Code = namedtuple("Code", "cmd tokens vote site dest target screen changed")
Step = namedtuple("Step", "code p state used fee spill")
Totals = namedtuple("Totals", "mean severe used fee spill")
FLAGS = ("overall_up_focus_down", "focus_up_overall_down", "focus_up_others_down",
         "focus_up_one_other_down", "focus_up_one_tied_down", "overall_up_focus_up")


def design():
    check((STEPS-H) % BLOCK == 0 and STEPS>H, "incomplete sampling blocks")
    live, sample = Random(2210890), Random(2210891)
    return [(seed, scene, live.getrandbits(64),
             tuple(i+1+sample.randrange(BLOCK) for i in range(0, STEPS-H, BLOCK)))
            for seed in SEEDS for scene in SCENES]


def salt(seed, scene, t):
    return f"conflict220/{seed}/{scene}/{t}"


def clone(a, w):
    # The fixed offline emission bank is the only shared object.
    b, v = deepcopy((a, w), {id(a.port.bank): a.port.bank})
    check(b.pending is None and b.t == v.t == w.t == a.t and
          b.benefit.coins is not a.benefit.coins and b.reg is not a.reg and
          v._shocks is not w._shocks, "branch state")
    return b, v


def pack(x):
    return (x.cmd | x.tokens << 3 | x.vote << 12 | x.site << 15 | x.dest << 20 |
            x.target << 25 | x.screen << 30 | x.changed << 31)


def unpack(n):
    check(type(n) is int and 0 <= n < 2**32, "action word")
    x = Code(n & 7, n >> 3 & 511, n >> 12 & 7, n >> 15 & 31, n >> 20 & 31,
             n >> 25 & 31, n >> 30 & 1, n >> 31 & 1)
    check(x.cmd <= 6 and x.tokens <= 256 and x.vote <= 4 and x.site < 20 and
          x.dest <= 20 and x.target <= 20 and x.changed <= x.screen, "action fields")
    return x


class Log:
    """Record physical outcomes jointly with the actions that produced them."""
    def __init__(self):
        self.words, self.p = [], []
        self.hash = sha256()

    def tick(self, a, w, *, suppress=False, mark=False):
        o, d, rates, prior = w.public, w.gaps, w.rates, a.provisional
        before = a.queries215
        cmd = a.decide(o,d,suppress220=True) if suppress else a.decide(o,d)
        z = a.last
        static_checks(a, z, cmd, o, prior)
        offer = a._view["offer"]
        vote = 0
        if offer is not None:
            check(offer["kind"] in ("recall","cross") and offer["start"] == w.t+1,
                  "assignment")
            vote = 1 + int(offer["kind"] == "cross") + 2*int(offer["chosen"])
            self.p.append(offer["p"])
        check(a.queries215-before == int(vote==3) and len(a.refs) <= 4 and
              a._view["started"] == (vote==4), "call mismatch")
        # Only preselected starting ticks carry internal screening annotations.
        trace = a.trace220 if mark else None
        if mark:
            check(trace["start"]==w.t+1 and trace["anchor"]==anchors(d) and
                  (not trace["screen"] or trace["enabled"] is not suppress) and
                  (not trace["screen"] or
                   trace["changed"]==(trace["neutral"]!=trace["priority"])),
                  "wrong instantaneous treatment")
        word = Code(cmd, z["tokens"], vote, INDEX[o.site], INDEX[a.destination],
                    INDEX[a._view["target"]], int(mark and trace["screen"]),
                    int(mark and trace["changed"]))
        check(not suppress or not word.changed, "suppression failed")
        self.words.append(pack(word))
        r = w.step(cmd, word.tokens)
        check_cost(o,d,rates,cmd,word.tokens,r)
        a.receive(r)
        check(w.t == r.serial == a.t and a.pending is None, "receipt")
        self.hash.update(ROW.pack(*r.gaps))

    def tail(self, a, w):
        for _ in range(H-1):
            self.tick(a,w)
        return self.data()

    def data(self):
        return dict(words=self.words, p=self.p, gaps=self.hash.hexdigest())


def trial(job):
    from mind220 import Individual220
    seed, scene, stream, schedule = job
    a, w = Individual220(714, mode="adaptive220", stream=stream), World217(seed,scene)
    log, starts, pairs = Log(), {t:i for i,t in enumerate(schedule)}, []
    for t in range(1, STEPS+1):
        if t not in starts:
            log.tick(a,w)
            continue
        b, v = clone(a,w)
        log.tick(a,w,mark=True)
        off = Log()
        off.tick(b,v,suppress=True,mark=True)
        pair = dict(t=t)
        if starts[t] % 8 == 0:
            # Retain each actual first decision. Only change subsequent invitation draws.
            for key, src, world in (("plus2",a,w),("minus2",b,v)):
                c, y = clone(src,world)
                c.benefit.coins = Random(salt(seed,scene,t))
                pair[key] = Log().tail(c,y)
        pair["off"] = off.tail(b,v)
        pairs.append(pair)
    return dict(seed=seed, scene=scene, stream=stream, history=log.data(), pairs=pairs)


def walk(record, size, ticks, offset, initial, prefix, rng, capture=()):
    """Rebuild independently from seed/time, with the prior 31 ticks of allowances."""
    check(len(record["words"]) == size and len(prefix) == min(31,offset), "extent")
    snapshots = {}
    history = [s.code for s in prefix]
    paid = sum(x.cmd == 6 for x in history)
    read = sum(x.vote == 3 for x in history)
    cross = sum(x.vote == 4 for x in history)
    index, root, parts, actual = 0, initial, [], sha256()
    for j, word in enumerate(record["words"]):
        i = offset+j
        if i+1 in capture:
            snapshots[i+1] = rng.getstate()
        code = unpack(word)
        check(root[0] == code.site, "pre-action site")
        p = 0.
        if code.vote:
            p = record["p"][index]
            index += 1
            check(.1 <= p <= .9 and (rng.random()<p) == (code.vote>=3), "coin")
            if code.vote in (2,4):
                check(code.target not in (20,code.site) and
                      not any(k.vote in (2,4) for k in history[-5:]) and
                      (code.vote != 4 or code.cmd in (1,2,3)), "cross commitment")
        paid += code.cmd==6
        read += code.vote==3
        cross += code.vote==4
        check(paid <= 2 and read <= 10 and cross <= 4, "rolling allowance")
        history.append(code)
        if len(history) == 32:
            first = history.pop(0)
            paid -= first.cmd==6
            read -= first.vote==3
            cross -= first.vote==4
        prior = root[1]
        root, _, _, _, _, _, intake, fee = physical(root,ticks[i],i,code.cmd,code.tokens)
        before = tuple(a+b+c for a,b,c in zip(prior,ticks[i][4],fee,strict=True))
        used = tuple(min(x,y) for x,y in zip(before,intake,strict=True))
        spill = tuple(max(0.,x-y-1.) for x,y in zip(before,intake,strict=True))
        actual.update(ROW.pack(*root[1]))
        parts.append(Step(code,p,root,used,fee,spill))
    check(index == len(record["p"]) and actual.hexdigest() == record["gaps"],
          "outcome ledger")
    return parts, snapshots


def forks(row, job):
    seed, scene, stream, schedule = job
    check((row["seed"],row["scene"],row["stream"]) == job[:3], "world")
    check(tuple(pair["t"] for pair in row["pairs"]) == schedule, "time sampling")
    initial, ticks = calendar(seed,scene,STEPS)
    coins = Random("IDDCD217/benefit/"+str(stream))
    ref, snapshots = walk(row["history"],STEPS,ticks,0,initial,[],coins,set(schedule))
    check(all(not (x.code.screen or x.code.changed) or j in snapshots
              for j,x in enumerate(ref,1)), "unexpected annotation")
    for ix, pair in enumerate(row["pairs"]):
        t = pair["t"]
        i = t-1
        repeat = ix%8 == 0
        check(set(pair) == ({"off","t","plus2","minus2"} if repeat else {"off","t"}),
              "replication sampling")
        start = ref[i-1].state if i else initial
        coins.setstate(snapshots[t])
        prefix = ref[max(0,i-31):i]
        off, _ = walk(pair["off"],H,ticks,i,start,prefix,coins)
        check(not off[0].code.changed and off[0].code.screen==ref[i].code.screen and
              not any(x.code.screen or x.code.changed for x in off[1:]),
              "initial protection switch")
        arms = dict(plus=ref[i:i+H],minus=off)
        if repeat:
            for key in ("plus","minus"):
                base = arms[key][0]
                tail, _ = walk(pair[key+"2"],H-1,ticks,i+1,base.state,
                               (prefix+[base])[-31:],Random(salt(seed,scene,t)))
                check(not any(x.code.screen or x.code.changed for x in tail),
                      "replayed starting decision")
                if not any(x.code.vote for x in tail):
                    # Factual traces can have unrelated later screening annotations.
                    check(all(x.state==y.state and x.code[:6]==y.code[:6]
                              for x,y in zip(arms[key][1:],tail,strict=True)),
                          "divergence without an invitation")
                arms[key+"2"] = [base]+tail
        yield t, start[1], arms


def totals(path,h):
    check(len(path) == H and h in WINDOWS, "follow-up length")
    part = path[:h]
    def weighted(name):
        return tuple(fsum((h-i)*getattr(x,name)[j] for i,x in enumerate(part))/h
                     for j in range(5))
    return Totals(tuple(fmean(x.state[1][j] for x in part) for j in range(5)),
                  sum(max(x.state[1])>=.75 for x in part)/h, weighted("used"),
                  weighted("fee"),weighted("spill"))


def anchors(d):
    check(len(d)==5 and all(0<=x<=1 for x in d), "starting gaps")
    top = max(d)
    return tuple(i for i,x in enumerate(d) if x==top)


def split(x,anchor):
    return dict(F=fmean(x[i] for i in anchor),
                O=fmean(v for i,v in enumerate(x) if i not in anchor) if len(anchor)<5 else None,
                D=fmean(x))


def contrast(plus, minus, anchor):
    def subtract(x,y):
        return tuple(a-b for a,b in zip(x,y,strict=True))
    g = subtract(minus.mean, plus.mean)
    pieces = dict(used=subtract(plus.used,minus.used), saved=subtract(minus.fee,plus.fee),
                  spill=subtract(plus.spill,minus.spill))
    for i,value in enumerate(g):
        check(isclose(fsum(x[i] for x in pieces.values()),value,rel_tol=0,abs_tol=2.e-13),
              "capped gap decomposition",i)
    z = split(g,anchor)
    f,o,d = z["F"],z["O"],z["D"]
    check(abs(len(anchor)*f + (5-len(anchor))*(o or 0.) - 5*d)<1.e-13, "aggregation")
    flags = (d>TOL and f < -TOL, f>TOL and d < -TOL, f>TOL and o is not None and o < -TOL,
             f>TOL and any(x < -TOL for i,x in enumerate(g) if i not in anchor),
             f>TOL and any(g[i] < -TOL for i in anchor), f>TOL and d>TOL)
    z.update(S=minus.severe-plus.severe,first=g[anchor[0]],per_need=g,
             flags=dict(zip(FLAGS,flags,strict=True)),
             parts={k:split(x,anchor) for k,x in pieces.items()})
    return z


def pairings(stats,anchor):
    """Two joint laws with exactly the same marginal arm outcomes."""
    def pair(u,v):
        return contrast(stats[u],stats[v],anchor)
    paired = [pair("plus","minus"),pair("plus2","minus2")]
    crossed = [pair("plus","minus2"),pair("plus2","minus")]
    placebo = [pair("plus","plus2"),pair("minus","minus2")]
    for k in OUTCOMES:
        if paired[0][k] is not None:
            check(abs(fsum(x[k] for x in paired)-fsum(x[k] for x in crossed)) < 1.e-13,
                  "marginals changed")
    return dict(paired=paired,crossed=crossed,placebo=placebo)


def preference(q, anchor):
    """Descriptive boundary for a single realized path pair, not a learned utility."""
    f, o = q["F"], q["O"]
    crossing = -o/(f-o) if o is not None and f*o<0 else None
    # For focus weight in [|I|/5,1], the endpoints are the ordinary mean and focus.
    return dict(equal_weight=len(anchor)/5, crossing=crossing,
                worst_priority_gain=min(f,q["D"]), best_priority_gain=max(f,q["D"]))


def compare_trace(plus, minus):
    a, b = plus[0].code, minus[0].code
    same = a.cmd == b.cmd
    target = (a.dest,a.target) != (b.dest,b.target)
    call = (a.vote,plus[0].p) != (b.vote,minus[0].p)
    later = any(x.code.cmd != y.code.cmd for x,y in zip(plus[1:],minus[1:],strict=True))
    equal = all((x.code.cmd,x.code.tokens)==(y.code.cmd,y.code.tokens)
                for x,y in zip(plus,minus,strict=True))
    if equal:
        check(all(x.state==y.state for x,y in zip(plus,minus,strict=True)),
              "identical physical inputs, different outputs")
    return dict(n=1, screened=a.screen, reranked=a.changed, first_command=not same,
                first_tokens=a.tokens!=b.tokens, first_target=target, first_offer=call,
                reranked_same_command=a.changed and same,
                unchanged_rank_changed_command=not a.changed and not same,
                same_command_internal=same and (target or call),
                same_command_different_tokens=same and a.tokens!=b.tokens,
                same_command_later_change=same and later,
                identical_physical_inputs=equal)


def average(seq):
    data = [x for x in seq if x is not None]
    return fmean(data) if data else None


def describe(values):
    return dict(n=len(values), others_n=sum(x["O"] is not None for x in values),
                means={k:average(x[k] for x in values) for k in OUTCOMES+("first",)},
                events={k:sum(x["flags"][k] for x in values) for k in FLAGS},
                signs={k:dict(lower=sum(x[k]>0 for x in values if x[k] is not None),
                              higher=sum(x[k]<0 for x in values if x[k] is not None),
                              unchanged=sum(x[k]==0 for x in values))
                       for k in OUTCOMES},
                parts={name:{k:average(x["parts"][name][k] for x in values)
                             for k in ("F","O","D")} for name in ("used","saved","spill")})


def estimate(groups,key,boot):
    check(set(groups)==set(SEEDS), "missing seed")
    cells = [[x[key] for x in groups[s] if x[key] is not None] for s in SEEDS]
    sizes = list(map(len,cells))
    values = list(map(fsum,cells))
    den = [sum(sizes[i] for i in draw) for draw in boot]
    ci = bounds(values,boot,FAMILY,den) if min(den)>0 else None
    return dict(n=sum(sizes), nonempty_seeds=sum(x>0 for x in sizes),
                mean=fsum(values)/sum(sizes) if sum(sizes) else None, interval=ci,
                direction="undefined" if ci is None else "lower_gap" if ci[0]>0
                else "higher_gap" if ci[1]<0 else "uncertain")


def summarize(rows):
    cells, pairs = defaultdict(list), defaultdict(list)
    groups = {(h,g):{seed:[] for seed in SEEDS} for h in WINDOWS for g in GROUPS}
    examples = dict.fromkeys(FLAGS)
    counts = Counter()
    for row, job in zip(rows,design(),strict=True):
        seed, scene, _, _ = job
        for t, gaps, arms in forks(row,job):
            anchor = anchors(gaps)
            severe = max(gaps)>=.75
            counts.update(compare_trace(arms["plus"],arms["minus"]))
            counts["severe"] += severe
            counts["ties"] += len(anchor)>1
            counts["all_tied"] += len(anchor)==5
            counts["replicated"] += "plus2" in arms
            for h in WINDOWS:
                stats = {k:totals(v,h) for k,v in arms.items()}
                if "plus2" in arms:
                    z = pairings(stats,anchor)
                    for k,x in z.items():
                        pairs[h,k].extend(x)
                    q = z["paired"][0]
                else:
                    q = contrast(stats["plus"],stats["minus"],anchor)
                groups[h,"all"][seed].append(q)
                if severe:
                    groups[h,"severe"][seed].append(q)
                for k in ("all","severe" if severe else "nonsevere",
                          "ties" if len(anchor)>1 else "unique",scene):
                    cells[h,k].append(q)
                if h == 12:
                    for k in FLAGS:
                        if examples[k] is None and q["flags"][k]:
                            examples[k] = dict(seed=seed,scene=scene,t=t,anchor=list(anchor),
                                               gains=list(q["per_need"]), F=q["F"], D=q["D"],
                                               O=q["O"], preference=preference(q,anchor))
    n = len(SEEDS)*len(SCENES)*(STEPS-H)//BLOCK
    check(counts["n"] == n, "sample size")
    boot = draws(len(SEEDS),2210892,REPS)
    tables = {}
    for h in WINDOWS:
        labels = ("all","severe","nonsevere","ties","unique")+tuple(SCENES)
        tables[str(h)] = dict(
            groups={k:describe(cells[h,k]) for k in labels},
            tests={g:{k:estimate(groups[h,g],k,boot) for k in OUTCOMES} for g in GROUPS},
            pairing={k:describe(pairs[h,k]) for k in ("paired","crossed","placebo")})
    return dict(plan=PLAN,seeds=len(SEEDS),worlds=len(SEEDS)*len(SCENES),steps=STEPS,
                factual_steps=STEPS*len(SEEDS)*len(SCENES),off_steps=n*H,
                extra_steps=counts["replicated"]*2*(H-1),family=FAMILY,reps=REPS,
                counts=dict(counts),tables=tables,examples=examples)


def inspect(row,job,t):
    """Inspect an archived intervention from its original actions, including costs."""
    for step, gaps, arms in forks(row,job):
        if step!=t:
            continue
        anchor = anchors(gaps)
        def record(x):
            q = x.code
            return dict(site=q.site,cmd=q.cmd,tokens=q.tokens,vote=q.vote,p=x.p,
                        dest=None if q.dest==20 else q.dest,target=None if q.target==20 else q.target,
                        gaps=x.state[1],used=x.used,fee=x.fee,spill=x.spill,
                        D=fmean(x.state[1]),F=fmean(x.state[1][j] for j in anchor))
        on, off = arms["plus"], arms["minus"]
        effects={str(h):contrast(totals(on,h),totals(off,h),anchor) for h in WINDOWS}
        return dict(seed=job[0],scene=job[1],t=t,gaps=gaps,anchor=anchor,
                    first=compare_trace(on,off),plus=list(map(record,on)),minus=list(map(record,off)),
                    effects=effects,preference={h:preference(q,anchor) for h,q in effects.items()})
    raise ValueError("not a selected start")


def get(which="overall_up_focus_down", base=HERE):
    example = json.loads((base/REPORT).read_bytes())["examples"][which]
    if example is None:
        return None
    for row, job in zip(load_rows(base/RAW),design(),strict=True):
        if job[:2] == (example["seed"],example["scene"]):
            return inspect(row,job,example["t"])
    raise ValueError("world unavailable")


def sample(base=HERE):
    for row, job in zip(load_rows(base/RAW),design(),strict=True):
        if job[1]=="patch":
            check(trial(job)==row, "fresh intervention sample")
            check(sum(1 for _ in forks(row,job)) == len(job[3]), "sample outcomes")
            return job[:2]
    raise ValueError("no patch case")


def main():
    parser = ArgumentParser()
    parser.add_argument("--out",type=Path,default=HERE)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--sample",action="store_true")
    action.add_argument("--recount",action="store_true")
    action.add_argument("--example",choices=FLAGS)
    op = parser.parse_args()
    base = op.out
    check(digest(HERE/"conflict_plan220.md")==PLAN, "changed conflict plan")
    if op.sample:
        print("conflict sample passed",sample(base))
        return
    if op.example:
        print(json.dumps(get(op.example,base),ensure_ascii=False,allow_nan=False))
        return
    if not op.recount:
        def rows():
            agenda = design()
            for j, job in enumerate(agenda,1):
                yield trial(job)
                if j%5==0:
                    print("conflict220",j,"/",len(agenda),flush=True)
        save_rows(base/RAW,rows())
    report = summarize(load_rows(base/RAW))
    report["archive"] = digest(base/RAW)
    if op.recount:
        check(report==json.loads((base/REPORT).read_bytes()), "conflict statistics")
    else:
        save_json(base/REPORT,report)
    print("conflict220",report["counts"])
    for h in WINDOWS:
        print(h,report["tables"][str(h)]["tests"]["severe"])


if __name__=="__main__":
    main()
