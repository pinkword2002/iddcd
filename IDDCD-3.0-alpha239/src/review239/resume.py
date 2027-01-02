import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kernel239 import Kernel239
from words234 import simple
p=Path('journal')
kw=dict(scene="pulses",seed=33890600)
with Kernel239(p,**kw) as k:
    while k.agent.t<2240:
        a=k.agent
        q=a.question239()
        if q and a.t%64!=63:
            print("before",a.t,q)
            a.hear239(q,a.t,"已经改卖其他物品",simple)
            e=k.step()
            print("last",a.t,e['permission239'].get("peer"),a.dialogue236.summary())
            break
        k.step()
print('reopening')
with Kernel239(p,**kw) as k: print("resume",k.agent.t,k.restored,k.agent.dialogue236.summary())
