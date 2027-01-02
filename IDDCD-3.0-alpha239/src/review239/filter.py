import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kernel239 import study_id
from mind239 import Individual239
from inherit231 import Returns231
from choice228 import options
from guard230 import restricted230
from bench227 import prev,permissions
from lab225 import tick, monitored
from unittest.mock import patch
print("study",study_id())
def broken(*args,**kwargs):raise RuntimeError("231 unexpectedly accessed")
seed=33890602
a=Individual239(seed=seed,stream=seed,mode='nofilter239')
w,parts=prev.world(seed,"split",2240)
with monitored() as tools, patch.object(Returns231,'scope',broken),patch.object(Returns231,'receive',broken):
    for p in parts:
        for i in range(p.count):
            mark=tick(a,w,p,tools)
            if a.t==1024:
                try:a.configure239("adaptive239")
                except RuntimeError:print("blocked incompatible prefix")
                else:raise RuntimeError("crossing prefix")
            if a.t>1024:
                permissions(a,mark)
                assert a._report239.get("scope",31)==31
assert a.cells232.n["visits"]>0 and a.cells232.n["consult"]>0 and not a.return231.events
assert all(k[2] is True for k in a.cells232.pool)
print("nofilter239 2240 steps OK")
row=dict(persistent=(.8,),mixed=False)
assert restricted230({0:row},(0,),0,{0:(1,)},False,options('nofilter239'),{})==(0,)
print("no weak case no auto restriction OK")
