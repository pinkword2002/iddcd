import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kernel239 import study_id
from world235 import losses
from mind239 import Individual239
import bench227 as b
from lab225 import monitored,tick
print("study",study_id())
g=(0.591312312722419,1.,0.11935031586051095,0.07876640424172839,0.)
r=(0.023944120998323434,0.020433060925543957,0.017948179373033047,0.013127729409159782,0.010792497425649604)
first=(2,1,.4)
second=(4,0,.5289400216217744)
assert losses(g,r,first,second)==(5,1/12)
print("corrected projection",losses(g,r,first,second))
seed=33890601
a=Individual239(seed=seed,stream=seed)
w,parts=b.prev.world(seed,"relay",2240)
with monitored() as tools:
    for p in parts:
        for i in range(p.count):
            mark=tick(a,w,p,tools)
            if a.t<=1024:continue
            b.permissions(a,mark)
            q=a._report239
            if q.get("comparisons"):
                assert q["verified_command"]
            if a.t==1604 or q.get("choice")=="local" and len(set(q["actual"])-set(q["rule"]))>1:
                print("step",a.t,q["choice"],"rule",q["rule"],"actual",q["actual"])
                if q["choice"]=="local" and len(set(q["actual"])-set(q["rule"]))>1:
                    print("verified: batch of local restrictions",len(set(q["actual"])-set(q["rule"])))
                    raise SystemExit
