"""Analyze 13 or 15 independent-arm aggregate counts. This file never enrolls people.
No personal information is required. For exploratory use under the stated assumptions.
"""
import argparse,csv,json
from fractions import Fraction as F
from pathlib import Path
from experiment import CORE,REPEAT,EXTRA,ALL,effects,margin,holdout

def counts(path):
    n={};p={}
    with Path(path).open('r',encoding='utf-8-sig',newline='') as fp:
        r=csv.DictReader(fp)
        if r.fieldnames!=['code','n','choice_yes']:raise ValueError('expected code,n,choice_yes')
        for row in r:
            key=row['code']
            if key in n or key not in ALL or None in row:raise ValueError('duplicate or invalid code')
            if key in EXTRA and row['n']==row['choice_yes']=='':continue
            try:
                m=int(row['n']);yes=int(row['choice_yes'])
            except (TypeError,ValueError):raise ValueError('enter integer counts for '+key)
            if not (0<=yes<=m and m>0):raise ValueError('count out of range')
            n[key]=m;p[key]=F(yes,m)
    if set(n) not in (set(CORE+REPEAT),set(ALL)):raise ValueError('13 core/check rows; both optional rows or neither')
    return n,p

def evaluate(path,c=F(1),alpha=.05):
    n,p=counts(path)
    if c<=0:raise ValueError('set c>0 before viewing data')
    e=effects(p,c)
    m=margin(n,c,alpha)
    lo=float(e['Z'])-m
    hypot=holdout(p)
    return {'units':'probability; contrasts multiplied by 100 give percentage points',
      'n':n,'p':{k:float(v) for k,v in p.items()},'c':float(c),'one_sided_alpha':alpha,
      'contrasts':{k:float(v) for k,v in e.items()},'conservative_margin':m,'lower_bound_Z':lo,
      'exceeds_bound':lo>0,
      'cross_predictions_descriptive_only':{k:None if v is None else float(v) for k,v in hypot.items()},
      'caution':'Independent one-person/one-condition Bernoulli choices only. Fix c and alpha in advance. A positive lower bound challenges the specified joint assumptions. Inconclusive results do not establish them. Ratios may be unstable or out of range.'}
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('csv')
    ap.add_argument('--c',type=F,default=F(1),help='prespecified upper bound on each growth / opening stock')
    ap.add_argument('--alpha',type=float,default=.05)
    a=ap.parse_args()
    print(json.dumps(evaluate(a.csv,a.c,a.alpha),indent=2,allow_nan=False))
