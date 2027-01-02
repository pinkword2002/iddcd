import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mind239 import Individual239
import bench227 as b
from lab225 import monitored, tick
from collections import Counter
from prior231 import SCOPE231
from nodes232 import pattern
from guard230 import restricted230
from choice228 import options
from world235 import losses
from words234 import simple
seen=set()
def report(issue,*info):
    if issue in seen:return
    print(issue,*info,flush=True)
    seen.add(issue)
def loss2(gaps,rates,first=None,second=None):
    s=c=0
    g=list(gaps)
    for t in range(1,13):
        for i,r in enumerate(rates): g[i]=g[i]+r
        for hit in (first,second):
            if hit and hit[0]==t:
                k=hit[1]
                g[k]=max(0.,g[k]-hit[2])
        g=[min(1.,q) for q in g]
        s+=max(g)>=.75
        c+=max(g)>=1.
    return s,c/12.
import world235
def lossprobe(gaps,rates,first=None,second=None):
    act=losses(gaps,rates,first,second)
    alt=loss2(gaps,rates,first,second)
    if act!=alt:report("loss_order",seed,scene,a.t+1,gaps,rates,first,second,act,alt)
    return act
world235.losses=lossprobe
with monitored() as tools:
    for i in range(20):
        seed=33890600+i
        scene=('split','relay','cycle','pair')[i%4]
        mode=('adaptive239','nofilter239')[(i//4)%2]
        a=Individual239(seed=seed,stream=seed,mode=mode)
        w,parts=b.prev.world(seed,scene,2240)
        for part in parts:
            for ii in range(part.count):
                before=a.t
                mark=tick(a,w,part,tools)
                if before<1024:continue
                b.permissions(a,mark)
                tr=a._report239
                q=a._report227
                when=(seed,mode,scene,before+1)
                if tr.get('comparisons'):
                    good=tr['verified_command']
                    plan=tr['plans'][tr['choice']]
                    if not good:report('mismatch',when,tr['choice'],mark[0]&7,plan)
                    if not good and tr['choice']!='reference':report('mismatch_changed',when,tr['choice'],mark[0]&7,plan)
                    if tr['choice']=='group' and set(tr['rule'])-set(tr['actual']):
                        report('group_opens',when,tr['rule'],tr['actual'],plan)
                    if tr['choice']=='local' and len(set(tr['rule'])^set(tr['actual']))>1:
                        report('multiple_removed',when,tr['rule'],tr['actual'],plan)
                    if plan['masked'] and tr['choice']!='reference':
                        report('masked',when,plan)
                    if tr['choice']=='group' and not q['released'] and tr.get('alternatives') and tr['rule'] and not tr['actual']:
                        report('group_opens_all',when,tr['rule'],tr['actual'])
                if q['released']:
                    cases={e['version'][0]:e for e in q['scores']}
                    rel=q["released"]
                    if not q["high"] and set(rel)<=set(a.wm.service) and all((tr['scope']>>a.wm.service[s][0])&1 for s in rel):
                        clean=restricted230(cases,rel,tr['scope'],a.wm.service,False,options('adaptive239'),{})
                        removed=restricted230(cases,rel,tr['scope'],a.wm.service,False,options('nofilter239'),{})
                        if clean==rel and removed==():report('nofilter_inverts',when,rel,tr['scope'])
                    if mode=='nofilter239' and any(row.get('delegate') and tr['scope']>>row['version'][1]&1 for row in cases.values()):
                        report('nofilter_delegate',when,tr['scope'],[(r['version'],r['delegate'],r['personal']) for r in cases.values()])
        print('checked',i,flush=True)
