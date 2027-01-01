"""Observer of the candidate's actual information set at decision time.

Replay the unperturbed forecast worlds, detailed main histories and every
pre-warning joint receiver. The simulator provides the *one* next receipt.
The checker recomputes class credit from the visited mask equivalence set,
not by reading either outcome on another route. It inspects staged features
and nominations, so does not independently validate their discovery.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from math import exp,prod,isclose
from random import Random
from copy import deepcopy
from data219 import HERE,jsonline,digest
from check218 import require
from scenarios221 import enter,advance,SITE
from signals221 import cached
from horizon224 import unpack
from lab225 import readback
from analysis225 import finalize
from calibrate221 import world
from duration223 import world as long_world
from mind225 import Individual225
import forecast225 as f
import transfer225 as r
import bench225 as b

GROUPS={"forecast":f,"receivers":r,"detailed":b}


def same(a,b):
    return isclose(a,b,rel_tol=0,abs_tol=2.e-12)


def eligible(p,x):
    return any(all((x[j]<=c)==low for j,c,low in clause) for clause in p.clauses)


def reweight(w,base,observed):
    """Independently sum the probabilities of the observationally equal codes."""
    p=w["p"]
    result=[]
    for i,pi in enumerate(p):
        total=area=0.
        for code in w["match"]:
            mass=prod(v if code>>j&1 else 1-v for j,v in enumerate(p))
            total+=mass
            area+=mass/(pi if code>>i&1 else pi-1.)
        result.append((base-observed)*area/total)
    return result


def grade(v):
    return max(-.35,min(.35,v))


def smoothed(table,key,n):
    w,total=table.get(key,(0,0))
    return total/(w+n)


def sigmoid(u):
    return .15+.65/(1+exp(-max(-12,min(12,u))))


class Readback:
    def __init__(self,seed,cut):
        self.stream=Random("IDDCD223/rights/"+str(seed))
        self.cut=cut
        self.risk={}
        self.tables={12:{},48:{},192:{}}
        self.cumulative=[0]
        self.starts={}
        self.due={}
        self.c=Counter()
        self.first={}

    def record(self,t,a,gaps):
        g=a.network222
        entry=g.opened
        if not entry:
            return
        ids=entry["ids"]
        self.c["ballots"]+=1
        self.c["slots"]+=len(ids)
        require(t>=self.cut and entry["start"]==t+1 and not entry["override"],"unauthorized opening",t)
        pre=entry["forecast225"]
        origin=self.cumulative[t]
        base=(origin-self.cumulative[t-192]+8)/232
        require(pre["origin"]==origin and same(base,pre["base"]),"nonhistorical anchor",t)
        shift=0.
        if len(ids)>1:
            k=("duo",entry["guard"],g.nodes[ids[0]].sign==g.nodes[ids[1]].sign,
               bool(entry["diff"][0]&entry["diff"][1]))
            require(k==entry["joint"],"different interaction")
            shift=.45*smoothed(g.scores,k,30)+.55*smoothed(g.future,k,30)
        keys=[]
        for j,i in enumerate(ids):
            member=("node",i)
            peak=max(gaps)
            k=("kind",int(g.nodes[i].sign),int(peak>=.55)+int(peak>=.75),int(not entry["diff"][j]))
            require(pre["keys"][j]==(member,k),"context feature")
            keys.append((member,k))
            def value(h):
                tab=self.tables[h]
                return max(-.12,min(.12,.7*smoothed(tab,member,24)+.3*smoothed(tab,k,48)))
            for j0,h in ((0,192),(3,12),(4,48)):
                require(same(pre["estimates"][j][j0],value(h)),"wrong pre-score",t,i,h)
            v=entry["margins225"][j]
            p=entry["p"][j]
            draw=self.stream.random()
            require(same(p,sigmoid(-.95+3*v+3*shift)) and draw==entry["draws"][j]
                    and (draw<p)==entry["z"][j],"timing of grant",t,i)
        self.starts[t+1]=(ids,keys,origin,base)
        if f.CUT<=t<=f.SIZE-f.H and len(ids) not in self.first:
            event=[t,list(ids),list(entry["p"]),"".join(str(int(z)) for z in entry["z"]),
                   list(entry["draws"])]
            self.first[len(ids)]=(event,deepcopy(pre))

    def pooled(self,i,high):
        n,x=self.risk.get((i,high),(0.,0.))
        m,y=self.risk.get((i,not high),(0.,0.))
        return (x+y/4+1.5)/(3+n+m/4),n+m/4

    def protection(self,t,a,d):
        """Check actual D, including refusals, using a separate risk accumulator."""
        g=a.network222
        if t<self.cut:
            require(not any(v&8 and g.nodes[i].source for i,v in g.rights.items()),
                    "external vote during observation")
            return
        urgent=max(d)>=.75
        choices=set()
        high_votes=0
        block=g.block
        winners={i for i,y in zip(block["ids"],block["z"]) if y} if block else set()
        if block:
            for i in block["ids"]:
                if i not in g.nodes or not g.rights[i]&4 or not g.profile[i]["cap"]&8:
                    continue
                p=g.nodes[i]
                q=g.profile[i]
                error,n=self.pooled(i,urgent)
                history=[y for _,y in p.history][-6:]
                bad=(2*p.sign-1)*(sum(history)-.47*len(history))/(2+len(history))
                if (n>=3 and error>=.46) or (len(history)>=4 and bad<-.045) or q["cool"]>t:
                    self.c["risk_stops"]+=1
                    continue
                if urgent and (error>.36 or q["examples"]<2 or p.margin<.075):
                    self.c["high_stops"]+=1
                    continue
                choices.add(i)
        require(choices==set(a._report225["allowed"]),"wrong execution screen",t)
        for i,v in g.rights.items():
            require(v&1 and (not v&8 or v&4) and (not v&4 or v&2) and
                    (not v&16 or v&1),"five authorities",t,i)
            if g.nodes[i].source:
                require(bool(v&8)==(i in winners and i in choices),"permission was inherited",t,i)
                high_votes+=int(urgent and bool(v&8))
        self.c["high_votes"]+=high_votes

    def pre_settle(self,t,a,obs,gaps,receipt):
        g=a.network222
        if not any(receipt.intake) or not a._before222 or obs.site not in a.wm.service:
            return
        old=a.wm.service[obs.site][0]
        x=a._before222[0]
        if old is None or x is None:
            return
        changed=int(old!=max(range(5),key=receipt.intake.__getitem__))
        for i,p in g.nodes.items():
            if p.source and p.born<=t and eligible(p,x):
                ix=(i,max(gaps)>=.75)
                n,e=self.risk.get(ix,(0.,0.))
                self.risk[ix]=(.94*n+1,.94*e+int(changed!=p.sign))
                self.c["graded_risk"]+=1
                self.c["grade_bad"]+=int(changed!=p.sign)

    def settle(self,t,a,gaps):
        g=a.network222
        self.cumulative.append(self.cumulative[-1]+int(max(gaps)>=.75))
        if len(self.risk)!=len(g.reliability):
            self.risk={k:v for k,v in self.risk.items() if k[0] in g.nodes}
        require(self.risk==g.reliability,"unexplained change in local risk",t)
        for h in (12,48,192):
            key=t-h+1
            if key not in self.starts:
                if h==192:
                    require(g.trail.latest is None,"unscheduled outcome",t)
                continue
            ids,keys,origin,base=self.starts[key]
            y=(self.cumulative[t]-origin)/h
            if h==12:
                row=g.last_settlement
                require(row and row["start"]==key and tuple(ids)==tuple(row["ids"]),
                        "wrong answer origin")
                self.due[key]={j:row[j] for j in ("match","p")}
            v=reweight(self.due[key],base,y)
            if h==192:
                actual=g.trail.latest
                require(actual and actual["start"]==key and same(y,actual["means"]) and
                        all(same(c,q) for c,q in zip(v,actual["credit"],strict=True)),
                        "incorrect 192-tick credit")
                del self.starts[key],self.due[key]
            table=self.tables[h]
            for i,(member,kind),credit in zip(ids,keys,v,strict=True):
                for k in ((member,kind) if i in g.nodes else (kind,)):
                    amount,total=table.get(k,(0.,0.))
                    table[k]=(.97*amount+1,.97*total+grade(credit))
            self.c["settled"+str(h)]+=1

    def finish(self,a):
        g=a.network222
        for k in ("risk_stops","high_stops","high_votes","graded_risk","grade_bad"):
            require(g.extra[k]==self.c[k],"screen accounting",k)
        require(self.c["settled192"]==g.trail.done and len(self.due)==len(g.trail.wait)
                and g.meter["starts"]==self.c["ballots"],"credit ledger")
        for h in self.tables:
            source=g.trail.table if h==192 else g.trail.shorter[h]
            rebuilt={k:v for k,v in self.tables[h].items() if k[0]!="node" or k[1] in g.nodes}
            require(set(source)==set(rebuilt) and all(same(rebuilt[k][0],v[0])
                    and same(rebuilt[k][1],v[1]) for k,v in source.items()),"learning state",h)


def one(job):
    group,spec,record=job
    seed,case,stream=spec[:3]
    detailed=group=="detailed"
    rx=group=="receivers"
    size=spec[3] if detailed else 2240
    cut=768 if rx else 1024
    a=Individual225(stream=stream,teacher_steps=0 if rx else cut)
    if rx:
        a.start225(record["packets"]["joint"],observe=cut)
        path=unpack(record["history"]["joint"],cut)
    elif detailed:
        path=unpack(record["prefix"],cut)+unpack(record["arms"][b.FULL]["actions"],size-cut)
    else:
        path=unpack(record["factual"],size)
    judge=Readback(stream,cut)
    w,schedule=(long_world if size==11200 else world)(seed,case,size)
    parts=(s for s in schedule for _ in range(s.count))
    with cached():
        for t,raw in enumerate(path):
            part=next(parts)
            enter(w,part)
            obs,gaps=w.public,w.gaps
            visits=a.queries215
            cmd=a.decide(obs,gaps)
            judge.record(t,a,gaps)
            judge.protection(t,a,gaps)
            cost=a.last["tokens"]
            mask=sum(1<<SITE[s] for s in a._report222["mask"])
            mark=cmd+8*cost+(a.queries215-visits)*4096+32768*int(a._view["started"])
            require(mark==raw[0] and mask==raw[2],"different factual action",seed,t)
            feedback=advance(w,cmd,cost,part)
            judge.pre_settle(t,a,obs,gaps,feedback)
            a.receive(feedback)
            judge.settle(t+1,a,feedback.gaps)
    judge.finish(a)
    if rx:
        risk=[[i,h,*judge.pooled(i,h)] for i,p in a.network222.nodes.items() if p.source and p.live
              for h in (False,True)]
        require(len(risk)==len(record["evidence"]) and all(v[:2]==q[:2] and same(v[2],q[2])
                and same(v[3],q[3]) for v,q in zip(risk,record["evidence"],strict=True)),
                "warning evidence not local")
    elif detailed:
        info=record["arms"][b.FULL]["info"]
        require(jsonline(b.profile(a))==jsonline(info),"counter drift")
        if spec[-1]=="main" and case=="pair":
            packets=record["arms"][b.FULL]["donation"]
            require(all(a.select225(k)==v for k,v in packets.items()),"donor drift")
    else:
        selected=[(z["by"]["learn"]["event"],z["by"]["learn"]["forecast"])
                  for z in record["tests"]]
        require(jsonline(list(judge.first.values()))==jsonline(selected),
                "not the first eligible forecast window",seed)
    return dict(judge.c,episodes=1,steps=len(path))


def jobs(group):
    study=GROUPS[group]
    specs=study.specs()
    for s,row in zip(specs,readback(study.NAME,study.check(),specs),strict=True):
        if group!="detailed" or s[-1]=="long" or s[0]%8==0:
            yield group,s,row


def validate(group,workers):
    tally=Counter()
    with ProcessPoolExecutor(workers) as executor:
        for i,stats in enumerate(executor.map(one,jobs(group)),1):
            tally.update(stats)
            if i%24==0:
                print(group,i,flush=True)
    expected={"forecast":(128,286720),"receivers":(256,196608),"detailed":(119,645360)}
    require((tally["episodes"],tally["steps"])==expected[group],"incomplete audit")
    study=GROUPS[group]
    return dict(counts=dict(tally),lock=study.check(),observer=digest(HERE/"observer225.py"),
                archive=digest(HERE/(study.NAME+".jsonl.gz")),group=group)


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("group",choices=tuple(GROUPS))
    cli.add_argument("--workers",type=int,default=1)
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    out=validate(args.group,args.workers)
    print(out["counts"])
    finalize("observer225_"+args.group+".json",out,args.write)
