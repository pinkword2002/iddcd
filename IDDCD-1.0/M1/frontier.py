"""Post-hoc reachability calculation. Never exposes completion costs to the agent.
With disjoint serial queues, each base spends the same number of checks independent of
interleaving. The joint task needs all remaining work from both queues plus its own.
"""
import csv, argparse
from copy import deepcopy
from dataclasses import replace
from math import inf
from pathlib import Path
from collections import Counter
import numpy as np
from model import Agent, TASKS, WORLDS, make_world, learn, evaluate
from run import ROOT, C, SEEDS, save


def completion(a,archive,threshold=C.threshold):
    """Return exact minimum additional checks to store each rule, ignoring the time horizon."""
    clone=deepcopy(a)
    costs=[]
    for k in range(3):
        n=0
        while k in clone.available():
            clone.inspect(archive,k,-1,threshold=threshold)
            n+=1
        costs.append(n if clone.stored[k] is not None else inf)
    costs[2]=sum(costs)
    return tuple(costs),clone


def example(out):
    w=make_world(SEEDS[0],WORLDS[0])
    trace=[]; a,slots=learn(w,'dynamic',C,trace=trace)
    z=Agent(w.needs); steps=[]
    def record(t,spent):
        cc,_=completion(z,w.archive)
        steps.append(dict(t=t,checks=spent,stored=''.join(TASKS[i] for i in range(3) if z.stored[i]),
                 cost_S=cc[0],cost_O=cc[1],cost_J=cc[2],
                 within_two=''.join(TASKS[i] for i,c in enumerate(cc) if c<=2)))
    record(0,0)
    for row in trace:
        if row['chosen']:
            z.inspect(w.archive,TASKS.index(row['chosen']),row['step'],threshold=C.threshold)
        record(row['step'],sum(z.accesses))
    assert z.stored==a.stored
    save(out/'frontier_example.csv',steps)


def run(out):
    out.mkdir(exist_ok=True,parents=True)
    example(out)
    data=[]; tables=[]
    for name in WORLDS:
        for ordering in ('supplied','interleave_ends','uniform'):
            agg=Counter()
            for seed in SEEDS:
                w=make_world(seed,name)
                if ordering=='interleave_ends':
                    # A diagnostic alternative designed AFTER observing the displaced ranks.
                    ranks=tuple(tuple(x for j in range(14) for x in (r[j],r[-j-1])) for r in w.archive.prior)
                elif ordering=='uniform':
                    rng=np.random.default_rng([seed,307])
                    ranks=tuple(tuple(rng.permutation(28).tolist()) for _ in range(2))
                else: ranks=w.archive.prior
                v=replace(w,archive=replace(w.archive,prior=ranks))
                costs,completed=completion(Agent(v.needs),v.archive)
                a,t=learn(v,'dynamic',C)
                y=evaluate(a,v.test,C)
                potential=evaluate(completed,v.test,C)
                c=costs[2]
                assert y['joint_saved']==int(c<=y['checks'])
                assert y['joint_capable']==int(c<=y['checks'] and potential['joint_capable'])
                assert c==inf or c>=6
                row=dict(world=name,ordering=ordering,seed=seed,min_joint_checks=c,checks=y['checks'])
                flags=dict(savable_32=int(c<=32),qualified_32=int(c<=32 and potential['joint_capable']),
                           qualified_unbounded=potential['joint_capable'],actual=y['joint_capable'],
                           feasible_missed=int(c<=32 and potential['joint_capable'] and not y['joint_capable']),
                           over_budget=int(32<c<inf and potential['joint_capable']),
                           no_qualified_rule=1-potential['joint_capable'])
                assert sum(flags[k] for k in ('actual','feasible_missed','over_budget','no_qualified_rule'))==1
                data.append(dict(**row,**flags));agg.update(flags)
            tables.append(dict(world=name,ordering=ordering,n=len(SEEDS),**agg))
    save(out/'frontier_seeds.csv',data)
    save(out/'frontier_summary.csv',tables)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=ROOT/'results')
    run(p.parse_args().out)
