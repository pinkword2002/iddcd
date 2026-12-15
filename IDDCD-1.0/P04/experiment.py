"""Reproducible P4 experiments. No participant data or training services."""
from dataclasses import replace,asdict
from pathlib import Path
from statistics import mean,median
from itertools import product
import csv,sys,json,math
from insight import decisive,accumulation,redundancy,verify_examples
from growth import (Adapt,Case,Policy,PAIRS,PHI,TRAIN,TEST,order,h,choice,label,
   track,analytic,limit,harmonic,dot,k2,apply,fit,best,evaluate,pair_score,full_accuracy,render_rule)

SEEDS=24
FAST=Adapt(.85,.65)
BASE=Policy()
POLICIES={'fail':BASE,'pressure':replace(BASE,trigger='pressure'),
          'fast_fail':replace(BASE,adaptation=FAST),
          'fast_pressure':replace(BASE,trigger='pressure',adaptation=FAST),
          'tolerant':replace(BASE,errors_allowed=1)}
CONDITIONS={'fixed':Adapt(0.,0.),'only_c':Adapt(.4,0.),'joint':Adapt(),
        'fast':FAST,'partial':Adapt(target=.8),'shortage':Adapt(residual=.8)}

def adapt_outputs():
    rows=[];summary=[]
    for name,a in list(CONDITIONS.items())+[('harmonic',None)]:
        seq=track(1000,a) if a else harmonic(1000)
        err=0.
        for r in seq:
            j=r['event']
            if a:err=max(err,abs(analytic(a,j)-r['stock']))
            if j<=32 or j in (50,100,200,500,1000):
                rows.append(dict(condition=name,**{k:r[k] for k in ['event','c','e','pressure','growth','stock']}))
        lim=limit(a) if a else math.inf
        summary.append(dict(condition=name,stock10=next(z['stock'] for z in rows if z['condition']==name and z['event']==10),
                            stock100=next(z['stock'] for z in rows if z['condition']==name and z['event']==100),
                            stock1000=r['stock'],growth1000=r['growth'],limit=lim if math.isfinite(lim) else 'unbounded',
                            analytic_residual=err if a else None))
    return rows,summary

def trace0():
    c=Case();seq=c.history()
    learner,log=fit(seq,log=True)
    for i,r in enumerate(log,1):
        hst=seq[:i];scores=pair_score(hst)
        m,_=fit(hst)
        r['unprompted']=evaluate(m,c)
        r['best_pair_probe']=sum(apply(best(scores),x)==label(x,c.key,c.sign) for x in TEST)/32
        r['all_pairs']=full_accuracy(scores,c)
        r['replay_same_score']=int(all(dot(scores,PHI[x])==sum(y*k2(x,z) for z,y in hst) for x in TEST))
    moment=learner.promotions[0]
    perturbed=[]
    for name,z in [('prefix',seq[:moment-1]),('moment',seq[:moment]),
                   ('last_only',seq[moment-1:moment]),
                   ('omitted',seq[:moment-1]+seq[moment:]),
                   ('flipped',seq[:moment-1]+((seq[moment-1][0],-seq[moment-1][1]),)),
                   ('full',seq)]:
        model,_=fit(z)
        perturbed.append(dict(condition=name,n=len(z),activation=model.promotions[0] if model.promotions else None,
             learned=render_rule(model.rule),score=evaluate(model,c)))
    return log,perturbed

