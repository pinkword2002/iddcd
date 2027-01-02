import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kernel239 import Kernel239,study_id
from state215 import encode_state
from words234 import packet,simple
from hashlib import sha256
import journal215
p=Path('journal')
kw=dict(scene="pulses",seed=33890600)
print("study",study_id(),flush=True)
def sig(k):return sha256(encode_state(k.agent)).hexdigest()
with Kernel239(p,**kw) as k:
    k.run_until(1025)
    a=k.agent
    q=a.question239()
    print("before",a.t,q)
    a.hear239(q,a.t,"已经改卖其他物品",simple)
    e=k.step()
    assert 'public239' in e
    print("last",a.t,e['public239'],a.dialogue236.summary())
    saved = sig(k)
with Kernel239(p,**kw) as k:
    print("resume",k.agent.t,k.restored,k.agent.dialogue236.summary())
    assert sig(k)==saved
    while k.agent.t<1520 and k.agent.question239() is None:k.step()
    a=k.agent
    q=a.question239()
    e=k.issue_with_testimony(q,a.t,*packet("照旧",simple))
    print('issue',e.get('public239'))
    assert e['public239'][-1]=='Y'
    h=a.dialogue236.summary()
with Kernel239(p,**kw) as k:
    assert k.issue()==e and k.agent.dialogue236.summary()==h
    effect=k.execute()
    print('intent OK')
with Kernel239(p,**kw) as k:
    assert k.issue()==e and k.execute()==effect and k.agent.dialogue236.summary()==h
    k.settle(effect)
    saved=sig(k)
    print('effect OK')
with Kernel239(p,**kw) as k:
    assert sig(k)==saved
    for i in range(115):
        q=k.agent.question239()
        if q:k.issue_with_testimony(q,k.agent.t,*packet("还没",simple))
        k.step()
    print("before rebuild",k.agent.t,k.agent.dialogue236.summary())
    saved=sig(k)
with Kernel239(p,**kw,rebuild=True) as k:
    assert sig(k)==saved
    print("rebuild all OK",k.agent.t,saved)
