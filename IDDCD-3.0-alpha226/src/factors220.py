"""Exact three-factor decomposition over all 8 cells. No policy is refit here."""
from argparse import ArgumentParser
from itertools import permutations
import json
from math import fsum,isclose
from pathlib import Path
from statistics import fmean

from bench220 import FACTOR,PHASES,SCENES,METRICS,arms,load,jobs,validate
from data219 import HERE,save_json
from stats220 import resamples,paired,prematch

TERMS={"coordination":4,"service":2,"map":1}
ORDERS=tuple(permutations(TERMS))


def contributions(cells):
    """Ordering is by bit mask. Entries 0 and 7 are 219 and full 220."""
    if len(cells)!=8:
        raise ValueError("missing factorial cell")
    inc={k:[] for k in TERMS}
    for order in ORDERS:
        active=0
        for key in order:
            new=active|TERMS[key]
            inc[key].append(cells[new]-cells[active])
            active=new
    result={}
    for name,bit in TERMS.items():
        average=fmean(inc[name])
        low=cells[bit]-cells[0]
        high=cells[7]-cells[7-bit]
        # Cross-check all six permutations against independent subset weights.
        weights=fsum((cells[i+bit]-cells[i])*(2 if i in (0,7-bit) else 1)
                     for i in range(8) if not i&bit)/6.
        if not isclose(average,weights,abs_tol=2e-12,rel_tol=1e-13):
            raise ArithmeticError("permutation and subset accounting disagree")
        result[name]=(average,low,high)
    if not isclose(fsum(x[0] for x in result.values()),cells[7]-cells[0],
                   abs_tol=2e-12,rel_tol=1e-13):
        raise ArithmeticError("three effects do not sum to the total")
    return result


def analyze(rows,group):
    if group not in PHASES[:2]:
        raise ValueError("factorial design not run in this cohort")
    for row,job in zip(rows,jobs(group),strict=True):
        validate(row,job,arms(group))
    blocks=prematch(rows,FACTOR,len(SCENES))
    boot=resamples(len(blocks),2209911+PHASES.index(group))
    result={}
    for f in METRICS:
        cells=[[fmean(q[f] for q in block[m]) for m in FACTOR] for block in blocks]
        effects=[contributions(c) for c in cells]
        table={"difference":fmean(c[-1]-c[0] for c in cells)}
        for name in TERMS:
            sample=[x[name] for x in effects]
            item=paired([v[0] for v in sample],boot,len(TERMS)*len(METRICS),strict=True)
            item.update(alone=fmean(v[1] for v in sample),last=fmean(v[2] for v in sample))
            table[name]=item
        result[f]=table
    scenes={}
    for scene in SCENES:
        g=[r["arms"] for r in rows if r["scene"]==scene]
        scenes[scene]={}
        for f in METRICS:
            values=[contributions([r[m][f] for m in FACTOR]) for r in g]
            scenes[scene][f]={name:fmean(x[name][0] for x in values) for name in TERMS}
    return dict(cells=list(FACTOR),stages=list(TERMS),seeds=len(blocks),metrics=result,scenes=scenes)


def main():
    parser=ArgumentParser()
    parser.add_argument("--out",type=Path,default=HERE)
    parser.add_argument("--check",action="store_true")
    opt=parser.parse_args()
    result={stage:analyze(load(opt.out,stage),stage) for stage in PHASES[:2]}
    path=opt.out/"factors220.json"
    if opt.check:
        if json.loads(path.read_bytes())!=result:
            raise AssertionError("changed factorial analysis")
    else:
        save_json(path,result)
    for k,r in result.items():
        for f,v in r["metrics"].items():
            print(k,f,v["difference"],*(round(v[a]["mean"],7) for a in TERMS))

if __name__=="__main__":
    main()
