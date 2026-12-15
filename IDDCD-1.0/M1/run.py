"""Run the paired simulation. python run.py --out results"""
import argparse, csv, hashlib, json
from collections import defaultdict
from pathlib import Path
from dataclasses import replace,asdict
import numpy as np
from model import Config, METHODS, WORLDS, make_world, learn, evaluate, scope_event
ROOT=Path(__file__).resolve().parent
PROTOCOL=json.loads((ROOT/'protocol.json').read_text(encoding='utf8'))
C=Config(**PROTOCOL['config'])
SEEDS=range(PROTOCOL['seed_start'],PROTOCOL['seed_start']+PROTOCOL['n_seeds'])
METRICS=('checks','proposals','versions','unlocked','joint_saved','joint_capable',
         'capabilities','acc_s','acc_o','acc_j','accuracy','reversed_accuracy',
         'checks_first','service_need','service_mean','service_high','service_low')
CONTRASTS=('joint_capable','service_need','service_mean','accuracy','checks','unlocked','capabilities')
assert list(METHODS)==PROTOCOL['methods'] and list(WORLDS)==PROTOCOL['worlds']


def save(path,rows):
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def metrics(world,agent,slots,cfg):
    s,o=world.needs
    a,b=agent.feedback
    return dict(**evaluate(agent,world.test,cfg),checks_first=len(slots[0]),
                service_need=(s*a+o*b)/(s+o),service_mean=(a+b)/2,
                service_high=a if s>=o else b,service_low=a if s<o else b)


def scope_cases():
    edges={('A','B'):1,('B','A'):1,('B','C'):-1,('C','B'):0,('C','A'):0,('A','C'):0}
    cases=[('pair','AB',dict(A=True,B=True,C=False),edges),
           ('scope_expanded','ABC',dict(A=True,B=True,C=False),edges),
           ('common_cause','AB',dict(A=True,B=True),{('A','B'):0,('B','A'):0}),
           ('unknown_links','AB',dict(A=True,B=True),{}),
           ('unidirectional','AB',dict(A=True,B=True),{('A','B'):1,('B','A'):0}),
           ('unknown_satisfaction','AB',dict(A=True,B=None),edges)]
    return [dict(case=name,scope=s,weak=str(scope_event(s,x,e)),strong=str(scope_event(s,x,e,True)))
            for name,s,x,e in cases]


def execute(out):
    out.mkdir(parents=True,exist_ok=True)
    summary=[]; contrasts=[]; raw=[]; audit=defaultdict(int); sensitivity=[]
    configs={'main':C,'threshold_25':replace(C,threshold=.25),'threshold_50':replace(C,threshold=.50),
             'budget_8':replace(C,budget=8),'budget_24':replace(C,budget=24)}
    for wi,wname in enumerate(WORLDS):
        print('simulating',wname,flush=True)
        rng=np.random.default_rng(90300+wi)
        idx=rng.integers(0,len(SEEDS),size=(4000,len(SEEDS)))
        for setting,cfg in configs.items():
            main=setting=='main'
            methods=METHODS if main else ('dynamic','alternate')
            values={m:[] for m in methods}
            for seed in SEEDS:
                w=make_world(seed,wname)
                ref=None
                for method in methods:
                    trace=[] if main and method in ('dynamic','ordinary') else None
                    a,slots=learn(w,method,cfg,ref,trace)
                    scores=metrics(w,a,slots,cfg)
                    assert scores['checks']==sum(map(len,slots)) and max(map(len,slots))<=cfg.budget
                    assert abs(scores['accuracy']+scores['reversed_accuracy']-1.)<1e-12
                    assert scores['joint_capable']<=scores['joint_saved']<=scores['unlocked']
                    row={k:scores[k] for k in METRICS}
                    values[method].append(list(row.values()))
                    raw.append(dict(setting=setting,world=wname,seed=seed,method=method,**row))
                    audit['all_trajectories']+=1
                    audit['all_validation_checks']+=scores['checks']
                    if main:
                        audit['main_trajectories']+=1
                        audit['main_validation_checks']+=scores['checks']
                    if method=='dynamic':
                        ref=slots; reftrace=trace; refagent=a; refscore=scores
                        if main and wi==0 and seed==SEEDS[0]:
                            save(out/'trace.csv',trace)
                            (out/'example.json').write_text(json.dumps(dict(seed=seed,needs=w.needs,
                                halfway_service=a.feedback,updated_needs=a.needs,commits=a.versions,
                                scores=row),indent=2)+'\n')
                    if method=='ordinary':
                        assert ref==slots and a==refagent
                        for u,v in zip(trace,reftrace):
                            for k in ('chosen','stage','pair','sign','score','committed','stored_after'):
                                assert u[k]==v[k]
                            audit['equivalent_tick_pairs']+=1
                        for k in range(3):
                            assert np.array_equal(a.predict(w.test[0],k),refagent.predict(w.test[0],k))
                            audit['equivalent_prediction_pairs']+=len(w.test[0])
                    if method in ('shuffled','alternate'):
                        assert list(map(len,slots))==list(map(len,ref))
                        assert scores['joint_capable']==refscore['joint_capable']
                        assert scores['joint_saved']==refscore['joint_saved']
                        if method=='alternate': assert slots==ref
                        audit['same_cost_pairs']+=1
            X={m:np.array(v,dtype=float) for m,v in values.items()}
            for m in methods:
                means=dict(zip(METRICS,X[m].mean(axis=0)))
                summary.append(dict(setting=setting,world=wname,method=m,**means))
            for method in methods[1:]:
                for k in CONTRASTS:
                    j=METRICS.index(k)
                    diff=X['dynamic'][:,j]-X[method][:,j]
                    lo,hi=np.quantile(diff[idx].mean(axis=1),[.025,.975]) if np.ptp(diff)>0 else (diff[0],diff[0])
                    contrasts.append(dict(setting=setting,world=wname,comparison='dynamic-'+method,
                                          metric=k,difference=float(diff.mean()),low=lo,high=hi,
                                          wins=int((diff>0).sum()),ties=int((diff==0).sum()),losses=int((diff<0).sum())))
            sensitivity.append(dict(setting=setting,world=wname,
                **{k:X['dynamic'][:,METRICS.index(k)].mean() for k in ('checks','joint_capable','accuracy')},
                service_delta=float((X['dynamic'][:,METRICS.index('service_need')]-X['alternate'][:,METRICS.index('service_need')]).mean())))
    save(out/'summary.csv',summary)
    save(out/'contrasts.csv',contrasts)
    save(out/'seeds.csv',raw)
    save(out/'sensitivity.csv',sensitivity)
    save(out/'scope.csv',scope_cases())
    audit.update(independent_seed_ids=len(SEEDS),worlds=len(WORLDS),main_methods=len(METHODS),
            tested_configurations=len(configs),main_ticks=audit['main_trajectories']*C.ticks*2,
            equivalent_disagreements=0,offline_new_records=0)
    (out/'audit.json').write_text(json.dumps(dict(audit),indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(audit)),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=ROOT/'results')
    execute(p.parse_args().out)
