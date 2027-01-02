import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kernel239 import study_id
from mind239 import Individual239
from bench227 import prev,permissions
from lab225 import tick,monitored
print("study",study_id())
seed=33890616
a=Individual239(seed=seed,stream=seed)
w,parts=prev.world(seed,"split",2240)
with monitored() as tools:
    for p in parts:
        for i in range(p.count):
            mark=tick(a,w,p,tools)
            if a.t<=1024:continue
            permissions(a,mark)
            q=a._report239
            if a.t==1266:
                print(a.t,q["choice"],q["rule"],q["actual"],a._report227["baseline"])
                assert q["choice"]=="group" and set(q["actual"])==set(a._report227["baseline"])
                print("fallback exposes",len(set(q["rule"])-set(q["actual"])))
                raise SystemExit
