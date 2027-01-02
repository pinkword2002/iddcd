import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kernel239 import study_id
from mind239 import Individual239
from prev212 import _site212
from guard230 import restricted230
from choice228 import options
from world221 import World221
from words234 import simple
from state215 import encode_state,decode_state
print("study",study_id())
a=Individual239()
w=World221(33890600,'pulses')
sent=0
for i in range(2240):
    q=a.question239()
    if q and not sent:
        s,stamp,k=q
        alias=((int(s[0]),bool(s[1]),float(s[2])),stamp,k)
        assert alias==q and not _site212(alias[0])
        try:a.hear239(alias,a.t,"昨天在",simple)
        except (ValueError,TypeError):print("alias rejected")
        else:print("alias accepted",a.t,q,alias,a.dialogue236.history[-1])
        sent=1
    cmd=a.decide(w.public,w.gaps)
    r=w.step(cmd,a.last["tokens"])
    a.receive(r)
    if a.cal229.jobs:
        print("pending before freeze",a.t,a.cal229.summary())
        v=decode_state(encode_state(a))
        v.freeze()
        print("pending after freeze",v.t,v.cal229.summary())
        break
e={0:dict(persistent=(.8,),mixed=False),1:dict(persistent=(.9,),mixed=False)}
for mode in ('adaptive239','noemergency239','alpha228'):
    for high in (False,True):
        print(mode,high,restricted230(e,(0,1),31,{0:(1,),1:(2,)},high,options(mode),{}))
