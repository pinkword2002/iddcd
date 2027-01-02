"""Post hoc accounting of the 36 received answers. No new model calls."""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from live234.run import FIRST, LIMIT, N, check, message, origin, move
from data219 import digest, jsonline
from lab225 import clone, monitored, require, tick
from words234 import accepted
from horizon224 import pack


def assess(state,event,tools):
    t=event["step"]-1
    move(state,tools,t)
    a=state["a"]
    q=a.question239()
    code=event["code"]
    require(a.t==t and q and jsonline(q)==jsonline(event["question"]),"changed question")
    text,label=message(state,q)
    stamp=accepted(text)
    require(stamp==event["text_id"] and label==event["label"],"changed testimony")
    u,v=clone(a,state["w"])
    b=a.dialogue236.summary()
    a.accept239(q,t,stamp,code)
    u.accept239(q,t,stamp,"U")
    result=Counter()
    path=[]
    for i,part in enumerate(state["parts"][t:t+48]):
        mark=tick(a,state["w"],part,tools)
        other=tick(u,v,part,tools)
        path.append(other)
        state["path"].append(mark)
        p,r=a._report239,u._report239
        if i<12:
            named=q[0] in dict(p.get("peer",()))
            result["weighted"]+=named
            result["weighted_with_plans"]+=named and bool(p.get("plans"))
            result["weighted_with_comparison"]+=named and bool(p.get("comparisons"))
        for key in ("plans","comparisons","choice","actual"):
            result["different_"+key]+=p.get(key)!=r.get(key)
        result["command_changed"]+=(mark[0]&7)!=(other[0]&7)
    require(pack(path)==event["comparison"] and
            bool(result["command_changed"])==event["action_changed"],"unexpected behavior")
    z=a.dialogue236.summary()
    for key in ("tested","expired","consulted","informative","blocked"):
        result[key]=z[key]-b[key]
    require(result["tested"]+result["expired"]==int(code in "YN") and not z["live"],
            "not all claims resolved")
    require(result["weighted"]+result["blocked"]==result["consulted"],"weight count")
    return dict(step=t+1,code=code,counts=dict(result))


def run():
    summary=json.loads((ROOT/"summary.json").read_bytes())
    require(summary["seal"]==check() and summary["detail"]==digest(ROOT/"runs.json"),
            "live archive mismatch")
    raw=json.loads((ROOT/"runs.json").read_bytes())
    count=Counter()
    rows=[]
    with monitored() as tools:
        for i,s in enumerate(raw):
            require(FIRST+i==s["seed"],"world order")
            state=origin(i)
            for event in s["events"]:
                row=assess(state,event,tools)
                rows.append(dict(seed=s["seed"],**row))
                count.update(row["counts"])
            move(state,tools,LIMIT)
            require(pack(state["path"])==s["trace"],"changed natural path")
        require(sum(tools[1][k] for k in ("normal","familiar","direct"))==N*LIMIT+48*len(rows),"path length")
    totals=dict(sorted(count.items()))
    data=dict(runs=summary["detail"],events=rows,ticks=totals,covered={
        k:sum(r["counts"][k]>0 for r in rows) for k in totals})
    raw=(jsonline(data)+"\n").encode()
    target=ROOT/"trace.json"
    if not target.exists():
        with target.open("xb") as f:f.write(raw)
    require(target.read_bytes()==raw,"changed diagnosis")
    print(totals,data["covered"])

if __name__=="__main__":
    run()
