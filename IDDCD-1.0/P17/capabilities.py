"""P17. Reuse M1 3 x 320 paired synthetic contexts. Study interval is period 2.
Teacher observes an independent performance block; genuine acknowledgment and receipt 
on meeting both criteria are stipulated in the main example, not inferred from scores.
"""
from stage16 import m1
from copy import deepcopy
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
import json
P=json.loads((Path(__file__).resolve().parents[1] / 'M1' / 'protocol.json').read_text(encoding='utf-8'))
CFG=m1.Config(**P['config'])
SEEDS=range(P['seed_start'],P['seed_start']+P['n_seeds'])
def replay(w):
    a=m1.Agent(w.needs)
    m1.offline(a,w.archive,'dynamic',CFG,0,w.random[0])
    x,y=w.service
    a.feedback=tuple(float(np.mean(a.predict(x,k)==y[:,k])) if a.stored[k] else 0.0 for k in range(2))
    a.needs=tuple(min(1.,max(0.,n+CFG.drift-CFG.relief*s)) for n,s in zip(a.needs,a.feedback))
    before=deepcopy(a)
    m1.offline(a,w.archive,'dynamic',CFG,1,w.random[1])
    expected,_=m1.learn(w,'dynamic',CFG)
    assert expected==a
    return before,a
def hidden(w,skip=0):
    previous={tuple(t) for a in [w.archive.x.reshape(-1,8),w.service[0]] for t in a}
    ids=[]
    x,y=w.test
    for i,u in enumerate(x):
        if tuple(u) not in previous:
            previous.add(tuple(u))
            ids.append(i)
    assert len(ids)>=96
    ix=ids[:96] if skip==0 else ids[-96:]
    assert len(set(map(tuple,x[ix])))==96
    return x[ix],y[ix],len(ids)
def evaluate(agent,x,y):
    pred=np.column_stack([agent.predict(x,k) for k in range(3)])
    scores=(pred==y).reshape(3,32,3).mean(1)
    stored=np.array([r is not None for r in agent.stored])
    return stored,scores
def study():
    rows=[]
    for wname in P['worlds']:
        for seed in SEEDS:
            w=m1.make_world(seed,wname)
            pre,post=replay(w)
            x,y,n=hidden(w)
            b,s=evaluate(pre,x,y)
            a,r=evaluate(post,x,y)
            for k in range(3):
                if b[k]:
                    assert pre.stored[k]==post.stored[k] and (s[:,k]==r[:,k]).all()
            rows.append((wname,seed,b,s,a,r,n))
    return rows
def summary(rows,grade=.7,cap=.7,include_joint=True,exam=0,require_gain=False):
    counts=defaultdict(Counter)
    for name,seed,b,s,a,r,n in rows:
        pre=b&(np.delete(s,exam,axis=0)>=cap).all(0)
        post=a&(np.delete(r,exam,axis=0)>=cap).all(0)
        k=3 if include_joint else 2
        gain=bool((post[:k]&~pre[:k]).any())
        assert not (pre[:k]&~post[:k]).any()
        # two needed observations: teacher watches performance on both; student receives genuine praise.
        passes=bool((r[exam,:2]>=grade).all())
        teacher_goal=passes
        sincere=passes
        got_it=True
        student_goal=bool(passes and sincere and got_it)
        # These contribution links are stipulated in this simulation.
        realization=m1.scope_event('TS',{'T':teacher_goal,'S':student_goal},{('S','T'):1,('T','S'):1},strict=True)
        assert realization==passes
        if require_gain:realization=realization and gain
        counts[name][realization,gain]+=1
        counts['all'][realization,gain]+=1
    return counts
def report(rows):
    print('N',len(rows),'distinct unseen range',min(x[-1] for x in rows),max(x[-1] for x in rows))
    print('joint included',dict(summary(rows)))
    print('two only',dict(summary(rows,include_joint=False)))
    print('new goal',dict(summary(rows,require_gain=True)))
    for a,b in ((.6,.7),(.8,.7),(.7,.6),(.7,.8),(.65,.65),(.75,.75)):
        print('grade, cap',a,b,summary(rows,a,b)['all'])
    for exam in (1,2):print('swap exam',exam,summary(rows,exam=exam)['all'])
    print('new/known examples')
    keys=Counter()
    for wn,seed,b,s,a,r,n in rows:
        if wn!='aligned':continue
        pre=b&(s[1:]>=.7).all(0)
        post=a&(r[1:]>=.7).all(0)
        gain=bool((post&~pre).any())
        good=bool((r[0,:2]>=.7).all())
        key=(good,gain)
        if keys[key]:continue
        if good and not gain and not all(pre[:2]):continue
        if not good and gain and not any((post&~pre)[:2]):continue
        keys[key]+=1
        print(key,wn,seed,pre,post,'exam',r[0,:2],'transfer',r[1:])
if __name__=='__main__':report(study())
