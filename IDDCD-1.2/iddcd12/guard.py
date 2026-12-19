"""Fresh coupled control, purposefully misspecified control, and guard cost."""
from pathlib import Path
import numpy as np
from .rules import Environment,Pathway,RuleBank,approved
from .state import interval
from .study import save_csv


def risk(out,blocks=20,n=256):
    rows=[]
    for i in range(blocks):
        for case,k,f in [('pair',2,.05),('triple',3,.05),('noisy',2,.15),('null',2,.5),('biased',2,.5)]:
            w=Environment(n,88200+i,k,f)
            bias=np.random.default_rng(128200+i).random((n,32))<.8
            for pick in ['random','disagreement']:
                r=RuleBank(n,Pathway(pick))
                ever=np.zeros(n,bool)
                for t in range(32):
                    ix=r.choose(w.offer(r.seen),np.full(n,2))
                    guess=r.predict(ix)
                    y=w.evaluate(r.seen,ix,guess)
                    if case=='biased':y=(guess>0)==bias[:,t]
                    r.update(ix,guess,y,np.ones(n,bool))
                    ok=approved(r)
                    ever|=ok
                    if t+1 in (20,24,32):
                        hits=okhits=0
                        if case not in ('biased','null'):
                            hits=int(np.sum(w.transfer(r)==1))
                            okhits=int(np.sum(w.transfer(r,recall=ok)==1))
                        rows.append(dict(case=case,pick=pick,step=t+1,seed=88200+i,n=n,
                           issued=int(r.licensed.sum()),approved_now=int(ok.sum()),approved_ever=int(ever.sum()),
                           passed=hits,approved_passed=okhits))
    save_csv(out/'guard_blocks.csv',rows)
    summary=[]
    for c in ('pair','triple','noisy','null','biased'):
        for t in (20,24,32):
            for pick in ['random','disagreement']:
                a=[r for r in rows if r['case']==c and r['step']==t and r['pick']==pick]
                result={k:sum(r[k] for r in a) for k in ('n','issued','approved_now','approved_ever','passed','approved_passed')}
                effect=interval([(r['approved_passed']-r['passed'])/n for r in a])
                if c in ('null','biased'):
                    result.update(passed='',approved_passed='')
                    effect.update(mean='',low='',high='')
                summary.append(dict(case=c,pick=pick,step=t,**result,loss=effect['mean'],
                                    low=effect['low'],high=effect['high']))
    save_csv(out/'guard.csv',summary)
    return summary


def robust_test(out,blocks=20,n=256):
    from .rules import robust_approved
    rows=[]
    for i in range(blocks):
        for case,q in [('pair',None),('noisy',None),('fair',.5),('biased',.8),('extreme',.95)]:
            w=Environment(n,99300+i,2,.15 if case=='noisy' else .05)
            bias=np.random.default_rng(139300+i).random((n,32))
            r=RuleBank(n)
            old=np.zeros(n,bool); new=np.zeros(n,bool)
            for t in range(32):
                ix=r.choose(w.offer(r.seen),np.full(n,2))
                guess=r.predict(ix)
                y=w.evaluate(r.seen,ix,guess) if q is None else (guess>0)==(bias[:,t]<q)
                r.update(ix,guess,y,np.ones(n,bool))
                old_ok=approved(r)
                new_ok=robust_approved(r)
                old|=old_ok
                new|=new_ok
                if t+1 in (20,24,32):
                    hits=first=second=''
                    if q is None:
                        hits=int(np.sum(w.transfer(r)==1))
                        first=int(np.sum(w.transfer(r,recall=old_ok)==1))
                        second=int(np.sum(w.transfer(r,recall=new_ok)==1))
                    rows.append(dict(case=case,step=t+1,seed=99300+i,n=n,issued=int(r.licensed.sum()),
                        old_ever=int(old.sum()),new_ever=int(new.sum()),passed=hits,
                        old_passed=first,new_passed=second))
    save_csv(out/'robust_blocks.csv',rows)
    summary=[]
    for c in ('pair','noisy','fair','biased','extreme'):
        for t in (20,24,32):
            a=[r for r in rows if r['case']==c and r['step']==t]
            result={k:(sum(r[k] for r in a) if a[0][k]!='' else '') for k in list(rows[0])[3:]}
            summary.append(dict(case=c,step=t,**result))
    save_csv(out/'robust.csv',summary)
    return summary