def run_task(case):
    seq=case.history()
    record=dict(key=case.key,rule=render_rule((case.key,case.sign)),sign=case.sign,seed=case.seed,noise=case.noise,
                n_flips=sum(label(x,case.key,case.sign)!=y for x,y in seq))
    m,rows=fit(seq,BASE,log=True)
    # Countermodel: all pair features available from the beginning.
    cashed,cachelog=fit(seq,replace(BASE,cached=True),log=True)
    compare=['action','phase','proposal','active','feedback']
    record['cached_disagreement']=sum(any(r[k]!=q[k] for k in compare) for r,q in zip(rows,cachelog))
    record['work_deferred']=m.work
    record['work_cached']=cashed.work
    for name,p in POLICIES.items():
        model=m if name=='fail' else fit(seq,p)[0]
        record[name]=evaluate(model,case)
        record[name+'_first']=model.promotions[0] if model.promotions else None
        record[name+'_exact']=int(model.rule==(case.key,case.sign))
        record[name+'_misses']=model.misses
        record[name+'_open']=model.opens[0] if model.opens else None
    scores=pair_score(seq)
    record['full']=full_accuracy(scores,case)
    record['fixed_best']=sum(apply(best(scores),x)==label(x,case.key,case.sign) for x in TEST)/len(TEST)
    # The held-out input never occurs in the training set; lookup defaults to +1.
    record['lookup']=sum(1==label(x,case.key,case.sign) for x in TEST)/len(TEST)
    record['single']=evaluate(fit(seq,replace(BASE,trigger='never'))[0],case)
    # Train on the initial environment, then silently reverse its mapping.
    if case.noise==0.:
        changed=replace(case,sign=-case.sign,seed=case.seed+SEEDS)
        later=changed.history()
        frozen,_=fit(later,learner=m)
        flex,_=fit(seq,replace(BASE,reset_after=3))
        flex,_=fit(later,learner=flex)
        record['reversed_fixed']=evaluate(frozen,changed)
        record['reversed_rebuild']=evaluate(flex,changed)
        record['n_resets']=len(flex.resets)
    else:
        record.update(reversed_fixed=None,reversed_rebuild=None,n_resets=None)
    return record

def summarize(records):
    by_noise=[]
    for v in (0.,.1,.2):
        zz=[r for r in records if r['noise']==v]
        d=dict(noise=v,n=len(zz))
        for name in list(POLICIES)+['full','fixed_best','lookup','single']:
            d[name]=mean(x[name] for x in zz)
            if name in POLICIES:
                early=[x[name+'_first'] for x in zz if x[name+'_first'] is not None]
                d[name+'_median']=median(early) if early else None
                d[name+'_promoted']=len(early)
                d[name+'_exact']=sum(x[name+'_exact'] for x in zz)
        for name in ['work_deferred','work_cached','fail_misses','n_flips']:d[name]=mean(x[name] for x in zz)
        d['cached_disagreement']=sum(x['cached_disagreement'] for x in zz)
        d['fast_same']=sum(x['fast_fail_first']==x['fail_first'] and x['fast_fail']==x['fail'] for x in zz)
        if v==0:
            for name in ['reversed_fixed','reversed_rebuild','n_resets']:d[name]=mean(x[name] for x in zz)
        else:d.update(reversed_fixed=None,reversed_rebuild=None,n_resets=None)
        by_noise.append(d)
    return by_noise

def ruleless():
    # Independent pseudo-random labels. No hidden pair relation is built into the generator.
    rows=[]
    for seed in range(240):
        y={x:1 if h('null/%d/%s'%(seed,x))%2==1 else -1 for x in TRAIN+TEST}
        train=[(x,y[x]) for x in order(seed)]
        d=dict(seed=seed)
        for k in ['fail','tolerant']:
            mdl,_=fit(train,POLICIES[k])
            d[k+'_adopt']=int(mdl.rule is not None)
            d[k+'_test']=sum(mdl.act(x)==y[x] for x in TEST)/len(TEST)
        rows.append(d)
    return rows
def gate_grid():
    rows=[]
    for ec,ee in product([.1,.2,.4,.6,.8,1.],repeat=2):
        a=Adapt(ec,ee)
        bound=(limit(a)-100)/20
        for threshold in (2,4,6,8):
            seq=list(track(32,a))
            n=next((s['event'] for s in seq if (s['stock']-100)/20>=threshold-1e-12),None)
            rows.append(dict(eta_c=ec,eta_e=ee,threshold=threshold,signal_ceiling=bound,
                             trigger_by_32=n,strictly_impossible=int(bound<threshold-1e-10)))
    return rows
def stress():
    # Matched 6 orders x 30 signed relations per design setting, no test feedback.
    rows=[]
    for noise,hold,budget in product([0.,.1],[2,4,6],[2,4,8]):
        p=replace(BASE,hold=hold,budget=budget)
        scores=[];exact=[];times=[];false=[]
        for key,s,seed in product(range(15),(-1,1),range(6)):
            c=Case(key,s,seed,noise)
            m,_=fit(c.history(),p)
            scores.append(evaluate(m,c));exact.append(m.rule==(key,s))
            if m.promotions:times.append(m.promotions[0])
            false.append(m.rule is not None and m.rule!=(key,s))
        rows.append(dict(noise=noise,hold=hold,budget=budget,n=len(scores),score=mean(scores),
            exact=sum(exact),wrong=sum(false),no_promotion=len(scores)-len(times),
            median_when_promoted=median(times) if times else None))
    return rows
