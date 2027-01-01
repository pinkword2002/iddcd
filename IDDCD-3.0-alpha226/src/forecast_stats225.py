"""Recover branch probabilities, counterfactual value, error and actual decision effects.

Predicted positive reductions mean less S. All comparisons are paired by world.
No experiment is rerun to select examples, events or cut-offs.
"""
from argparse import ArgumentParser
from collections import Counter
from math import exp,fsum,isfinite,log,prod,sqrt
from data219 import HERE,digest,jsonline
from calibrate221 import calendar
from analysis225 import finalize,table,average,resamples,inference
from horizon224 import arms,unpack
from horizon224_check import physics,close
from lab225 import readback,require
import forecast225 as f

H=f.H
TOL=2.e-12
ERR=("mse192","mse0","mse12","mse48","mseMerged","mseRaw")
CUTS=(12,48,H,144)


def prob_dist(ps):
    pi={z:prod(p if y=="1" else 1-p for y,p in zip(z,ps,strict=True))
        for z in arms(len(ps))}
    require(close(fsum(pi.values()),1) and min(pi.values())>0,"missing support")
    return pi


def marginal(cost,prob,slot):
    """Conditional contrast averaged over all other lottery assignments."""
    return fsum(prod(p if b=="1" else 1-p for j,(p,b) in enumerate(zip(prob,z)) if j!=slot)
            *(cost[z]-cost[z[:slot]+"1"+z[slot+1:]]) for z in cost if z[slot]=="0")


def checked_draw(old,p,new,bit):
    expected=old
    if bit=="1" and old>=p:
        expected=p*(old-p)/(1-p)
    if bit=="0" and old<p:
        expected=p+(1-p)*old/p
    require(0<=new<1 and (new<p)==(bit=="1") and close(new,expected),"draw quantile")


def credit_check(prob,pi,trials,cost,anchor):
    """Direct inverse-weighted contrast and probability-weighted merging."""
    out=[]
    for i,p in enumerate(prob):
        truth=marginal(cost,prob,i)
        direct={z:(anchor-cost[z])/(p if z[i]=="1" else p-1) for z in pi}
        merged={}
        for z in pi:
            row=trials[z]
            g=row["final"]
            eq=g["match"]
            require(eq==sorted(set(eq)) and all(type(q) is int and 0<=q<len(pi) for q in eq),
                    "response class")
            same=["".join(str((q>>j)&1) for j in range(len(prob))) for q in eq]
            require(z in same and all(trials[w]["final"]["match"]==eq and
                    trials[w]["actions"]==row["actions"] for w in same),"post-draw divergence")
            merged[z]=fsum(pi[w]*direct[w] for w in same)/fsum(pi[w] for w in same)
            require(close(g["raw"][i],direct[z]) and close(g["credit"][i],merged[z]),
                    "wrong credit")
        bias=[]
        for scores in (direct,merged):
            bias.append(abs(fsum(pi[z]*scores[z] for z in pi)-truth))
        require(max(bias)<=TOL,"expectation identity")
        def mse(x):
            return fsum(pi[z]*(x[z]-truth)**2 for z in pi)
        m,u=mse(merged),mse(direct)
        require(m<=u+TOL,"conditioning increased variance")
        out.append(dict(mseMerged=m,mseRaw=u,bias=max(bias)))
    return out


def read_branches(group,at,states,ticks,factual,is_learn):
    event=group["event"]
    t,ids,ps,fact,tape=event
    forecast=group["forecast"]
    traj=group["trials"]
    require(t==at and len(ids)==len(set(ids))==len(ps)==len(fact)==len(tape) in (1,2)
            and all(.15<=p<=.80 for p in ps) and len(forecast["estimates"])==len(ids)
            and all(len(e)==5 and all(isfinite(x) for x in e)
                    for e in forecast["estimates"]),"candidate slate")
    pi=prob_dist(ps)
    anchor=(sum(bool(e[1]&16) for e in factual[at-H:at])+8)/232
    require(set(pi)==set(traj) and close(anchor,forecast["base"])
            and forecast["origin"]==sum(bool(e[1]&16) for e in factual[:at])
            and traj[fact]["current"]==event,"prior or factual draw")
    costs={h:{} for h in CUTS}
    paths={}
    for z,row in traj.items():
        current=row["current"]
        require(current[:3]==event[:3] and current[3]==z,"intervention scope")
        for old,p,new,bit in zip(tape,ps,current[4],z,strict=True):
            checked_draw(old,p,new,bit)
        path=unpack(row["actions"],H)
        physics(path,states[at],ticks,at,factual[at-31:at])
        paths[z]=path
        if is_learn and z==fact:
            require(path==factual[at:at+H],"failed factual anchor")
        for h in CUTS:
            seq=path[-144:] if h==144 else path[:h]
            costs[h][z]=sum(bool(row[1]&16) for row in seq)/h
        g=row["final"]
        require(g["start"]==at+1 and g["stop"]==at+H and g["ids"]==ids and
                g["pre"]==forecast["estimates"] and close(g["means"],costs[H][z]) and
                close(g["base"],anchor) and len(g["credit"])==len(g["raw"])==len(ids),
                "post-draw forecast update")
    mse=credit_check(ps,pi,traj,costs[H],anchor)
    return pi,costs,paths,mse


