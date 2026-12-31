"""World-paired, familywise comparisons and descriptive mechanism accounting."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from functools import lru_cache
from itertools import groupby
from math import fsum,sqrt
from pathlib import Path
from statistics import fmean
import json

import bench224 as b
from check218 import require
from data219 import HERE,digest,jsonline,save_json
from physical221 import decode
from stats220 import paired,resamples
from stats223 import integer_pair,differences,movement,average

OWN=b.OWN
RESULT=HERE/"results224.json"
LIMITS=dict(S=.010,C=.005,D=.005,L=25,Y=12)
FAMILIES=dict(primary=6,mechanism=13,transfer=7,protection=48,continuous=2)
TRANSFER=(("joint","blank"),("joint","all"),("joint","sample"),("joint","positive"),
          ("joint","legacy"),("equal","shuffle"),("all","unsafe"))


def contrasts():
    for opponent in b.PRIMARY[1:7]:
        yield "primary","relation",OWN,opponent,"S"
    for opponent in ("native224","sham224",*b.ABLATE):
        yield "mechanism","subset" if opponent in b.ABLATE else "relation",OWN,opponent,"S"
    for a,h in TRANSFER:
        yield "transfer","transfer",a,h,"S"
    for ref in ("adaptive223","adaptive222"):
        for scene in ("relation","single12","wide48","stable","duration"):
            for field in LIMITS:
                if (scene,field)!=("relation","S"):
                    yield "protection",scene,OWN,ref,field
    for ref in ("fixed224","noveto224"):
        yield "continuous","duration",OWN,ref,"S"


@lru_cache(maxsize=5)
def draws(n):
    return resamples(n,b.DRAW+n,b.REPS)


def comparison(rows,family,cohort,first,second,metric):
    delta,unit=differences(rows,first,second,metric)
    threshold=LIMITS[metric] if family=="protection" else 0.
    n=len(delta)
    strict=family!="protection"
    if metric=="D":
        outcome=paired(delta,draws(n),FAMILIES[family],threshold,strict=strict)
        unit=1
    else:
        outcome=integer_pair(delta,unit,draws(n),FAMILIES[family],threshold,strict)
    outcome.update(family=family,cohort=cohort,first=first,second=second,metric=metric,
                   worlds=n,first_mean=average(rows,first)[metric],
                   second_mean=average(rows,second)[metric],unit=unit,differences=delta,
                   omit_one_range=[min((fsum(delta)-x)/(unit*(n-1)) for x in delta),
                                   max((fsum(delta)-x)/(unit*(n-1)) for x in delta)])
    if metric=="S":
        outcome.update(hurt=sum(100*x>unit for x in delta),helped=sum(100*x<-unit for x in delta))
    return outcome


def diagnostics(rows,arm):
    acts=[r["arms"][arm] for r in rows]
    stats=Counter()
    born=[0,0.,0.,0.]
    forecast=[0,0.,0.,0,0.,0.]
    details=Counter()
    for a in acts:
        stat=a["summary"]
        for name,v in stat.items():
            if type(v) is int:
                stats[name]+=v
        for x in ("differentiated","fused","teacher_labels","external_pivotal","revoked","eliminated"):
            details[x]+=a["network"][x]-a["cut"][x] if x!="teacher_labels" else a["cut"][x]
        for name,bag in (("birth_metrics",born),("control_metrics",forecast)):
            for j,x in enumerate(stat[name]):
                bag[j]+=x
        details["paths_with_offers"]+=stat["starts"]>0
        details["paths_with_guard"]+=stat["veto_chosen"]>0
        details["paths_with_meta_change"]+=stat["meta_changed"]>0
        details["paths_with_halt"]+=stat["growth_halts"]>0
        details["without_live_export"]+=a["network"]["external"]+a["network"]["imported"]>0 and not a["all"]["rules"]
        for w,v in zip(a["windows"],a["value224"],strict=True):
            if not w[6]:
                continue
            tag=v[6][3]
            z=sum((1<<j) for j,q in enumerate(w[5]) if q)
            for j,(used,label) in enumerate(zip(w[5],tag,strict=True)):
                details["voted_diff"]+=used and label==1
                details["voted_same"]+=used and label==0
                details["voted_unknown"]+=used and label is None
                details["counterfact_diff"]+=not used and label==1
                rival=z^(1<<j)
                if 1<<rival & v[6][1]:
                    details["specific_toggle_diff"]+=1
                elif 1<<rival & v[6][2]:
                    details["specific_toggle_unknown"]+=1
                else:
                    details["specific_toggle_same"]+=1
            if v[3] and v[3][3]:
                details["veto_both"]+=all(w[5])
                details["veto_both_witness"]+=all(w[5]) and tag[1]==1
            if v[7]:
                for x,y in zip(w[6][1],v[7][1],strict=True):
                    details["nonzero_credit_both"]+=bool(x and y)
                    details["credit_sign_reversal"]+=x*y<0
    require(details["specific_toggle_diff"]+details["specific_toggle_unknown"]+
            details["specific_toggle_same"]==stats["credited"],"command evidence lost")
    def prediction(x):
        n,p,z=x[:3]
        return dict(n=n,predicted_rmse=sqrt(p/n) if n else None,
                    fallback_rmse=sqrt(z/n) if n else None)
    return dict(runs=len(acts),counts=dict(stats),details=dict(details),
                child=prediction(born),presample12=prediction(forecast[:3]),
                presample48=prediction(forecast[3:]))


def transport(rows):
    donors=[g["packets"] for g in rows if g["case"]=="cycle"]
    packages={}
    for m in b.TRANSFER:
        entries=[len(s[m]["rules"]) for s in donors]
        packages[m]=dict(nonempty=sum(bool(t) for t in entries),rules=sum(entries),
            same_as_joint=sum(s[m]==s["joint"] for s in donors),
            changes=movement(rows,m,"blank"))
    risk={}
    for a,h in (("joint","all"),("joint","legacy"),("all","unsafe"),
                ("joint","positive"),("joint","sample")):
        v,unit=differences(rows,a,"blank","S")
        w,_=differences(rows,h,"blank","S")
        risk[a+"-"+h]={}
        for threshold in (0,1):
            pairs=[(100*x>unit*threshold,100*y>unit*threshold)
                   for x,y in zip(v,w,strict=True)]
            risk[a+"-"+h][str(threshold)]=dict(
                new=pairs.count((True,False)),saved=pairs.count((False,True)),
                sustained=pairs.count((True,True)),neither=pairs.count((False,False)))
    return dict(packets=packages,relative_harm=risk)


def persistence(rows):
    parts=[]
    for index in range(5):
        at,stop=max(b.CUTOFF,2240*index),2240*(index+1)
        pieces={}
        for m in b.STUDY["duration"][4]:
            severe=offers=active=ballots=late=0
            for r in rows:
                a=r["arms"][m]
                raw=decode(a["actions"],r["steps"])[3*at:3*stop]
                severe+=sum((x>>4)&1 for x in raw[2::3])
                if "value224" in a:
                    opp=[j for j,w in enumerate(a["windows"]) if at<w[0]<=stop]
                    offers+=len(opp)
                    active+=int(bool(opp))
                    ballots+=sum(sum(a["windows"][j][5]) for j in opp)
                    late+=sum(a["value224"][j][7] is not None for j in opp)
            part=dict(S=severe/((stop-at)*len(rows)),n=stop-at)
            if "value224" in a:
                part.update(offers=offers,paths=active,assigned=ballots,late=late)
            pieces[m]=part
        parts.append(pieces)
    return parts


def assemble(rows):
    groups={group:[r for r in rows if r["group"]==group] for group in b.STUDY}
    batches={}
    for key,sample in groups.items():
        modes=list(dict.fromkeys(arm for row in sample for arm in row["arms"]))
        outcomes={}
        for m in modes:
            usable=[r for r in sample if m in r["arms"]]
            outcomes[m]=dict(n=len(usable),**average(usable,m))
        batches[key]=dict(outcomes=outcomes,runs=sum(len(r["arms"]) for r in sample),
                         steps=sum(r["steps"]*len(r["arms"]) for r in sample))
    groups["subset"]=[r for r in groups["relation"] if b.ABLATE[0] in r["arms"]]
    groups.update({m:[r for r in groups["guard"] if r["case"]==m]
                   for m in ("single12","wide48","stable")})
    result=[]
    changes={}
    for family,cohort,first,h,metric in contrasts():
        sample=groups[cohort]
        result.append(comparison(sample,family,cohort,first,h,metric))
        if family!="protection":
            changes["/".join((family,first,h))]=movement(sample,first,h)
    require(Counter(v["family"] for v in result)==FAMILIES,"family sizes")
    byfamily={k:[v for v in result if v["family"]==k] for k in FAMILIES}
    wins={k:sum(v["passed"] for v in trials) for k,trials in byfamily.items()}
    protected=wins["protection"]==48
    facts=dict(replacement=protected and all(v["passed"] for v in byfamily["primary"][:3]),
               leading=wins["primary"]==6,selective=all(v["passed"] for v in byfamily["transfer"][:6]),
               risk=byfamily["transfer"][-1]["passed"],longterm=wins["continuous"]==2,
               safe=protected,passes=wins)
    return dict(cohorts=batches,families=FAMILIES,contrasts=result,paths=changes,claims=facts,
                duration=persistence(groups["duration"]),
                activity={key:diagnostics(groups[key],OWN) for key in ("relation","duration","guard")},
                migration=transport(groups["transfer"]))


def run(path):
    trials=[row for spec,row in b.valid(path)]
    return dict(lock=b.verify_lock(),archive=digest(path),**assemble(trials))


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--save",type=Path)
    cli.add_argument("--data",type=Path,default=b.DATA)
    arg=cli.parse_args()
    report=run(arg.data)
    if arg.save:
        require(not arg.save.exists(),"use a fresh output file")
        save_json(arg.save,report)
    else:
        require(json.loads(RESULT.read_bytes())==report,"different outcome report")
    print(jsonline(report["claims"]))