def retention_probe():
    """Separate probe before any pair rule is used. Read-only access to recent raw events.
    Keep precomputed scores intact. Force an immediate choice by highest absolute correlation.
    """
    rows=[]
    delayed=replace(BASE,trigger='never')
    for key,s,seed in product(range(15),(-1,1),range(SEEDS)):
        case=Case(key,s,seed)
        history=case.history()[:12]
        left,t1=fit(history,delayed,log=True)
        right,t2=fit(history,replace(delayed,cached=True),log=True)
        assert [r['action'] for r in t1]==[r['action'] for r in t2]
        assert left.cached is None and right.cached==pair_score(left.history)
        assert not left.opened and not right.opened
        for k in (1,2,4,6,8,10,12):
            # Both programs only have the last k raw entries available to the probe.
            raw_left=left.history[-k:]
            raw_right=right.history[-k:]
            assert raw_left==raw_right
            x=best(pair_score(raw_left))
            y=best(right.cached)
            def correct(rule):
                return mean(apply(rule,z)==label(z,key,s) for z in TEST)
            rows.append(dict(key=key,sign=s,seed=seed,kept=k,deferred_rule=render_rule(x),
                             cached_rule=render_rule(y),deferred_acc=correct(x),cached_acc=correct(y)))
    return rows
def write(dest,name,rows):
    with (dest/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader()
        for row in rows:w.writerow({k:format(v,'.12g') if isinstance(v,float) else v for k,v in row.items()})
def run(dest):
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    ar,asum=adapt_outputs()
    trace,critical=trace0()
    cases=[run_task(Case(key,sign,seed,noise)) for noise,key,sign,seed in product([0.,.1,.2],range(15),(-1,1),range(SEEDS))]
    by=summarize(cases);g=gate_grid();n=ruleless();s=stress()
    extra=decisive()
    rp=retention_probe()
    write(dest,'retention_probe',rp)
    rp_summary=[dict(kept=k,**{f:mean(r[f] for r in rp if r['kept']==k) for f in ('deferred_acc','cached_acc')})
                for k in sorted(set(r['kept'] for r in rp))]
    for label_,rows in [('additional_case',extra),('accumulation',accumulation()),('redundancy',redundancy()),('extra_checks',verify_examples()),('adaptation',ar),('adaptation_summary',asum),('trace',trace),('trigger_event',critical),
          ('tasks',cases),('by_noise',by),('gate_grid',g),('random_labels',n),('design_sensitivity',s)]:
        write(dest,label_,rows)
    info={'retention_probe':rp_summary,'scope':'constructed environments, no participant data','default_policy':asdict(BASE),
      'adapt':[dict(condition=k,**asdict(v)) for k,v in CONDITIONS.items()],
      'default_transfer':by,'example_onset':next(z['t'] for z in trace if z['phase']=='promote'),
      'additional_n':len(extra),'active_accuracy':mean(z['chosen_acc'] for z in extra),
      'bad_accuracy':mean(z['bad_acc'] for z in extra),'even_accuracy':mean(z['even_acc'] for z in extra),
      'prior_accuracy':mean(z['prior_acc'] for z in extra),
      'total_runs':len(cases),'holdout':len(TEST),'training':len(TRAIN),
      'n_gate':len(g),'gate_impossible':sum(z['strictly_impossible'] for z in g),
      'gate_not_by_32':sum(z['trigger_by_32'] is None for z in g),
      'null':{k:{'adopted':sum(x[k+'_adopt'] for x in n),'accuracy':mean(x[k+'_test'] for x in n)} for k in ['fail','tolerant']},
      'null_n':len(n),'n_sensitivity_scans':len(s),'n_sensitivity_histories':sum(z['n'] for z in s)}
    (dest/'summary.json').write_bytes((json.dumps(info,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())
    return info
if __name__=='__main__':
    d=run(sys.argv[1] if len(sys.argv)>1 else 'rerun')
    for line in d['default_transfer']:print(line)
    print('No-rule comparison:',d['null'])
