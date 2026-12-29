"""Read-only cross-check of Alpha 218 primary, long and paired-decision archives.

Standard library only. Does not import or execute any simulator, controller or
study module. Rebuilds the paired-cohort physical ledger from seeds and actions.
The benchmark stores aggregates, so L there is a checked input, not replayed.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
from json import loads
from math import exp, fsum, isclose
from pathlib import Path
from random import Random
from statistics import fmean, quantiles

ROOT = Path(__file__).resolve().parent
SCENES = ("clean", "switch", "burst", "outage", "patch")
OUTSIDE = ("adaptive217", "passive217", "mute12", "rival218", "shadow")
INSIDE = ("passive218", "no_forecast218", "no_cost218", "no_learning218", "fixed218")
DIAGNOSTIC = ("mute218", "eager218", "rare218")
ACTIVE = "adaptive218"
T = 1024
DRIFT = (.017, .013, .014, .012, .011)
SITES = tuple(range(20))
KINDS = ("cross", "recall")
BASELINE = (0., .28, .74, .91, .96, .98)
ROADS = {"stay": (0., 0., .055, .30, .66, .84), "near": (0., .45, .87, .96, .98, .99),
         "far": (0., .06, .51, .86, .95, .98), "frontier": (0., .23, .63, .85, .93, .96)}


def require(ok, *reason):
    if not ok:
        raise AssertionError(reason)


def same(a, b):
    require(isclose(a, b, rel_tol=0, abs_tol=2e-12), a, b)


def cohort(directory, name, start, size, stream):
    summary = loads((directory / f"{name}218.json").read_bytes())
    rng = Random(stream)
    with (directory / f"{name}218.jsonl").open(encoding="utf8") as fp:
        rows = list(map(loads, fp))
    expected = [(k, s, rng.getrandbits(64)) for k in range(start, start+size) for s in SCENES]
    require([(r["seed"], r["scene"], r["stream"]) for r in rows] == expected, "sampling", name)
    require(len(rows) == summary["worlds"] and size == summary["seeds"], "cohort", name)
    return rows, summary


def batches(n, number):
    rng = Random(number)
    return [bytes(rng.randint(1, n)-1 for _ in range(n)) for _ in range(20_000)]


def comparison(values, sample, family, row, divisor=None):
    # Inclusive cutpoints use the first and last of 40 * family quantiles.
    weights = divisor if divisor is not None else [1]*len(values)
    rep = (fsum(map(values.__getitem__, ids)) / sum(map(weights.__getitem__, ids)) for ids in sample)
    q = quantiles(rep, n=40*family, method="inclusive")
    same(q[0], row["interval"][0])
    same(q[-1], row["interval"][1])
    same(fsum(values)/sum(weights), row["mean"])
    return q[0], q[-1]


def totals(m, a, horizon):
    phases = list(a["phases"].values())
    n = sum(v[0] for v in phases)
    high = sum(v[2] for v in phases)
    require(n == horizon and high == a["high"] and type(high) is int, m, "duration")
    d = fsum(v[1] for v in phases)/n
    same(d, a["gap"])
    same(d, fmean(a["need"]))
    same(high/n, a["severe"])
    require(len(a["need"]) == 5 and all(0 <= y <= 1 for y in a["need"]), m, "needs")
    require(0 <= a["longest"] <= high <= n and bool(high)==bool(a["longest"]), "streak")
    if horizon == 10_000:
        steps = a["periods"]
        require([r["end"] for r in steps] == list(range(1000,10_001,1000)), "period clock")
        same(fsum(r["loss"] for r in steps)/n, d)
        for k in ("high", "reads", "cross"):
            require(sum(r[k] for r in steps) == a[k], k)
        # At most 1001-H separate severe runs in a block with H severe ticks.
        require(a["longest"] >= max(1000//(1001-r["high"]) for r in steps),
                "streak lower bound")
    for key, peak, maximum in zip(("paid","reads","cross"), a["peak_budget"],
                                  (2, 224 if m=="shadow" else 10, 4), strict=True):
        require(0 <= peak <= min(maximum, a[key]) and a[key] <= peak*((n+31)//32), m, key)
    if m in ("passive217", "passive218", "mute12", "rival218", "shadow"):
        require(a["cross"] == 0, "cross", m)
    if m in ("mute218","mute12","rival218"):
        require(a["reads"] == 0, "read", m)
    if m.endswith("217") or (m.endswith("218") and m!="rival218"):
        v = a["progress"]
        require(v["credited"]+v["unfinished"] == sum(v["offered"].values()), m, "offers")
        require(v["chosen"]["recall"]==a["reads"] and v["chosen"]["cross"]==a["cross"]
                ==v["abandoned"]+v["pending_check"]+v["verified"], m, "assignment")
        same(v["judgments"], a["double_miss"]+round(n*a["service"]))
        if m.endswith("218"):
            b = a["timing"]
            require(b["invited"]==v["offered"]["cross"]==b["completed"]+b["pending"]
                    and b["completed"]<=b["labels"]<=b["invited"]<=1+(n-1)//6
                    and b["authorized"]==a["cross"] and b["pending"]<=2, "labels", m)
            require(b["labels"]==b["natural"]+b["active_labels"] and
                    b["ontime"]+b["missing"]<=b["natural"], "arrival counts")
            if m in ("no_learning218","rare218","eager218","fixed218"):
                same(b["probability_shift"],0)
    return dict(gap=d, severe=high, longest=a["longest"])


def policy(directory, long):
    name, size, n = ("longrun",32,10_000) if long else ("main",48,T)
    rows, out = cohort(directory,name,2183000 if long else 2181000,size,2189511+long)
    policies = (ACTIVE,)+OUTSIDE+INSIDE+(() if long else DIAGNOSTIC)
    require(set(out["arms"])==set(policies) and out["steps"]==n and
            out["actions"]==len(rows)*len(policies)*n, "population")
    groups = defaultdict(list)
    archive = []
    for row in rows:
        arms = row["arms"]
        require(set(arms)==set(policies), "policies")
        require(all(arms["passive218"][k] == v for k,v in arms["passive217"].items()),
                "passive disagreement")
        archive.append({m:totals(m,a,n) for m,a in arms.items()})
        for m,a in arms.items():
            for scene in ("all",row["scene"]):
                groups[scene,m].append(a)
    require(out["passive_pairs_checked"] == len(rows), "passive copies")
    for (s,m),data in groups.items():
        block = out["means"][s][m]
        same(fmean(fmean(a["need"]) for a in data),block["gap"])
        same(sum(a["high"] for a in data)/(n*len(data)),block["severe"])
        for k in ("longest","cross","reads","paid","service","moves","fees","tokens"):
            same(fmean(a[k] for a in data),block[k])
        if long:
            for start,key in ((0,"first"),(8,"last")):
                cells = [a["periods"][i] for a in data for i in (start,start+1)]
                for orig,label in (("loss","gap"),("high","severe")):
                    same(fmean(x[orig] for x in cells)/1000,block[key][label])
    columns = ("gap","severe","longest") if long else ("gap","severe")
    sample = batches(size,2189991+long)
    verdict = defaultdict(list)
    for m in OUTSIDE+INSIDE:
        for metric in columns:
            # Compute S from integer differences across the entire five-scene block.
            scale = 5*n if metric=="severe" else 5
            vals = [fsum(a[ACTIVE][metric]-a[m][metric] for a in archive[i:i+5])/scale
                    for i in range(0,len(rows),5)]
            x = out["comparisons"][m][metric]
            _,hi = comparison(vals,sample,5*len(columns),x)
            # Exact ties of D use the stored per-world D (checked to 2e-12
            # above). Phase sums can differ in their final rounding bits.
            if metric=="gap":
                vals = [fsum(r["arms"][ACTIVE]["gap"]-r["arms"][m]["gap"]
                             for r in rows[i:i+5])/5 for i in range(0,len(rows),5)]
            require([x["lower"],x["equal"],x["higher"]] == [sum(y<0 for y in vals),
                    vals.count(0),sum(y>0 for y in vals)], "signs", name,m,metric)
            good = hi<0 if metric=="gap" else hi<=(.01 if metric=="severe" else 25)
            require(good==x["passed"],"gate",name,m,metric)
            verdict[m].append(good)
    passed = sum(sum(verdict[m]) for m in OUTSIDE)
    require(passed==out["external_passed"] and out["external_total"]==5*len(columns)
            and out["external_all"]==all(all(verdict[m]) for m in OUTSIDE),"primary criteria")
    require(out["mechanisms"]=={m:all(verdict[m]) for m in INSIDE},"mechanisms")
    print(name, "ticks",out["actions"],"passive agreement",len(rows),"external",passed,
          "of",out["external_total"],"mechanisms",out["mechanisms"],flush=True)
    return out


def hazards(seed,scene,n):
    """Exogenous blocked-site sets in action order. Hidden flags stay in this checker."""
    if scene=="clean":
        return [frozenset()]*n
    if scene in ("switch","burst"):
        rng = Random(f"alpha214/exogenous/{seed}")
        axis, polarity = rng.randrange(2), rng.randrange(2)
        shared = False
        output = []
        for i in range(n):
            z,u,_,_ = (rng.random() for _ in range(4))
            if scene=="burst":
                shared ^= z < (.053 if shared else .025)
                sites = SITES if u < (.76 if shared else .035) else ()
            else:
                period = i//281
                shift = 1-(axis+period)%2
                key = polarity ^ int(period>0)
                sites = (s for s in SITES if u<(.76 if ((s//5 >> shift)&1)==key else .035))
            output.append(frozenset(sites))
        return output
    require(scene in ("patch","outage"),"scene")
    rng = Random(("patch217/" if scene=="patch" else "independent216/")+str(seed))
    output = []
    while len(output)<n:
        if scene=="outage":
            stages = [((),95,134),(rng.sample(SITES,10),46,95),(SITES,12,31),((),96,132)]
        else:
            stages = [(rng.sample(SITES,rng.randint(4,14)),21,111),(SITES,5,42),
                      (rng.sample(SITES,rng.randint(3,12)),12,68),((),23,94)]
            rng.shuffle(stages)
        for stations,lo,hi in stages:
            output.extend([frozenset(stations)]*rng.randint(lo,hi))
    return output[:n]


def road_layout(order,rng):
    edges = [None]*20
    for i,room in enumerate(order):
        onward, back = order[(i+1)%len(order)], order[i-1]
        branch = rng.choice([k for k in order if k not in {room,onward,back}])
        moves = [onward,back,branch]
        rng.shuffle(moves)
        edges[room] = tuple(moves)
    return tuple(edges)


def calendar(seed,scene,steps):
    """Independently reconstruct the public time base from the archived numeric seed.

    Integer site = 5 * two-bit context + position within that context. A clock can
    be shared by any number of policies. Both the states and ticks are immutable.
    """
    doors = Random(f"map/stress/{seed}")
    rules = Random(f"rules/stress/{seed}")
    noise = Random(f"signals/stress/{seed}")
    rooms = list(SITES)
    doors.shuffle(rooms)
    initial = (rooms[0], tuple(rules.uniform(.11,.40) for _ in DRIFT), (0,)*20, 0)
    roles = list(range(5))*4
    rules.shuffle(roles)
    buttons = [4+rules.randrange(2) for _ in SITES]
    partner = rules.randint(1,3)
    growth = DRIFT
    mapping = road_layout(rooms[:10],doors)
    result = []
    for i,blocked in enumerate(hazards(seed,scene,steps)):
        if i==143:
            mapping = road_layout(rooms,doors)
        elif i and i%137==0:
            revised = list(mapping)
            for s in doors.sample(rooms[:10] if i<143 else rooms,8):
                a,b = doors.sample(range(3),2)
                options = list(mapping[s])
                options[a],options[b] = options[b],options[a]
                revised[s] = tuple(options)
            mapping = tuple(revised)
        if i and i%77==0:
            for s in rules.sample(SITES,3):
                buttons[s] = 9-buttons[s]
                if rules.random() < (.14 if (i//702)%2 else .86):
                    k = (s//5 ^ partner)*5 + s%5
                    buttons[k] = 9-buttons[k]
        if i and i%359==0:
            shuffled = rules.sample(SITES,10)
            roles0 = roles.copy()
            for j,s in enumerate(shuffled):
                roles[s] = roles0[shuffled[j-1]]
        if i and i%127==0:
            growth = tuple(x*rules.uniform(.72,1.8) for x in DRIFT)
        v = [noise.random() for _ in range(21)]
        helps = v[0]<.51 and v[13]<.84 and v[14]<.54
        result.append((mapping,tuple(buttons),tuple(roles),blocked,growth,v[15]<.18,helps,
                       .4+.17*v[16],v[17]<.136))
    return initial,tuple(result)


def physical(state,tick,i,cmd,tokens):
    """One zero-based tick. Return state, D, S, hit, closure, fee, intake, expenses."""
    s,d,cool,required = state
    roads,buttons,roles,blocked,drift,weather,helping,capacity,bad_meter = tick
    if not (type(cmd) is int and type(tokens) is int and 0<=cmd<=6 and
            0<=tokens<=256 and abs(required) in (0,cmd)):
        raise AssertionError(("illegal action or broken commitment",i,s,required,cmd,tokens))
    move = cmd in (1,2,3)
    press = cmd in (4,5)
    meter = cmd==6
    if (press or meter) and cool[s]>i:
        raise AssertionError(("unavailable site",s,i))
    hit = press and cmd==buttons[s] and s not in blocked
    closed = press and (hit or required<0)
    need = roles[s]
    intake = (0.,)*5
    if hit:
        amount = capacity*(.7 if need==4 and not helping else 1.)
        intake = intake[:need]+(amount,)+intake[need+1:]
        cool = cool[:s]+(i+9,)+cool[s+1:]
    fee = .0013*move+.003*press+.009*meter+.000012*tokens
    cost = (fee,.008*weather,0.,0.,.005*helping)
    new = tuple(min(1.,max(0.,a+b+c-u)) for a,b,c,u in zip(d,drift,cost,intake))
    where = roads[s][cmd-1] if move else s
    must = 0
    if meter:
        must = 9-buttons[s] if bad_meter else buttons[s]
    elif press and not closed:
        must = -(9-cmd)
    return ((where,new,cool,must),sum(new)/5,int(max(new)>=.75),int(hit),int(closed),fee,
            intake,cost)


def replay(path,ticks,offset,state,full=False):
    """Reconstruct every physical outcome, checking rolling limits separately."""
    n = T if full else 12
    sized = ("actions","closed","hit","high","reads","checks","tokens","losses","sites")
    require(all(len(path[k])==n for k in sized),"short path")
    require(set(path["checks"])<=set("012") and set(path["reads"])<=set("01"),"action flags")
    curve,ready = list(DRIFT),[.004]*5
    price = .018
    history = []
    for j,(cmd,tokens) in enumerate(zip(map(int,path["actions"]),path["tokens"])):
        i = offset+j
        before = state[1]
        require(state[0]==path["sites"][j],"location",i,state[0],path["sites"][j])
        if full:
            h = 2
            while h<6 and max(g+h*v for g,v in zip(before,curve))<.75-1.e-12:
                h += 1
            history.append((state,h,price))
        state,d,high,hit,closed,_,supply,cost = physical(state,ticks[i],i,cmd,tokens)
        same(d,path["losses"][j])
        require((high,hit,closed)==tuple(int(path[k][j]) for k in ("high","hit","closed")),
                "receipt differs",i)
        if full:
            price = .97*price+.006*sum(min(x,y) for x,y in zip(before,supply))
            for k,x in enumerate(state[1]):
                if 0<x<1:
                    observed=x-before[k]+supply[k]-cost[k]
                    if -.05<=observed<=.12:
                        err=observed-curve[k]
                        curve[k]+=err*(.105 if abs(err)<=max(.004,2*ready[k]) else .30)
                        curve[k]=max(0.,min(.10,curve[k]))
                        ready[k]=.88*ready[k]+.12*abs(err)
    return history


def limits(prefix,path):
    for key,token,maximum in (("checks","2",4),("reads","1",10),("actions","6",2)):
        old = prefix.get(key,"")
        x=old+path[key]
        require(all(x[max(0,i-32):i].count(token)<=maximum for i in range(len(old)+1,len(x)+1)),
                "allowance",key)
    starts=[i for i,v in enumerate(prefix.get("checks","")+path["checks"]) if v!="0"]
    require(all(j-i>=6 for i,j in zip(starts,starts[1:])),"overlapping checks")


def label(history,i):
    """At post-miss ticks the most recent failure is always at i-1."""
    origin=history["sites"][i]
    seen={origin}
    z=0.
    successful=False
    for t in range(i-1,max(-1,i-19),-1):
        s=history["sites"][t]
        if history["closed"][t]=="1" and s not in seen:
            seen.add(s)
            if history["hit"][t]=="1":
                successful=True
                z-=.55*2**((t+1-i)/11.)
            elif not successful:
                z+=1.47*2**((t+1-i)/11.)
    prob=1/(1+exp(-max(-2.75,min(2.75,z))))
    return ("global" if prob>=.72 else "local" if prob<=.32 else "unknown"),4*prob*(1-prob)


def first(path,tag):
    return next((j for j,(s,v) in enumerate(zip(path["sites"],path[tag]),1)
                 if s!=path["sites"][0] and v=="1"),13)


def smooth(events,anchor,strength):
    # Recreate the weighted CDF by summing past factual completions directly.
    mass=[(.965**j)/p for j,(p,_) in enumerate(reversed(events))]
    total=fsum(mass)+strength
    return [(prior*strength + fsum(w for w,(_,d) in zip(mass,reversed(events)) if d<=i))/total
            for i,prior in enumerate(anchor,1)]


def cdf_key(z,active):
    base=(active,z["active_route" if active else "route"])
    return base,base+(z["strategy"],z["label"]=="global")


def effective(base,z,bound):
    odds=(base/(1-base))*exp(max(-bound,min(bound,z)))
    return min(.9,max(.1,odds/(1+odds)))


def prediction(events,key):
    # Group shrinkage and outcomes conditional on the chosen action. Include
    # only records whose twelfth receipt precedes this decision.
    def stock(k):
        rows=list(reversed(events[k]))
        w=[.96**j for j in range(len(rows))]
        result=[fsum(w),fsum(v*y for v,(_,_,y) in zip(w,rows))]
        for arm in (False,True):
            joint=[(v,r) for v,(a,r,_) in zip(w,rows) if a==arm]
            result.extend((fsum(v for v,_ in joint), fsum(v*r for v,r in joint)))
        return result
    n,g,k0,y0,k1,y1=stock(key[0])
    m,s,a,u,b,v=stock(key)
    return dict(mass=m,q=(s+9*g/(15+n))/(m+9),m0=(u+6*y0/(6+k0))/(a+6),
                m1=(v+6*y1/(6+k1))/(b+6))


def timing(row,history,index,deadline,price,curves,residuals,account):
    z=row["timing"]
    require(z["start"]==index+1 and deadline==z["deadline"] and
            history["sites"][index]==z["origin"]!=z["target"] and
            history["closed"][index-1]=="1" and history["hit"][index-1]=="0",
            "cross invitation",index)
    fault,doubt=label(history,index)
    require(z["label"]==fault and row["ctx"]==["cross",fault,deadline<=3],"scope")
    same(doubt,z["uncertainty"])
    same(price,z["price"])
    def model(active):
        a,b=cdf_key(z,active)
        coarse=smooth(curves[a],ROADS[a[1]],6)
        return smooth(curves[b],coarse,7)
    yes,no=model(True),model(False)
    for name,y in (("road",ROADS[z["route"]]),("pool",smooth(curves["pool"],BASELINE,4)),
                   ("check_cdf",yes),("cdf",no)):
        require(len(z[name])==6 and sorted(z[name])==z[name] and z[name][0]==0
                and z[name][-1]<=1,"invalid distribution")
        for u,v in zip(y,z[name]):
            same(u,v)
    k=deadline-1
    diff=yes[k]-no[k]
    saved=fsum(yes[:k])-fsum(no[:k])
    signal=.7*diff+.3*saved/k
    urgency=.6+.2*(6-deadline)
    value=price*urgency*(1+doubt)*signal/2
    used=history["checks"][max(0,index-31):index].count("2")
    require(used<4,"capacity")
    reserve=account*used/(4-used)
    detour=price*(z["relative"]+.5*z["extra"])
    cost=reserve+detour
    prior=value-cost
    cls=(fault,deadline<=3,signal>.10,cost>.005)
    require(z["bucket"]==list(cls),"effect classification")
    weights=[.965**j for j in range(len(residuals[cls]))]
    total=fsum(v*w for v,w in zip(reversed(residuals[cls]),weights))
    mass=fsum(weights)
    offset=max(-.018,min(.018,total/(32+mass)))
    net=prior+offset
    p=effective(.24,60*net,4)
    pre=effective(.24,60*prior,4)
    for key,x in dict(due=no[k],due_gain=diff,saved=saved,gain=value,route_price=detour,
                      reserve=reserve,opportunity=cost,prior=prior,adjustment=offset,mass=mass,
                      net=net,p=p,p0=pre).items():
        same(x,z[key])
    same(row["p"],p)
    same(row["p0"],p)
    require(z["chosen"]==row["chosen"],"lost assignment")
    return .92*account+.08*max(0.,net)


def verify_history(row):
    h=row["history"]
    require(sha256(bytes(map(int,h["actions"]))).hexdigest()==row["actions_sha256"],"actions")
    initial,ticks=calendar(row["seed"],row["scene"],T)
    prior=replay(h,ticks,0,initial,True)
    limits({},h)
    trials={t["start"]-1:t for t in row["trials"]}
    require(len(trials)==len(row["trials"]) and sorted(trials)==list(trials)
            and set(trials)<=set(range(1,T)),"duplicate or unexpected trial")
    pairs={r["start"]-1:r for r in row["pairs"]}
    require([i for i in trials if i+12<=T]==[v["start"]-1 for v in row["pairs"]],"right censoring")
    coin=Random("IDDCD217/benefit/"+str(row["stream"]))
    curves=defaultdict(list)
    residuals=defaultdict(list)
    settled=defaultdict(list)
    account=0.
    grouped={k:[] for k in KINDS}
    censored=Counter()
    for i in range(T):
        # All learning here uses observed history, never a result from a branch.
        v=trials.get(i-6)
        if v and v["kind"]=="cross":
            observed={k:h[k][i-6:i] for k in ("closed","sites")}
            t=first(observed,"closed")
            active=v["chosen"]
            payload=(v["p"] if active else 1-v["p"],t)
            for key in cdf_key(v["timing"],active):
                curves[key].append(payload)
            if not active:
                curves["pool"].append(payload)
        v=trials.get(i-12)
        if v:
            for key in (v["kind"],tuple(v["ctx"])):
                settled[key].append((v["chosen"],v["reward"],v["gamma"]))
            if v["kind"]=="cross":
                z=v["timing"]
                residuals[tuple(z["bucket"])].append(v["gamma"]-z["prior"])
        entry=trials.get(i)
        category=entry["kind"] if entry else None
        selected=entry and entry["chosen"]
        require(h["checks"][i]==(("2" if selected else "1") if category=="cross" else "0")
                and h["reads"][i]==("1" if category=="recall" and selected else "0"),"call flags")
        if entry is None:
            continue
        state,deadline,price=prior[i]
        p=entry["p"]
        require(category in KINDS and .1<=p<=.9 and (coin.random()<p)==selected,"allocation")
        initial_gap=fsum(state[1])/5
        same(entry["initial"],initial_gap)
        pred=prediction(settled,tuple(entry["ctx"]))
        for key in pred:
            same(entry[key],pred[key])
        if category=="cross":
            account=timing(entry,h,i,deadline,price,curves,residuals,account)
        else:
            require(entry["timing"] is None and entry["p0"] in (.2,.6),"memory prior")
            same(p,effective(entry["p0"],68*pred["q"],2.7))
        if i not in pairs:
            require("reward" not in entry and "gamma" not in entry,"censored credit")
            censored[category]+=1
            continue
        pair=pairs[i]
        means=[]
        gammas=[]
        center=(1-p)*pred["m1"]+p*pred["m0"]
        prefix={k:h[k][max(0,i-31):i] for k in ("checks","reads","actions")}
        for arm,part in enumerate(("skip","launch")):
            path=pair[part]
            if arm==selected:
                require(all(path[k]==v[i:i+12] for k,v in h.items()),"factual fork",i)
            replay(path,ticks,i,state)
            limits(prefix,path)
            if category=="cross":
                require(path["checks"][:6]==str(arm+1)+"00000" and path["reads"][0]=="0"
                        and (not arm or path["actions"][0] in "123"),"cross overlap")
            else:
                require(path["checks"][0]=="0" and path["reads"][0]==str(arm),"recall arm")
            delay=first(path,"closed")
            require(path["arrival"]==delay<=path["successful"]==first(path,"hit"),"latency")
            if path["verified"]:
                require(category=="cross" and arm and delay<=7 and
                        path["sites"][delay-1]==entry["timing"]["target"],"false receipt")
            mean=fsum(path["losses"])/12
            same(mean,path["gap"])
            means.append(mean)
            reward=initial_gap-mean
            gamma=(reward-center)/(p if arm else p-1)
            same(gamma,path["gamma"])
            gammas.append(gamma)
            if arm==selected:
                same(reward,entry["reward"])
                same(gamma,entry["gamma"])
        delta=means[0]-means[1]
        same(delta,pair["delta"])
        same(delta,(1-p)*gammas[0]+p*gammas[1])
        grouped[category].append((entry,pair,delta,gammas[int(selected)]))
    return grouped,censored


def verify_cases(records,out,kind):
    require(out["pairs"]==len(records),"pair count")
    if not records:
        return
    x,p,d,_=zip(*records)
    for name,want in dict(actual=sum(row["chosen"] for row in x),
            positive=sum(v>0 for v in d),negative=sum(v<0 for v in d),neutral=d.count(0),
            benefit=fmean(max(0,v) for v in d),loss=fmean(max(0,-v) for v in d),
            moved=sum(z["skip"]["actions"][0]!=z["launch"]["actions"][0] for z in p),
            diverged=sum(z["skip"]["actions"]!=z["launch"]["actions"] for z in p),
            delta=fmean(d)).items():
        same(out[name],want)
    faster=[v for _,z,v,_ in records if z["launch"]["arrival"]<min(7,z["skip"]["arrival"])]
    require([out[k] for k in ("earlier","earlier_loss","earlier_gain")]==
            [len(faster),sum(y<0 for y in faster),sum(y>0 for y in faster)],"earliness")
    for part in ("skip","launch"):
        arms=[pair[part] for pair in p]
        for name,values in (("gap",[fmean(v["losses"]) for v in arms]),
                            ("severe",[v["high"].count("1")/12 for v in arms]),
                            ("lag6",[min(7,v["arrival"]) for v in arms]),
                            ("lag12",[v["arrival"] for v in arms]),
                            ("early",[fmean(v["losses"][:4]) for v in arms]),
                            ("late",[fmean(v["losses"][4:]) for v in arms]),
                            ("reads",[v["reads"].count("1") for v in arms]),
                            ("moves",[sum(t in "123" for t in v["actions"]) for v in arms]),
                            ("hits",[v["hit"].count("1") for v in arms]),
                            ("paid",[v["actions"].count("6") for v in arms]),
                            ("tokens",[sum(v["tokens"]) for v in arms])):
            same(fmean(values),out[part][name])
        for h in (6,12):
            require(sum(q["arrival"]<=h for q in arms)==out[part]["by"+str(h)]
                    and sum(q["successful"]<=h for q in arms)==out[part]["provided_by"+str(h)],
                    "success and closure",h)
        if kind=="cross":
            for key,name in (("arrival","ontime_"),("successful","ontime_success_")):
                require(out[name+part]==sum(a[key]<=r["timing"]["deadline"] for a,r in zip(arms,x)),
                        "decision deadlines")
    for label in ("early","late"):
        same(out[label+"_delta"],out["skip"][label]-out["launch"][label])
    same(out["delta"],(out["early_delta"]+2*out["late_delta"])/3)
    if kind=="cross":
        same(out["prior_price"],fmean(r["timing"]["opportunity"] for r in x))
        same(out["mean_abs_update"],fmean(abs(r["timing"]["p0"]-r["p"]) for r in x))
        same(out["mean_probability"],fmean(r["p"] for r in x))
        require(out["verified"]==sum(q["launch"]["verified"] for q in p) and
                out["same_target"]==sum(r["timing"]["target"]==r["timing"]["ordinary"] for r in x),
                "verified or already en route")


def brier(case,fixed=None):
    trial,q,_,_=case
    z=trial["timing"]
    h=fixed or z["deadline"]
    y=int(q["skip"]["arrival"]<=h)
    alt=int(q["launch"]["arrival"]<=h)
    probability=z["cdf"][h-1]
    checked=z["check_cdf"][h-1]
    return dict(model=(probability-y)**2,pool=(z["pool"][h-1]-y)**2,road=(z["road"][h-1]-y)**2,
                prediction=probability,observed=y,launch_observed=alt,
                launch_prediction=checked,launch_brier=(checked-alt)**2)


def brier_block(cases,table,fixed=None):
    require(table["n"]==len(cases),"Brier denominator")
    if cases:
        scores=[brier(x,fixed) for x in cases]
        for key in scores[0]:
            same(table[key],fmean(s[key] for s in scores))


def effects(batch):
    vals=defaultdict(float)
    if batch:
        entries,_,differences,gammas=zip(*batch)
        propensity=[x["p"] for x in entries]
        vals["delta"]=fsum(differences)
        vals["gamma"]=fsum(gammas)
        average=fmean(differences)
        vals["timing"]=fsum(v*(d-average) for v,d in zip(propensity,differences))
        if entries[0]["kind"]=="cross":
            vals["learning"]=fsum(d*(e["p"]-e["timing"]["p0"]) for e,d in zip(entries,differences))
    return vals


def value(directory):
    rows,out=cohort(directory,"value",2182000,32,2189513)
    require(out["factual_steps"]==len(rows)*T and out["steps"]==T,"horizon")
    sample=batches(32,2189993)
    by_kind={k:[] for k in KINDS}
    omitted=Counter()
    for r in rows:
        try:
            records,censor=verify_history(r)
        except Exception as err:
            raise AssertionError((r["seed"],r["scene"],str(err))) from err
        omitted.update(censor)
        for k in KINDS:
            by_kind[k].append(records[k])
    n=sum(len(batch) for series in by_kind.values() for batch in series)
    require(n==out["pairs"] and n*24==out["branch_steps"],"paired steps")
    n_effects=0
    for kind,series in by_kind.items():
        stats=out["results"][kind]
        require(omitted[kind]==stats["censored"],"censoring",kind)
        for scene in (*SCENES,"all"):
            cases=[c for r,batch in zip(rows,series) if scene in ("all",r["scene"]) for c in batch]
            verify_cases(cases,stats["table"][scene],kind)
        per_world=[effects(z) for z in series]
        names=("gamma","delta","timing")+(("learning",) if kind=="cross" else ())
        require(set(names)==set(stats["tests"]),"test count")
        for field in names:
            vals=[fsum(e[field] for e in per_world[i:i+5])*200/T for i in range(0,len(rows),5)]
            cell=stats["tests"][field]
            lo,_=comparison(vals,sample,7,cell)
            require((lo>0)==cell["passed"] and sum(e>0 for e in vals)==cell["positive"],field)
            n_effects+=cell["passed"]
    f=out["forecasts"]
    series=by_kind["cross"]
    all_cross=[x for group in series for x in group]
    brier_block(all_cross,f["deadline"])
    for h in range(1,7):
        brier_block(all_cross,f["fixed_horizons"][h-1],h)
    for h in range(2,7):
        part=[x for x in all_cross if x[0]["timing"]["deadline"]==h]
        brier_block(part,f["deadlines"][h-2])
    for k in range(5):
        part=[x for x in all_cross if min(4,int(5*x[0]["timing"]["due"]))==k]
        brier_block(part,f["reliability_fifths"][k])
    bins=[[brier(x) for b in series[i:i+5] for x in b] for i in range(0,len(rows),5)]
    sizes=list(map(len,bins))
    for baseline in ("pool","road"):
        # Difference of paired Brier scores first. Divide by the number of
        # invitations in the resampled seed blocks *after* reassembling them.
        delta=[fsum(v[baseline]-v["model"] for v in block) for block in bins]
        report=f["tests"][baseline]
        lo,_=comparison(delta,sample,2,report,sizes)
        require((lo>0)==report["passed"],"forecast verdict",baseline)
    print("paired",n,"decisions, cross",len(all_cross),"omitted",dict(omitted),
          "value criteria",n_effects,"of 7, Brier tests",f["tests"],flush=True)
    return out


def main():
    parser=ArgumentParser(description="Independent read-only Alpha 218 archive check")
    parser.add_argument("--dir",type=Path,default=ROOT)
    parser.add_argument("--only",choices=("main","longrun","value"))
    args=parser.parse_args()
    if args.only=="value":
        value(args.dir)
    elif args.only:
        policy(args.dir,args.only=="longrun")
    else:
        short=policy(args.dir,False)
        long=policy(args.dir,True)
        value(args.dir)
        necessary=short["external_all"] and long["external_all"]
        print("Primary gates", "passed, independent and engineering gates still required"
              if necessary else "failed, retain default")
        print("Passing mechanisms", [m for m in INSIDE if short["mechanisms"][m] and long["mechanisms"][m]])


if __name__=="__main__":
    main()
