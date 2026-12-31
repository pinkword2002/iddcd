"""A constructed decision problem, independent of controller code and trajectories.

Exactly four of eight sites change in every state, with the same full two-site
laws. Which still-distant station to visit after two changes remains unidentified.
The optional probe below is hypothetical. It does not exist in the 220 evaluator.
"""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, product
import json
from pathlib import Path


def require(value):
    if not value:
        raise AssertionError('finite model consistency failed')


def states(mechanism):
    for a,b,d in product((0,1),repeat=3):
        c=(a^b)^mechanism
        yield (a,1-a,b,1-b,c,1-c,d,1-d)


def law(models,indices):
    counts=Counter(tuple(row[i] for i in indices) for row in models)
    return {z:F(n,len(models)) for z,n in counts.items()}


def verify_probe(survival,accuracy,cost,models):
    """Uniform mechanism prior given the same two changed U sites.

    A paid signal is about V1 now. If a reset occurs, wait-time evidence goes
    stale. The two models remain fixed over the reset; site states are redrawn.
    """
    predictions=[]
    for model in models:
        old=[row for row in model if row[0]==row[2]==1]
        correct=F()
        for current in old:
            for future in model:
                for same,prob in ((1,survival),(0,1-survival)):
                    actual=(current if same else future)[4]
                    for bit in (0,1):
                        chance=accuracy if bit==current[4] else 1-accuracy
                        correct+=prob*chance*(bit==actual)/(len(old)*len(model))
        predictions.append(correct)
    require(min(predictions)==max(predictions)==F(1,2)+survival*(accuracy-F(1,2)))
    return str(min(predictions)-cost-F(1,2))


def certificate():
    worlds=[list(states(m)) for m in (0,1)]
    require(all(len(set(model))==8 for model in worlds))
    require(all(sum(row[:4])==sum(row[4:])==2 for model in worlds for row in model))
    counts=[]
    for k in (1,2):
        groups=list(combinations(range(8),k))
        require(all(law(worlds[0],g)==law(worlds[1],g) for g in groups))
        counts.append(len(groups))
    conditional=[]
    for w in worlds:
        seen=[row for row in w if row[0]==row[2]==1]
        require(len(seen)==2)
        conditional.append([str(F(sum(s[j] for s in seen),len(seen))) for j in (4,5)])
    require(conditional==[['0','1'],['1','0']])
    # After the matched observation the only actions are V1 and V2.
    # Column-wise mean hit rates under a uniform prior upper bound the minimax
    # rate. A fair mixture attains the bound in every row.
    table=[[F(p) for p in row] for row in conditional]
    upper=max(sum(col)/2 for col in zip(*table))
    attained=min(sum(row)/2 for row in table)
    require(upper==attained==F(1,2))
    gain={str(r):verify_probe(r,F(9,10),F(1,5),worlds) for r in (F(1,4),F(1,2),F(3,4))}
    require(gain=={'1/4':'-1/10','1/2':'0','3/4':'1/10'})
    return dict(models=2,states_each=8,changes_per_class=[2,2],matched_marginals=counts[0],
                matched_site_pairs=counts[1],observed=['U1','U3'],event_probability='1/4',
                actions=['V1','V2'],conditional_hit=conditional,minimax=str(upper),
                probe_accuracy='9/10',probe_cost='1/5',probe_increment_by_retention=gain)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    answer=certificate()
    if args.check:
        require(json.loads(Path(__file__).with_suffix('.json').read_bytes())==answer)
    print(json.dumps(answer,ensure_ascii=False,indent=2))