def choice(scores,cost):
    require(len(scores)==2,"need two options")
    return (cost["10"] if scores[0]>scores[1] else cost["01"] if scores[0]<scores[1]
            else (cost["10"]+cost["01"])/2)


def expectation(pi,cost):
    return fsum(pi[z]*cost[z] for z in pi)


def differed(a,b,limit):
    return any(x[0]&7!=y[0]&7 for x,y in zip(a[:limit],b[:limit],strict=True))


def read_window(case,states,ticks,factual,tally):
    at,by=case["at"],case["by"]
    require(f.CUT<=at<=f.SIZE-H and set(by)==set(f.CODES),"eligibility")
    learn,base=by["learn"],by["base"]
    require(learn["forecast"]==base["forecast"] and learn["event"][:2]==base["event"][:2]
            and learn["event"][4]==base["event"][4],"different original slate")
    _,ids,ps,z,_=learn["event"]
    pre=learn["forecast"]["estimates"]
    for p,q,e in zip(ps,base["event"][2],pre,strict=True):
        v=log((q-.15)/(.80-q))
        p1=.15+.65/(1+exp(-v-3*max(-.36,min(.36,24*e[0]))))
        require(close(p,p1),"propensity intervention")
    pi,cost,history,mse=read_branches(learn,at,states,ticks,factual,True)
    pi0,cost0,h0,other=read_branches(base,at,states,ticks,factual,False)
    n=len(ids)
    tally["windows"]+=1
    tally["width"+str(n)]+=1
    tally["branches"]+=2*len(pi)
    tally["shifted_probability_windows"]+=int(any(abs(pi[w]-pi0[w])>TOL for w in pi))
    tally["different_factual_lottery"]+=int(z!=base["event"][3])
    tally["within_code_action_change"]+=int(any(differed(history[w],h0[w],H) for w in pi))
    tally["distinct_command_paths"]+=int(any(differed(history[z],history[w],H) for w in pi))
    tally["distinct_costs"]+=int(len(set(cost[H].values()))>1)
    tally["merged_branches"]+=sum(len(row["final"]["match"])>1 for c in by.values()
                                  for row in c["trials"].values())
    slots,details=[],[]
    for i,(u,_,_,short,medium) in enumerate(pre):
        t12,t48,t,tlate=[marginal(cost[h],ps,i) for h in CUTS]
        require(close(48*t48+144*tlate,192*t),"early/late identity")
        tally["slots"]+=1
        tally["nonzero_forecast"]+=abs(u)>TOL
        tally["nonzero_target"]+=abs(t)>TOL
        tally["nonzero_48"]+=abs(t48)>TOL
        tally["signal_pair"]+=abs(u)>TOL and abs(t)>TOL
        tally["right_sign"]+=u*t>0 and abs(u)>TOL and abs(t)>TOL
        tally["early_192_comparable"]+=abs(t48)>TOL and abs(t)>TOL
        tally["early_192_reverse"]+=t48*t<0 and abs(t48)>TOL and abs(t)>TOL
        tally["late_only"]+=abs(t48)<=TOL and abs(tlate)>TOL
        tally["48_late_opposed"]+=t48*tlate<0 and abs(t48)>TOL and abs(tlate)>TOL
        contributes=lambda horizon:any(differed(history[w],history[w[:i]+"1"+w[i+1:]],horizon)
                                           for w in pi if w[i]=="0")
        for h in (12,H):
            tally["marginal_command_change_"+str(h)]+=contributes(h)
        raw=mse[i]
        slots.append(dict(mse192=(u-t)**2,mse0=t*t,mse12=(short-t)**2,mse48=(medium-t)**2,
                          mseRaw=raw["mseRaw"],mseMerged=raw["mseMerged"],
                          mae192=abs(u-t),mean_forecast=u,mean_target=t,
                          mean_abs_target=abs(t),mean_abs_late=abs(tlate)))
        details.append(dict(uid=ids[i],p=ps[i],forecast=u,delta192=t,delta12=t12,
                            delta48=t48,delta_late=tlate))
    e1=expectation(pi,cost[H])
    e0=expectation(pi0,cost0[H])
    # A descriptive symmetric split. The two *executed* expectation arms are primary.
    mix1=expectation(pi0,cost[H])
    mix2=expectation(pi,cost0[H])
    full=average(slots)
    full.update(learn=e1,base=e0,composition=((e1-mix1)+(mix2-e0))/2,
                learning=((e1-mix2)+(mix1-e0))/2)
    require(close(e1-e0,full["composition"]+full["learning"]),"composition")
    select=None
    if n==2:
        select=dict(long=choice([s[0] for s in pre],cost[H]),equal=choice([0,0],cost[H]),
                    medium=choice([s[4] for s in pre],cost[H]))
        tally["two_distinct_choices"]+=cost[H]["10"]!=cost[H]["01"]
        tally["two_ranked"]+=pre[0][0]!=pre[1][0]
        tally["two_ties"]+=pre[0][0]==pre[1][0]
    note=dict(at=at,slots=details,S=cost[H],S_base=cost0[H],p=pi,p_base=pi0,
              expected_difference=e1-e0)
    return full,select,n,note,max(e["bias"] for e in mse+other)


