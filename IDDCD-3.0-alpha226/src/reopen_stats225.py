"""Independent integer-site replay for recurrence and world-paired tests."""
from argparse import ArgumentParser
from collections import Counter
from copy import deepcopy
from random import Random
from statistics import fmean

from audit225_check import Expiry,calendar,first,replay
from analysis225 import inference,resamples,finalize,table
from data219 import HERE,digest,jsonline,load_rows
from lab225 import require,readback
import reopen225 as r

RISKS={"S94":.010,"C94":.005,"D94":.005}
UNITS={"S40":400,"S94":940,"C94":940,"D94":4700}
PRIMARY=(("pair","full"),("pair","broad"),("pair","off"))
OTHERS=(("broad","full"),("off","full"),("broad","off"))


class TrialBook(Expiry):
    """Rebuild the trigger by coalescing actual runs and dating earlier roles."""
    def __init__(self):
        super().__init__()
        self.runs=[[] for _ in range(20)]
        self.allowed={}
        self.free_until=0
        self.used=Counter()

    def intake(self,end,s,now):
        super().intake(end,s,now)
        if now<0:
            return
        seq=self.runs[s]
        if seq and seq[-1][1]==now:
            return
        if len(seq)>=2 and seq[-2][1]==now and end-seq[-1][0]<=48:
            cutoff,v=seq[-1]
            self.free_until=end+12
            for role in (v,now):
                self.allowed.setdefault(role,[]).append((cutoff,self.free_until))
        seq.append((end,now))

    def required(self,t,protected,policy,urgent):
        on=super().required(t,protected,"adaptive225",urgent)
        live=t<self.free_until
        result=on
        if policy=="off" or policy=="broad" and live:
            result=0
        elif policy=="pair" and live:
            for s,old in self.last.items():
                if any(old<cut and t<stop for cut,stop in self.allowed.get(self.role[s],())):
                    result&=~(1<<s)
        self.used.update(cue=int(live),opportunities=on.bit_count(),
                         released=(on^result).bit_count(),effect=int(on!=result))
        return result


def reconstruct(spec,row):
    plant,training,trials=calendar(spec[0])
    seq=list(r.SCENES)*5
    Random("225/continue/"+str(spec[0])).shuffle(seq)
    book=TrialBook()
    state,_,_=replay(plant,"full",training,0,plant.root,book,row["training"])
    totals={scene:{k:Counter() for k in r.RULES} for scene in r.SCENES}
    elapsed=1024
    for j,((target,block,forks,_),raw) in enumerate(zip(trials,row["results"],strict=True)):
        require(seq[j]==raw["continue_with"] and set(raw["output"])==set(r.RULES),"episode")
        t=1024+j*112
        state,_,_=replay(plant,"full",block,t,state,book,raw["block"])
        elapsed+=18
        next_state=None
        refs={}
        for arm in r.RULES:
            trajectories=[]
            out=raw["output"][arm]
            require(set(out["paths"])==set(r.SCENES),"scenarios")
            for scene in r.SCENES:
                b=deepcopy(book)
                b.used.clear()
                new,path,q=replay(plant,arm,forks[scene],t+18,state,b,out["paths"][scene],target)
                trajectories.append(path)
                elapsed+=94
                if arm=="full":
                    refs[scene]=path
                    if scene==seq[j]:
                        next_state=(new,b)
                mask=command=False
                for (x,s),(y,v) in zip(path,refs[scene],strict=True):
                    mask|=x[1]!=y[1]
                    command|=(x[0]&7)!=(y[0]&7)
                require(b.used["effect"] or path==refs[scene],"changed without lift")
                acc=totals[scene][arm]
                acc.update({m:q[m] for m in UNITS})
                acc.update(b.used)
                acc.update(episodes=1,seen=int(bool(b.used["cue"])),lifted=int(bool(b.used["effect"])),
                           masked=int(mask),acted=int(command))
            clue=first(*trajectories)
            require(clue==out["first"] and (clue==0 or clue>=9),"response to future information")
        state,book=next_state
    require(elapsed==8724,"physical coverage")
    return totals


def report(worlds):
    ids=sorted(worlds)
    draws=resamples(len(ids),r.DRAW,50000)
    totals={scene:{m:{} for m in r.RULES} for scene in r.SCENES}
    averages=deepcopy(totals)
    primary,others,guard={},{},{}
    for scene in r.SCENES:
        for m in r.RULES:
            d=Counter()
            for seed in ids:
                d.update(worlds[seed][scene][m])
            require(d["episodes"]==10*len(ids),"wrong averaging unit")
            totals[scene][m]={k:v for k,v in d.items() if k not in UNITS}
            averages[scene][m]={k:fmean(worlds[i][scene][m][k] for i in ids)/u for k,u in UNITS.items()}
        def compare(a,b,k):
            diff=[worlds[i][scene][a][k]-worlds[i][scene][b][k] for i in ids]
            key=scene+"."+a+"-"+b+"."+k
            unit=UNITS[k]
            if k=="D94":
                diff=[z/unit for z in diff]
                unit=None
            x=inference(ids,diff,unit,draws,6 if k=="S40" else 12,
                        margin=RISKS.get(k,0.),strict=k=="S40")
            return key,x
        for arms,results in ((PRIMARY,primary),(OTHERS,others)):
            for a,b in arms:
                key,value=compare(a,b,"S40")
                results[key]=value
        for arm in ("pair","broad"):
            for k in RISKS:
                key,value=compare(arm,"full",k)
                guard[key]=value
    return dict(eligible=len(ids),physical=len(ids)*8724,means=averages,counts=totals,
                selection=primary,alternatives=others,safety=guard)


def analyze(sample=False):
    seal=r.check()
    results={}
    for j,(spec,row) in enumerate(zip(r.specs(),readback(r.NAME,seal,r.specs()),strict=True)):
        if sample:
            if j==0:
                require(jsonline(r.run(spec))==jsonline(row),"supplemental replay")
            continue
        results[spec[0]]=reconstruct(spec,row)
    if sample:
        print("full replication of first world passed")
        return
    require(len(results)==r.N,"replication count")
    return dict(report(results),lock=seal,archive=digest(HERE/(r.NAME+".jsonl.gz")))


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--dev",action="store_true")
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--sample",action="store_true")
    p=cli.parse_args()
    if p.dev:
        results={}
        for j in range(2):
            q,=load_rows(HERE/".runtime"/f"reopen225-{j}.gz")
            results[q["spec"][0]]=reconstruct(q["spec"],q["result"])
        print("pilot steps",report(results)["physical"])
    else:
        data=analyze(p.sample)
        if data:
            print(data["means"])
            for field in ("selection","alternatives","safety"):
                table(data[field])
            finalize("reopen_stats225.json",data,p.write)
