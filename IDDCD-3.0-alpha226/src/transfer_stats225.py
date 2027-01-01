"""Donor-level transfer analysis, including a genuinely prospective alert.

The simulator grants no imported permission. This reader does not condition
the link contrast on whether a response was observed in the recipient.
"""
from argparse import ArgumentParser
from collections import Counter
from itertools import groupby
from statistics import fmean
from analysis225 import (average,count_of,frac,finalize,table,
                         resamples,inference,movement)
from data219 import HERE, digest, jsonline
from lab225 import require,readback
from factor_verify225 import decode
from calibrate221 import calendar
from check225 import replay,measured,LABELS
import transfer225 as tr

POST=tr.SIZE-tr.CUT
LINK_PAIRS=("flat","single","sample","positive","blank")
RISK=(("joint","open"),("joint","stop"),("alert","open"),("alert","stop"),("stop","blank"))


def alert(evidence):
    seen=set()
    exposed=set()
    qualified=[]
    for i,urgent,risk,support in evidence:
        require(type(i) is int and i>0 and type(urgent) is bool and (i,urgent) not in seen
                and 0<=risk<=1 and 0<=support<=1.25/.06+1.e-9,"risk evidence")
        seen.add((i,urgent))
        exposed.add(i)
        if support>=3:
            qualified.append(risk)
    require(len(seen)==2*len(exposed),"risk cells")
    value=max(qualified,default=None)
    return dict(coverage=len(qualified),exposed=len(exposed),flag=value is not None and value>=.45,
                risk=value)


def confusion(group,method):
    def prediction(r):
        return r["flag"] if method=="warning" else method=="always"
    tally=Counter(tp=0,fp=0,tn=0,fn=0)
    for r in group:
        hit=prediction(r)
        yes=r["harm"]
        tally[("t" if hit==yes else "f")+("p" if hit else "n")]+=1
    a,b,c,d=(tally[key] for key in ("tp","fn","tn","fp"))
    return dict(tally,precision=frac(a,a+d),recall=frac(a,a+b),miss_rate=frac(b,a+b),
                false_alarm=frac(d,c+d),specificity=frac(c,c+d),accuracy=frac(a+c,len(group)))


def detection(rows):
    out={}
    for name,items in (("all",rows),("rated",[r for r in rows if r["risk"] is not None]),
                       ("abstained",[r for r in rows if r["risk"] is None])):
        n=len(items)
        out[name]=dict(n=n,base_rate=frac(sum(r["harm"] for r in items),n),
                       vs_no_transfer=frac(sum(r["open_blank"] for r in items),n),
                       joint_vs_no_transfer=frac(sum(r["joint_blank"] for r in items),n),
                       **{method:confusion(items,method) for method in ("warning","always","never")})
        if name=="rated":
            pos=[r["risk"] for r in items if r["harm"]]
            neg=[r["risk"] for r in items if not r["harm"]]
            out[name]["auc"]=frac(sum((a>b)+.5*(a==b) for a in pos for b in neg),
                                   len(pos)*len(neg))
    out["coverage"]=frac(out["rated"]["n"],len(rows))
    return out


def read(spec,r,donor,check=True):
    k,scene,s,key=spec
    require(donor==r["donor"] and r["packets"]==tr.packets(donor,key),"donor identity")
    packet=r["packets"]
    aliases=r["aliases"]
    physical=r["arms"]
    warning=r["warning"]
    require(warning==alert(r["evidence"]) and aliases["alert"]==
            ("stop" if warning["flag"] else "open"),"invalid alert")
    expected={}
    first={}
    for m in tr.METHODS:
        sig=jsonline(packet[m])
        if sig in first:
            expected[m]=first[sig]
        else:
            first[sig]=m
    expected["alert"]="stop" if warning["flag"] else "open"
    require(aliases==expected and set(physical)==set(tr.PLANS)-set(expected)
            and set(r["history"])==set(first.values()),"bad trajectory alias")
    paths={m:physical[aliases.get(m,m)] for m in tr.PLANS}
    histories={m:r["history"][aliases.get(m,m)] for m in tr.METHODS}
    require(histories["flat"]==histories["joint"],"premature use of relationship")
    routes=len(physical)*POST+len(first)*tr.CUT
    require(sum(r["routes"].get(u,0) for u in LABELS)==routes,"receiver step count")
    if check:
        root,ticks,*_=calendar(k,scene,tr.SIZE)
        pre={}
        for m,log in r["history"].items():
            path=decode(log,tr.CUT)
            state,_,_=replay(path,root,ticks)
            pre[m]=state,path
        for m,record in physical.items():
            start,prior=pre["joint" if m in ("open","stop") else m]
            path=decode(record["actions"],POST)
            measured(record,path,prior,tr.CUT,ticks,start)
            info=record["info"]
            require(not info["teacher"] and info["imported_pairs"]==
                    len(packet["joint" if m in ("open","stop") else m]["links"]),
                    "teacher or unannounced relation")
            require(info["changed_pair"]<=info["joined"] and info["peak192"]<=15 and
                    info["pending192"]+info["windows192"]==info["complete"],
                    "receiver counters")
    joint=paths["joint"]["info"]
    link=bool(packet["joint"]["links"])
    require(not paths["stop"]["info"]["open"] and not paths["blank"]["info"]["open"] and
            (link or not joint["joined"]),"inconsistent permission")
    flow={}
    for other in (*LINK_PAIRS,"first","second","open","stop"):
        v=movement(paths["joint"]["actions"],paths[other]["actions"],POST)
        if other in packet:
            v["distinct_packet"]=int(packet["joint"]!=packet[other])
            v["distinct_rules"]=int(packet["joint"]["rules"]!=packet[other]["rules"])
            v["distinct_prefix"]=int(histories["joint"]!=histories[other])
        flow[other]=v
    require(joint["changed_pair"] or paths["joint"]["actions"]==paths["flat"]["actions"],
            "link changed behavior without changing nominations")
    scores={m:paths[m]["metrics"] for m in tr.PLANS}
    S={m:count_of(x["S"],POST) for m,x in scores.items()}
    def hurt(m,n):
        return 100*(S[m]-S[n])>POST
    return dict(seed=k,scene=scene,donor=key,steps=routes,link=link,
                exposed=warning["exposed"],risk=warning["risk"],flag=warning["flag"],
                harm=hurt("open","stop"),open_blank=hurt("open","blank"),
                joint_blank=hurt("joint","blank"),two=len(packet["joint"]["rules"])==2,
                flow=flow,S=S,scores=scores,joined=joint["joined"],changed=joint["changed_pair"],
                supply={m:len(p["rules"]) for m,p in packet.items()})


