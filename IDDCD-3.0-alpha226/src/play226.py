"""Compile all registered duration forks into one offline, auditable replay."""
from argparse import ArgumentParser
from base64 import b64encode, b64decode
from collections import Counter, defaultdict
from pathlib import Path
from struct import Struct
import json

from data219 import HERE, atomic, load_rows, save_rows, digest, jsonline

DATA = HERE/"replay226.jsonl.gz"
TEMPLATE = HERE/"player226.template.html"
OUTPUT = HERE.parent/"IDDCD-3.0-Alpha-226-replay.html"
TAG = "__TRIALS_226__"
WIRE = Struct("<HBI5B")
H = 192
ENDS = (12,48,192)
ARMS = ("stop1","stop12","wide12")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def encode(path,start,at,ticks):
    from check218 import physical
    buf = bytearray()
    codes,ss = [],[]
    for t,(word,flags,hidden) in enumerate(path,at):
        place = start[0]
        command,cost = word&7,(word>>3)&511
        start,_,high,hit,*_ = physical(start,ticks[t],t,command,cost)
        require(flags>>4==high+2*hit,"replay out of sync")
        # Exact severe bit and full planning mask. Need levels shown within
        # one half percentage point. Never score from these rounded values.
        buf.extend(WIRE.pack(command+(cost<<3)+(high<<12)+(hit<<13),
                             place,hidden,*((149 if x<.75 and round(x*200)==150 else round(x*200)) for x in start[1])))
        ss.append(high)
        codes.append(command)
    return b64encode(buf).decode("ascii"),[sum(ss[:n]) for n in ENDS],codes


def build(spec, record):
    from horizon224 import unpack
    from calendar226 import numeric, factors, CUT, N, BLOCK, OUTAGE
    from check218 import physical
    import duration226 as d
    import bench226 as b
    seed,pace,stream = spec
    state,ticks,signature,base = numeric(seed)
    require(signature==record["calendar"],"calendar signature")
    path = unpack(record["actions"],N-CUT)
    full = unpack(record["prefix"],CUT)+path
    plans = list(b.plans(record,path))
    choices = factors(seed)
    branches = {x["at"]-1:x for x in record["forks"]}
    scores = defaultdict(dict)
    for t,s,key,a,c,v in d.records(record["offers"],d.REUSE):
        if t-1 in branches:
            scores[t-1][s] = (d.TAGS[key],a,c,round(v,6))
    alarms = list(d.records(record["alarms"],d.ALARM))
    seen = {}
    changed = set()
    for t,(raw,flags,hidden) in enumerate(full):
        site = state[0]
        law = ticks[t][2]
        changed.update(s for s,k in seen.items() if k!=law[s])
        if t in branches:
            fork = branches[t]
            j = fork["batch"]
            family,width,_ = choices[j]
            onset = CUT+BLOCK*j+OUTAGE
            age = t-onset
            require(0<=age<BLOCK-OUTAGE,"intervention time")
            p = plans[t-CUT]
            packed,counts,base_cmd = encode(full[t:t+H],state,t,ticks)
            series,totals,first = [packed],[counts],[]
            for k in ARMS:
                arm = fork["branches"][k]
                wire,count,codes = encode(unpack(arm["actions"],H),state,t,ticks)
                require(count==arm["S"],"mismatched burden")
                series.append(wire)
                totals.append(count)
                first.append(next((i for i,(x,y) in enumerate(zip(codes,base_cmd,strict=True),1)
                                  if x!=y),0))
            latest = next((z for z in reversed(alarms) if onset<z[1]<=z[0]<=t),None)
            origin = None
            if latest:
                day,begin,last,s,old,new,stable,mixed,yes,no,age0,*prob = latest
                back = next((i for i in range(1,145) if ticks[begin+i-1][2][s]==old),None)
                origin = [s,begin,day,age0,back,[round(x,5) for x in prob[:5]]]
            versions = []
            for s in range(20):
                if p["released"]>>s&1:
                    real = ("wrong" if seen[s]!=law[s] else "returned" if s in changed else "intact")
                    versions.append([s, int(not(hidden>>s&1)), real, *scores[t][s]])
            require(versions and len(versions)==p["released"].bit_count(),"missing evidence")
            yield dict(seed=seed,case=family,pace=pace,block=j+1,at=t+1,
                       width=165 if family=="extended" else width,age=age,source=p["source"],
                       flags=p["rights"],before=p["before"].bit_count(),items=versions,
                       first=first,totals=totals,series=series,latest=origin)
        next_state,_,high,got,*_ = physical(state,ticks[t],t,raw&7,(raw>>3)&511)
        if got:
            seen[site] = law[site]
            changed.discard(site)
        state = next_state