def process(spec,record,tally):
    seed,scene,stream=spec
    initial,ticks,*_=calendar(seed,scene,f.SIZE)
    factual=unpack(record["factual"],f.SIZE)
    states,_=physics(factual,initial,ticks,0,[])
    cases,pair_case,notes,used=[],None,[],set()
    maximum=0.
    steps=f.SIZE+max((r["at"]+1 for r in record["tests"]),default=0)
    prev=0
    for row in record["tests"]:
        values,sel,n,note,bias=read_window(row,states,ticks,factual,tally)
        require(n not in used and row["at"]>=prev,"eligibility duplicate")
        prev=row["at"]+12
        maximum=max(maximum,bias)
        cases.append(values)
        if sel is not None:
            pair_case=sel
        used.add(n)
        notes.append(dict(note,seed=seed,scene=scene))
        steps+=1+H*(2<<n)
    require(sum(record["routes"].get(k,0) for k in ("normal","direct","familiar"))==steps,"accounting")
    tally["executed"]+=steps
    tally["worlds_without_single"]+=1 not in used
    tally["worlds_without_pair"]+=2 not in used
    tally["worlds_without_any"]+=not used
    return (average(cases) if cases else None),pair_case,notes,maximum


def report(worlds,twos,seed):
    def comp(group,a,b,family,draw_seed):
        ids=sorted(group)
        if not ids:
            return None
        draws=resamples(len(ids),draw_seed,50000)
        changes=[group[i][a]-group[i][b] for i in ids]
        return inference(ids,changes,None,draws,family)
    fam1={a+"-"+b:comp(worlds,a,b,4,seed) for a,b in
          (("mse192","mse0"),("mse192","mse12"),("mse192","mse48"),("mseMerged","mseRaw"))}
    fam2={"learn-base":comp(worlds,"learn","base",3,seed),
          "long-equal":comp(twos,"long","equal",3,seed+1),
          "long-medium":comp(twos,"long","medium",3,seed+1)}
    means=average(list(worlds.values()))
    return dict(worlds=len(worlds),two_worlds=len(twos),means=means,
                pair_means=average(list(twos.values())) if twos else {},
                rmse={k:sqrt(means[k]) for k in ERR},forecast_family=fam1,behavior_family=fam2)


def run(sample=False):
    seal=f.check()
    counts=Counter()
    worlds,twos,notes={},{},[]
    bias=0.
    for i,(spec,row) in enumerate(zip(f.specs(),readback(f.NAME,seal,f.specs()),strict=True)):
        if sample:
            if i<len(f.SCENES):
                require(jsonline(f.run(spec))==jsonline(row),"forecast rerun",spec)
                print("from start",spec[:2],flush=True)
            continue
        full,pair,examples,err=process(spec,row,counts)
        if full:
            worlds[spec[0]]=full
        if pair:
            twos[spec[0]]=pair
        notes.extend(examples)
        bias=max(bias,err)
    if sample:
        return None
    require(len(notes)==counts["windows"] and len(twos)==counts["width2"],"window count")
    counts["physical_replay"]=f.N*f.SIZE+H*counts["branches"]
    result=report(worlds,twos,f.SEED)
    examples={}
    if notes:
        examples["worst"]=max(notes,key=lambda x:x["expected_difference"])
        examples["best"]=min(notes,key=lambda x:x["expected_difference"])
        examples["first_reversal"]=next((e for e in notes if any(s["delta48"]*s["delta192"]<0
            and abs(s["delta48"])>TOL and abs(s["delta192"])>TOL for s in e["slots"])),None)
    return dict(result,archive=digest(HERE/(f.NAME+".jsonl.gz")),lock=seal,
                max_identity_error=bias,counts=dict(counts),examples=examples)


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--sample",action="store_true")
    args=cli.parse_args()
    data=run(args.sample)
    if data:
        print(data["counts"])
        print(data["rmse"])
        table(data["forecast_family"],1.)
        table(data["behavior_family"])
        finalize("forecast_stats225.json",data,args.write)