def contrast(rows,coeff,family,seed):
    if not rows:
        return None
    ids=[]
    delta=[]
    for donor,group in groupby(rows,lambda r:r["donor"]):
        r=list(group)
        require(len(r)==2 and {a["scene"] for a in r}==set(tr.SCENES),"unpaired recipients")
        ids.append(donor)
        delta.append(sum(k*x["S"][m] for x in r for m,k in coeff.items()))
    draw=resamples(len(ids),seed,tr.REPS)
    base=POST*len(tr.SCENES)
    r=inference(ids,delta,base,draw,family)
    return dict(r,coefficients=coeff,over_point=sum(100*d>base for d in delta),
                below_point=sum(100*d < -base for d in delta))


def contrasts(rows,linked,flow):
    inheritance={}
    for m in LINK_PAIRS:
        contrast_ok=(flow[m]["distinct_packet"]>0 and (m!="flat" or any(r["changed"] for r in rows)))
        inheritance["joint-"+m]=(contrast(rows,{"joint":1,m:-1},8,tr.DRAW) if contrast_ok else None)
    for m in ("first","second"):
        inheritance["joint-"+m]=contrast(linked,{"joint":1,m:-1},8,tr.DRAW+1)
    inheritance["joint-interaction"]=contrast(linked,
                   {"joint":1,"first":-1,"second":-1,"blank":1},8,tr.DRAW+1)
    risk={m+"-"+n:contrast(rows,{m:1,n:-1},5,tr.DRAW) for m,n in RISK}
    return inheritance,risk


def descriptive(rows):
    d=Counter()
    for r in rows:
        d.update(contacts=r["joined"],changed_pairs=r["changed"],attempted=int(r["joined"]>0),
                 changed_slates=int(r["changed"]>0),link=int(r["link"]),two=int(r["two"]),
                 changed_S=int(r["S"]["joint"]!=r["S"]["flat"]))
    return dict(d)


def details(rows):
    flow={}
    for m in rows[0]["flow"]:
        total=Counter()
        for r in rows:
            total.update(r["flow"][m])
        flow[m]=dict(total)
    linked=[r for r in rows if r["link"]]
    for donor,group in groupby(rows,lambda r:r["donor"]):
        block=list(group)
        require(len({(r["link"],r["two"]) for r in block})==1,"different donor packets")
    inherit,safety=contrasts(rows,linked,flow)
    pair_stats={}
    if linked:
        pairs=[r["S"] for r in linked]
        effects=[]
        for k,group in groupby(linked,lambda r:r["donor"]):
            block=list(group)
            effects.append({m:sum(q["S"][m] for q in block) for m in tr.METHODS})
        pair_stats=dict(pairs=len(effects),recipients=len(pairs),
                        joint_beats_both=sum(d["joint"]<min(d["first"],d["second"]) for d in effects),
                        flat_interaction=fmean(d["flat"]-d["first"]-d["second"]+d["blank"]
                                               for d in effects)/(2*POST))
    def example(high):
        best=(max if high else min)(rows,key=lambda r:r["S"]["joint"]-r["S"]["blank"])
        return {k:best[k] for k in ("seed","donor","scene","risk","flag","link","joined","changed","S")}
    return dict(n_recipient_environments=len(rows),steps=sum(r["steps"] for r in rows),
                logical=len(rows)*len(tr.PLANS)*tr.SIZE,
                means={m:average([r["scores"][m] for r in rows]) for m in tr.PLANS},
                offered_rules={m:fmean(r["supply"][m] for r in rows) for m in tr.METHODS},
                pathways=descriptive(rows),flow=flow,linked=pair_stats,
                inheritance=inherit,protection=safety,warning=detection(rows),
                worst=example(True),best=example(False))


def run(sample=False):
    seal=tr.check()
    donors=tr.donations()
    result=[]
    for i,(spec,r) in enumerate(zip(tr.specs(),readback(tr.NAME,seal,tr.specs()),strict=True)):
        d=donors[spec[-1]]
        if sample:
            if i<2:
                require(jsonline(tr.simulate(spec,d))==jsonline(r),"receiver replay",spec)
                print("from start",spec[:2],flush=True)
            continue
        result.append(read(spec,r,d))
        if (i+1)%64==0:
            print("checked recipients",i+1,flush=True)
    if not sample:
        require(len(result)==tr.N*2 and len(donors)==tr.N,"recipient set")
        return dict(details(result),lock=seal,archive=digest(HERE/(tr.NAME+".jsonl.gz")),
                    donors_archive=digest(HERE/"trials225.jsonl.gz"))


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--sample",action="store_true")
    args=cli.parse_args()
    data=run(args.sample)
    if data:
        print(data["pathways"],data["linked"])
        table(data["inheritance"])
        table(data["protection"])
        print(data["warning"]["all"])
        finalize("transfer_stats225.json",data,args.write)