def generate(dev):
    from calendar226 import EPOCHS
    from lab225 import readback
    import duration226 as d
    if dev:
        pairs = [json.loads((HERE/".runtime"/f"life{s}.json").read_bytes())
                 for s in range(32600200,32600204)]
        worlds = len(pairs)
        contrasts = {}
        fingerprint = "development"
    else:
        info = json.loads((HERE/"duration226.json").read_bytes())
        lock = d.check()
        jobs = d.specs()
        pairs = zip(jobs,readback(d.NAME,lock,jobs),strict=True)
        worlds = len(jobs)
        fingerprint = digest(HERE/"duration226.jsonl.gz")
        require(fingerprint==info["archive"] and info["lock"]==lock,"source error")
        contrasts = {k:[v["mean"],*v["interval"]] for k,v in info["contrasts"].items()}
    trials = [r for spec,record in pairs for r in build(spec,record)]
    if not dev:
        require(len(trials)==info["counts"]["triggers"],"missing trial")
    return [dict(archive=fingerprint,worlds=worlds,count=len(trials),
                 planned=worlds*EPOCHS,effects=contrasts),*trials]


def verify(rows):
    meta = rows[0]
    n = meta["count"]
    require(0<n==len(rows)-1<=meta["planned"],"row count")
    ids = set()
    effects = Counter()
    for item in rows[1:]:
        key = item["seed"],item["block"]
        require(key not in ids and item["items"],"missing or duplicate example")
        ids.add(key)
        codes,burden = [],[]
        for code in item["series"]:
            b = b64decode(code,validate=True)
            require(len(b)==H*WIRE.size,"replay size")
            buf = list(WIRE.iter_unpack(b))
            require(all((x&7)<7 and s<20 and k<(1<<20) and max(q)<=200 for x,s,k,*q in buf),
                    "record outside valid range")
            codes.append([x&7 for x,*_ in buf])
            burden.append([sum((x>>12)&1 for x,*_ in buf[:m]) for m in ENDS])
        require(len(burden)==4 and item["totals"]==burden,"burden tally")
        for i,name in enumerate(ARMS,1):
            where = next((j for j,(x,y) in enumerate(zip(codes[0],codes[i],strict=True),1) if x!=y),0)
            require(item["first"][i-1]==where,"bad divergence")
            for z,m in enumerate(ENDS):
                effects[name+"."+str(m)] += burden[0][z]-burden[i][z]
    if meta["archive"]!="development":
        require(len(meta["effects"])==len(ARMS)*len(ENDS),"incomplete comparisons")
        for k,(value,_,_) in meta["effects"].items():
            require(value==effects[k]/(meta["planned"]*int(k.split(".")[1])),"mismatched effect")


def render(rows):
    verify(rows)
    text = TEMPLATE.read_text("utf8")
    require(text.count(TAG)==1,"missing injection point")
    data = jsonline(rows).replace("<",chr(92)+"u003c")
    return text.replace(TAG,data).encode("utf8")


if __name__=="__main__":
    p = ArgumentParser(description="生成全部首次触发窗口的四路径交互回放。")
    p.add_argument("--dev",action="store_true")
    p.add_argument("--compile",action="store_true")
    p.add_argument("--out",type=Path,default=OUTPUT)
    opt = p.parse_args()
    if opt.dev and (opt.compile or opt.out==OUTPUT):
        p.error("开发样例需指定单独路径")
    if opt.compile:
        source = generate(False)
        verify(source)
        if DATA.exists():
            require(source==list(load_rows(DATA)),"replay data mismatch")
        else:
            save_rows(DATA,source)
    rows = generate(True) if opt.dev else list(load_rows(DATA))
    content = render(rows)
    if opt.out.exists():
        require(opt.out.read_bytes()==content,"choose a new output path")
    else:
        atomic(opt.out,lambda f:f.write(content))
    print(rows[0]["count"],digest(opt.out),opt.out)
