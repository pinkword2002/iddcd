"""Reconstruct the locked reversal cohort without importing the simulator or the subject."""
from argparse import ArgumentParser
from fractions import Fraction
import gzip
import json
from math import comb
from pathlib import Path
from random import Random

from audit_check223 import HOME,WORLD,rebuild,replay
from audit_check221 import ensure,intervals,matching,signature

ORDER=("11","222","native")
KEYS=range(32360000,32360128)


def verify_source(root,report):
    key=HOME/"repeat223_lock.json"
    matching(signature(key),report["lock"])
    lock=json.loads(key.read_bytes())
    matching([lock[k] for k in ("seeds","draw","coin","scene","arms","reps")],
             [list(KEYS),32369002,32369001,"flip",list(ORDER),50000])
    original=json.loads((HOME/"audit223.json").read_bytes())
    matching(lock["initial"],original["meta"])
    matching(signature(HOME/"audit223.jsonl.gz"),original["sha256"])
    linked=json.loads((HOME/"audit_protocol223.json").read_bytes())
    matching(signature(HOME/"audit_protocol223.json"),original["meta"]["protocol"])
    matching(signature(HOME/"frozen222.json"),linked["base"])
    for catalog in (lock["files"],linked["files"],lock["initial"]["files"],
                    json.loads((HOME/"frozen222.json").read_bytes())["files"],
                    json.loads((HOME/"frozen221.json").read_bytes())["files"]):
        for name,code in catalog.items():
            matching(signature(HOME/name),code,name)
    matching(signature(root/"repeat223.jsonl.gz"),report["archive"])


def row_counts(row,seed,stream):
    matching((row["seed"],row["stream"]),(seed,stream))
    ensure(set(row["arms"])==set(ORDER),"wrong comparison")
    cal=rebuild(seed)
    common=None
    counts={}
    for name in ORDER:
        arm=row["arms"][name]
        matching(set(arm),{"train","flip","severe"})
        x,y=arm["train"],arm["flip"]
        origin,final=x["meter"],y["meter"]
        labels={"teacher_calls","teacher_labels"}
        expected=labels|{"external_votes"}|({"external_births"} if name=="11" else set())
        ensure(set(origin)==set(final)==expected and
               all(type(v) is int and v>=0 for d in (origin,final) for v in d.values()),
               "missing or illegal intervention counts")
        ensure(not origin["external_votes"] and all(origin[k]==final[k] for k in labels) and
               all(final[k]>=v for k,v in origin.items()),"exposure changed")
        if name=="native":
            ensure(not any(final.values()),"native advice")
        state,prefix=replay(cal,"prefix",x,cal.root,[])
        if common is None:
            common=prefix
        ensure(prefix==common,"unmatched warm-up")
        _,outcomes=replay(cal,"flip",y,state,x["actions"])
        total=sum(any(v>=.75 for v in point[2]) for point in outcomes)
        matching(total,arm["severe"])
        counts[name]=total
    return counts


def reconstruct(root):
    rows={}
    coin=Random(32369001)
    with gzip.open(root/"repeat223.jsonl.gz","rt") as f:
        for seed in KEYS:
            rows[seed]=row_counts(json.loads(next(f)),seed,coin.getrandbits(64))
        ensure(next(f,None) is None,"unexpected data")
    return rows


def reference():
    # The original 989,184 steps have their own standalone physical check.
    rows={}
    with gzip.open(HOME/"audit223.jsonl.gz","rt") as f:
        for seed in WORLD:
            rows[seed]={}
            for arm in ORDER:
                item=json.loads(next(f))
                matching((item["seed"],item["arm"]),(seed,arm))
                rate=item["forks"][arm]["scene"]["flip"]["metrics"]["S"]
                rows[seed][arm]=round(rate*1216)
                matching(rows[seed][arm]/1216,rate)
        ensure(next(f,None) is None,"unexpected reference")
    return rows


def exact(a,b):
    total=a+b
    ways=[comb(total,x) for x in range(total+1)]
    count=sum(i for i in ways if i<=ways[a])
    den=sum(ways)
    return dict(non_ties=total,numerator=count,denominator=den,p=count/den,
                corrected=min(1.,2.*count/den))


def impact(values):
    largest=max(map(abs,values.values()))
    mean=Fraction(sum(values.values()),len(values)*1216)
    omissions={key:Fraction(sum(v for k,v in values.items() if k!=key),(len(values)-1)*1216)
               for key in values}
    maximum=max(abs(x-mean) for x in omissions.values())
    return dict(peak_steps=largest,
        largest=[dict(seed=k,steps=v) for k,v in values.items() if abs(v)==largest],
        leave_one_out=[float(min(omissions.values())),float(max(omissions.values()))],
        max_change=float(maximum),
        influential=[i for i,x in omissions.items() if abs(x-mean)==maximum])


def recompute(data,seed):
    n=len(data)
    gen=Random(seed)
    weights=[]
    for i in range(50000):
        freq=bytearray(n)
        for _ in range(n):
            freq[gen.randrange(n)]+=1
        weights.append(bytes(freq))
    sums={arm:sum(r[arm] for r in data.values()) for arm in ORDER}
    options={}
    for arm in ("native","222"):
        pairs={k:item["11"]-item[arm] for k,item in data.items()}
        seq=list(pairs.values())
        a,b=intervals(seq,weights,2)
        wins=sum(i<0 for i in seq)
        lost=sum(i>0 for i in seq)
        tied=n-wins-lost
        r=dict(mean=float(Fraction(sum(seq),n*1216)),margin=0.,interval=[a/1216,b/1216],
               passed=b<0.,strict=True,lower=wins,higher=lost,equal=tied,
               improved=b<0.,worse=a>0.)
        options[arm]=dict(summary=r,delta_steps=sum(seq),tie_rate=tied/n,
                          sign=exact(wins,lost),influence=impact(pairs))
    return dict(n=n,denominator=n*1216,total_severe=sums,primary=options,
                both=all(q["summary"]["passed"] for q in options.values()))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--root",type=Path,default=HOME)
    root=p.parse_args().root
    report=json.loads((root/"repeat223.json").read_bytes())
    verify_source(root,report)
    rows=reconstruct(root)
    matching(report["new_actions"],860160)
    print("128 matched worlds, 860160 physical actions, budgets and severe-step counts confirmed",flush=True)
    matching(recompute(rows,32369002),report["replication"])
    matching(recompute(reference(),32399802),report["initial"])
    print("Separate initial and replication intervals, exact signs, ties and omissions confirmed")
