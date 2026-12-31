"""Audit rounding independently. The original means and intervals remain archived.

For sign counts on lattice-valued outcomes, zero means an integer tie. A signed
residual from subtracting two frequencies represents the same number of ticks.
"""
from argparse import ArgumentParser
from collections import Counter
import json
from math import fsum
from pathlib import Path

from check218 import require
from data219 import HERE, digest, load_rows, save_json
from statistics_check220 import DESIGN, FACTORS
import topology220 as maps


def arithmetic(folder):
    raw = folder/'topology220.jsonl.gz'
    counts = Counter()
    worst = None
    for job, row in zip(maps.jobs(),load_rows(raw),strict=True):
        for design in maps.MAPS:
            initial,ticks = maps.timetable(job[0],job[1],design,maps.T)
            for m, x in row['maps'][design].items():
                part = maps.reconstruct(initial,ticks,x['history'],0)
                acc = 0.
                for z in part:
                    acc += z[1]
                comp, slow = sum(z[1] for z in part), fsum(z[1] for z in part)
                require(acc==x['metrics'][0], 'recording order differs', job, design,m)
                diff = abs(comp-acc)
                if worst is None or diff>worst['error']:
                    worst = dict(error=diff,per_step=diff/maps.T,seed=job[0],scene=job[1],map=design,
                                 mode=m,recorded=acc,builtin=comp,fsum=slow)
                counts['exact_sequential'] += 1
                counts['different_order'] += diff!=0.
                counts['past_old_tolerance'] += diff>2e-12
                counts['builtin_equals_fsum'] += comp==slow
    return dict(counts=dict(counts), worst=worst, raw=digest(raw))


def signs(values):
    return [sum(x<0 for x in values), values.count(0), sum(x>0 for x in values)]


def rounding(folder, name):
    first,n,steps,*_=DESIGN[name]
    reports=json.loads((folder/(name+'220.json')).read_bytes())
    metrics=('severe','cap','longest','single')
    blocks=[]
    raw=folder/(name+'220.jsonl.gz')
    for i,row in enumerate(load_rows(raw)):
        require(row['seed']==first+i//5,'wrong seed')
        if i%5==0:
            blocks.append({})
        block=blocks[-1]
        for m,q in row['arms'].items():
            x=block.setdefault(m,Counter())
            x.update(severe=q['high'],cap=q['capped'],longest=q['longest'],single=q['single'])
            for j,k in enumerate(q['severe_by_need']):
                x['j'+str(j)]+=k
            if name=='extended':
                for k in metrics:
                    scale=10000 if k in ('severe','cap') else 1
                    terms=[round(v[k]*scale) for v in q['blocks']]
                    x['trend_'+k]+=sum(terms[-2:])-sum(terms[:2])
    require(len(blocks)==n,'size')
    count=0
    details={}
    def save(key,obj,values,scale):
        nonlocal count
        count+=1
        exact=signs(values)
        estimated=[obj[s] for s in ('lower','equal','higher')]
        require(abs(sum(values)/scale/5/n-obj['mean'])<=2e-12, 'mean inconsistent',key)
        if estimated!=exact:
            details[key]=dict(exact=exact,as_saved=estimated)
    def contrast(section,k,m,obj,d):
        save('/'.join((section,m,k)),obj,[b['adaptive220'][k]-b[m][k] for b in blocks],d)
    for m,v in reports['comparisons'].items():
        for k in metrics:
            d=steps if k in ('severe','cap') else 1
            contrast('main',k,m,v[k],d)
            if name=='extended':
                contrast('trend','trend_'+k,m,reports['trend'][m][k],2*(10000 if d>1 else 1))
    if name!='extended':
        for m,v in reports['per_need'].items():
            for j,item in enumerate(v['severe_by_need']):
                contrast('need','j'+str(j),m,item,steps)
        fac=json.loads((folder/'factors220.json').read_bytes())[name]
        for k in metrics:
            d=steps if k in ('severe','cap') else 1
            for bit,label in ((1,'map'),(2,'service'),(4,'coordination')):
                values=[]
                for b in blocks:
                    z=[b[m][k] for m in FACTORS]
                    i,j=[p for p in (1,2,4) if p!=bit]
                    values.append(2*(z[bit]-z[0])+z[i+bit]-z[i]+z[j+bit]-z[j]+2*(z[7]-z[7-bit]))
                save('factor/'+label+'/'+k,fac['metrics'][k][label],values,6*d)
    return dict(checked=count,adjustments=details,raw=digest(raw))


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--data',type=Path,default=HERE)
    p.add_argument('--check',action='store_true')
    p.add_argument('--maps',action='store_true')
    a=p.parse_args()
    z=arithmetic(a.data)
    print('map totals',z,flush=True)
    if not a.maps:
        result=dict(maps=z,order=['lower','equal','higher'],
                    groups={k:rounding(a.data,k) for k in DESIGN})
        target=a.data/'precision220.json'
        if a.check:
            require(json.loads(target.read_bytes())==result, 'arithmetic check')
        else:
            save_json(target,result)
        print({k:(q['checked'],len(q['adjustments'])) for k,q in result['groups'].items()})
