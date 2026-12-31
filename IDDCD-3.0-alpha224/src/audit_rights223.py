"""Post-plan audit. Reconstruct 223 decisions from 221 physics and 222 learners.

No import of the 223 policy, its trial runner, or the branch evaluator. Compare all
authorization and masking traces of the main candidate, its fork histories and
both selected donors. Reuse frozen 221/222 state, rule discovery and teacher.
"""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import reduce
from operator import add
from hashlib import sha256
from math import exp
from pathlib import Path
from random import Random
from types import SimpleNamespace as Obj
import json

from belief221 import Field221
from calibrate221 import calendar
from check218 import physical,require
from data219 import HERE,digest,jsonline,load_rows,save_json
from network222 import Network222,VERSION
from physical221 import decode,SHORT
from prev212 import SITES212
from rival222 import Teacher222

DATA=HERE/"runs223.jsonl.gz"
FORK=HERE/"fork223.jsonl.gz"
REPORT=HERE/"audit_rights223.json"
OWN="adaptive223"


def match(arms,x):
    for clause in arms:
        for j,limit,left in clause:
            if (x[j]<=limit)!=bool(left):
                break
        else:
            return True
    return False


def terms(p):
    return tuple(r.clauses[0] for r in p.regions if r.live) if p.regions else p.clauses


def margin(p):
    x=(p.good*.53-p.bad*.47)/(p.good+p.bad+3.)
    return x if p.sign else -x


def loss(d):
    u=max(d)
    return .25*sum(d)/5+.35*u+.30*(u>=.75)+.10*(u>=1.)


class Audit(Network222):
    def __init__(self,stream):
        super().__init__("solo222")
        self.rand=Random("IDDCD223/rights/"+str(stream))
        self.shuffle=Random("222/negative-control/"+str(stream))
        self.measures={}
        self.families={}
        self.grant=None
        self.audit=Counter()
        self.possible=Counter()
        self.found={}
        self.fork_tests={}

    def _add(self,t,src,sign,clauses,kind,parents=()):
        require(all(t>=self.measures[j].rest for j in parents),"barred parent")
        p=super()._add(t,src,sign,clauses,kind,parents)
        if p:
            ancestors=[(i,self.nodes[i].clauses,self.nodes[i].sign) for i in parents]
            self.measures[p.uid]=Obj(rest=0,sleep=0,amount=0.,score=0.,birth=ancestors,
                    dev=0.,count=0.,last_proposal=-1,last_hit=-1,last_measure=-1)
            self.audit["added"]+=1
        return p

    def _remove(self,t,p):
        self.measures.pop(p.uid)
        self.families.pop(p.uid,None)
        super()._remove(t,p)

    def _differentiate(self,t,pool):
        super()._differentiate(t,[p for p in pool if self.measures[p.uid].rest<=t])

    def _fuse(self,t,pool):
        super()._fuse(t,[p for p in pool if self.measures[p.uid].rest<=t])

    def grade(self,t,x,y,rights):
        outcomes=defaultdict(list)
        for i,p in self.nodes.items():
            if not match(p.clauses,x):
                continue
            state=self.measures[i]
            state.last_hit=t
            if rights[i]&4 and match(terms(p),x):
                state.last_proposal=t
                state.amount=.90*state.amount+1
                state.score=.90*state.score+(y-.47 if p.sign else .47-y)
                self.audit["proposal_checks"]+=1
            for j,r,hold in state.birth:
                if j in self.nodes:
                    outcomes[j].append((.47 if hold and match(r,x) else y)-(.47 if p.sign else y))
        for j,gain in outcomes.items():
            state=self.measures[j]
            self.audit["development_checks"]+=1
            value=sum(gain)/len(gain)
            state.dev=.95*state.dev+value
            state.count=.95*state.count+1
            if state.count>=5 and state.dev<-.85 and t>=state.rest:
                self.audit["development_stops"]+=1
                state.dev=state.count=0.
                state.rest=t+96

    def estimate(self,key,shrink):
        n,z=self.families.get(key,(0,0))
        return z/(n+shrink)

    def update_one(self,key,value):
        n,z=self.families.get(key,(0,0))
        self.families[key]=(.93*n+1,.93*z+value)

    def finish(self,t,d):
        q=self.grant
        if not q:
            return
        q.y.append(loss(d))
        if len(q.y)<12:
            return
        benefit=q.start_loss-reduce(add,q.y,0.)/12
        influence=[]
        for i,prob,flag,role in zip(q.ids,q.ps,q.z,q.roles,strict=True):
            u=1/prob if flag else -1/(1-prob)
            influence.append(u)
            credit=benefit*u
            self.update_one(role,credit)
            if i not in self.nodes:
                continue
            m=self.measures[i]
            m.last_measure=t
            self.update_one(i,credit)
            if self.families[i][0]>=3.5 and self.estimate(i,6)<-.08:
                m.sleep=t+64
                del self.families[i]
                self.audit["sleep"]+=1
        if q.joint:
            self.update_one(q.joint,benefit*influence[0]*influence[1])
        self.grant=None

    def select(self,n):
        out=[]
        for i,p in self.nodes.items():
            if not p.live or not p.source:
                continue
            m=self.measures[i]
            if (m.sleep<=n and m.amount>=2 and m.score>0 and self.estimate(i,6)>=-.025 and
                    all(region.live for region in p.regions)):
                self.audit["selected"]+=1
                self.audit["without_active_credit"]+=i not in self.families
                self.audit["no_settled_window"]+=m.last_measure<0
                if m.sleep:
                    self.audit["post_sleep"]+=1
                    self.audit["sleep_no_later_measurement"]+=m.last_measure<=m.sleep-64
                    self.audit["sleep_no_new_proposal"]+=m.last_proposal<=m.sleep-64
                    self.audit["sleep_no_new_personal_hit"]+=m.last_hit<=m.sleep-64
                out.append([p.sign,[[list(x) for x in part] for part in p.clauses]])
        return dict(format=VERSION,rules=out)

    def open(self,t,d,own,foreign,values,archived,branch,n):
        # Build sets of sites suspended by each vote combo. In particular, test
        # every opponent even when that opponent is non-pivotal in isolation.
        baseline=[[0.,0.] for _ in values]
        for i in own:
            sign,items=values_by_id(self.nodes[i],values)
            for j,level in enumerate(items):
                baseline[j][sign]=max(baseline[j][sign],level)
        extra={i:values_by_id(self.nodes[i],values) for i in foreign}
        against={s:[i for i in foreign if extra[i][0]!=s] for s in (0,1)}
        def vote(*ids):
            bits=0
            for j,(a,b) in enumerate(baseline):
                for i in ids:
                    sign,weights=extra[i]
                    if sign:
                        b=max(b,weights[j])
                    else:
                        a=max(a,weights[j])
                if b-a>.06:
                    bits+=1<<j
            return bits
        original=vote()
        single={i:vote(i) for i in foreign}
        effects={i:v^original for i,v in single.items() if v!=original}
        self.audit["matches"]+=len(foreign)
        self.audit["no_increment"]+=len(foreign)-len(effects)
        if not effects:
            return
        high=max(d)>=.55
        groups=defaultdict(list)
        for i,mask in effects.items():
            p=self.nodes[i]
            k=(p.operation,p.sign,high)
            z=self.measures[i]
            score=1.1*(z.score/(z.amount+5))+.6*(margin(p)-.1)
            score+=3*(.65*self.estimate(i,6)+.35*self.estimate(k,12))
            score-=.03*(sum(map(len,p.clauses))-1)
            groups[p.sign,mask].append((score,-i))
        top=[]
        equal={}
        for (sign,mask),members in groups.items():
            bins=defaultdict(list)
            for item in members:
                sig=tuple(vote(-item[1],k) for k in against[sign]) if len(members)>1 else ()
                bins[sig].append(item)
            self.audit["duplicates"]+=len(members)-len(bins)
            self.audit["context_rescued"]+=len(bins)-1
            for choices in bins.values():
                best=max(choices)
                top.append(best)
                equal[-best[1]]=sorted(-uid for s,uid in choices if (s,uid)!=best)
        top.sort(reverse=True)
        keep=top[:2]
        ids=[-u for _,u in keep]
        role=[(self.nodes[i].operation,self.nodes[i].sign,high) for i in ids]
        diff=[effects[i] for i in ids]
        pair=None
        if len(ids)==2:
            pair=(int(role[0][1]==role[1][1]),bool(diff[0]&diff[1]))
            self.audit["same_group"]+=role[0]==role[1]
            self.audit["same_group_and_overlap"]+=role[0]==role[1] and pair[1]
        bonus=self.estimate(pair,24) if pair else 0.
        ps=[.15+.65/(1+exp(-max(-12.,min(12.,-1.15+3*s+1.5*bonus)))) for s,_ in keep]
        z=[self.rand.random()<p for p in ps]
        expected=next(archived,None)
        require(expected is not None and expected[:6]==[t+1,ids,[["role",*k] for k in role],diff,ps,z],
                "wrong pre-decision authorization",t+1,ids,ps,expected)
        self.grant=Obj(ids=ids,roles=role,ps=ps,z=z,joint=pair,start_loss=loss(d),start=t+1,y=[])
        self.audit["starts"]+=1
        self.audit["pairs"]+=int(pair is not None)
        if branch and t+12<=n:
            probes={}
            for i in ids:
                if equal[i] and "copy" not in probes:
                    probes["copy"]=(i,equal[i][0])
                for k in against[self.nodes[i].sign]:
                    if single[k]==original and vote(i,k)!=single[i]:
                        probes.setdefault("veto",(i,k))
            for kind,(a,b) in probes.items():
                self.possible[kind]+=1
                key=(kind,(t-1024)//608)
                if key not in self.found:
                    self.found[key]=t+1
                    self.fork_tests[t+1,kind]=(a,b)

    def access(self,t,d,book,scope,cut,archive,branch,n):
        masks={}
        awake=bool(self.memory.recent and self.memory.recent[-1][0]>t-64)
        personal=[]
        external=[]
        for i,p in self.nodes.items():
            state=self.measures[i]
            m=1+16*(state.rest<=t)
            if awake and state.sleep<=t:
                m+=2
                if p.live:
                    m+=4
                    if t>=cut:
                        (external if p.source else personal).append(i)
            masks[i]=m
        allowed=max(d)<.75
        items=[(s,self.memory.encode(t,v)) for s,v in book.items()
               if s not in scope and v[2]+1<t] if awake and t>=cut else []
        if allowed and self.grant is None and external:
            self.open(t,d,personal,external,[x for s,x in items],archive,branch,n)
        if allowed and self.grant:
            personal.extend(i for i,z in zip(self.grant.ids,self.grant.z,strict=True)
                            if z and i in external)
        for i in personal:
            masks[i]|=8
        return masks,items


def values_by_id(p,values):
    weight=max(.01,margin(p))
    active=terms(p)
    return p.sign,[weight if match(active,x) else 0. for x in values]


def replay(k,scene,n,stream,row,packet=None,fork=None,shuffle=False):
    cut=0 if packet is not None else 1024
    state,ticks,_,_=calendar(k,scene,n)
    g=Audit(stream)
    teacher=Teacher222() if cut else None
    if packet is not None:
        g.transplant(0,packet)
    field=Field221()
    book={}
    ledger=sha256()
    proposals=sha256()
    windows=iter(row["windows"])
    flags=decode(row["masks"],n)
    for t,((code,_),tick) in enumerate(zip(SHORT.iter_unpack(decode(row["actions"],n)),ticks,strict=True)):
        site=state[0]
        old=book[site][0] if site in book else None
        feature=g.memory.encode(t,book[site]) if site in book else None
        scope=field.occasion.base if field.eligible(t,"adaptive222") else ()
        masks,items=g.access(t,state[1],book,scope,cut,windows,fork is not None,n)
        ledger.update(repr((tuple(masks.items()),g.grant.start if g.grant else None)).encode())
        ready=[]
        for uid,mask in masks.items():
            if mask&8:
                p=g.nodes[uid]
                ready.append((p.source*2+p.sign,uid,terms(p),max(.01,margin(p))))
        decisions=[]
        prediction=None
        bits=0
        for pos,x in items:
            ids=[0]*4
            score=[0.]*4
            for j,uid,conds,wt in ready:
                if score[j]<wt and match(conds,x):
                    ids[j],score[j]=uid,wt
            w=max(score[1],score[3])-max(score[0],score[2])
            if any(ids):
                decisions.append((SITES212[pos],tuple(ids),w))
            if w>.06:
                bits+=1<<pos
            if pos==site:
                prediction=w>.06
        require(bits==int.from_bytes(flags[3*t:3*t+3],"little"),"unverified station mask",k,scene,t)
        proposals.update(repr((t,tuple(decisions))).encode())
        cmd=code&7
        updated,_,_,hit,done,_,intake,fee=physical(state,tick,t,cmd,(code>>3)&511)
        actual=Obj(action=cmd,site=site,gaps=updated[1],after=Obj(site=updated[0]),
                   intake=intake,expense=fee)
        if hit:
            new=intake.index(max(intake))
            book[site]=(new,None,t,None)
            if feature is not None and old is not None:
                g.grade(t+1,feature,int(old!=new),masks)
            g.feedback(t+1,site,old,new,feature,prediction)
            if teacher:
                teacher.observe(t+1,site,old,new)
        else:
            g.advance(t+1)
        field.step(t+1,state[1],actual,old,book,done and not hit,"adaptive222")
        if teacher is not None:
            if (t+1)%4==0 and g.memory.recent:
                advice=teacher.mask(t+1,book)
                labels=[int(s in advice) for s in book]
                if shuffle:
                    g.shuffle.shuffle(labels)
                g.demonstrate(t+1,[(g.memory.encode(t+1,v),y) for v,y in zip(book.values(),labels)])
            if t+1==cut:
                g.sever(t+1)
                teacher=None
        g.finish(t+1,updated[1])
        state=updated
    require(next(windows,None) is None and ledger.hexdigest()==row["rights"] and
            proposals.hexdigest()==row["trace"],"trace changed",k,scene)
    for key in ("added","development_stops","proposal_checks","development_checks","starts","pairs",
                "matches","no_increment","context_rescued","duplicates","sleep"):
        require(g.audit[key]==row["summary"][key],"failed reconstruction",key,k,scene)
    require(g.packet()==row["all"] and g.select(n)==row["selected"],"wrong export",k,scene)
    if fork is not None:
        expect={(r["start"],kind):(test["lead"],test["extra"]) for r in fork["forks"]
                for kind,test in r["tests"].items()}
        require(g.fork_tests==expect and dict(g.possible)==fork["eligible"],"wrong alternate structure")
    g.audit.update(dict(paths=1,steps=n))
    return g.audit


def jobs(data,folder):
    for row in load_rows(FORK):
        yield "fork",row["seed"],row["scene"],2240,row["stream"],row["factual"],None,row,False
    if folder:
        inputs=(next(load_rows(path)) for path in sorted(folder.glob("*.jsonl.gz")))
    else:
        inputs=load_rows(data)
    for row in inputs:
        k,c,n,stream=(row[tag] for tag in ("seed","case","steps","stream"))
        group=row["group"]
        if group=="transfer":
            yield group,k,c,n,stream,row["arms"]["filtered"],row["packets"]["filtered"],None,False
        else:
            if group=="relation" and c=="pair":
                yield "sham_donor",k,c,n,stream,row["arms"]["sham223"],None,None,True
                group="real_donor"
            yield group,k,c,n,stream,row["arms"][OWN],None,None,False


def worker(descriptor):
    item,cache,source=descriptor
    key=sha256((source+jsonline(item)).encode()).hexdigest()
    path=cache/(key+".json") if cache else None
    if path and path.exists():
        metrics=json.loads(path.read_bytes())
    else:
        metrics=dict(replay(*item[1:]))
        if path:
            save_json(path,metrics)
    return item[:3],metrics


def calculate(data,workers,folder=None,cache=None):
    code=digest(HERE/"audit_rights223.py")
    groups=defaultdict(Counter)
    unique=set()
    with ProcessPoolExecutor(workers) as pool:
        tasks=((row,cache,code) for row in jobs(data,folder))
        for i,(ident,metric) in enumerate(pool.map(worker,tasks),1):
            require(ident not in unique,"duplicate item")
            unique.add(ident)
            groups[ident[0]].update(metric)
            if i%40==0:
                print("rights",i,flush=True)
    views={k:dict(v) for k,v in groups.items()}
    total=sum(q["steps"] for q in views.values())
    if not folder:
        require({k:v["paths"] for k,v in views.items()}==
            dict(fork=64,real_donor=40,sham_donor=40,relation=120,guard=72,long=12,transfer=80)
            and total==1149760,"wrong audit sample")
    return dict(source=code,primary=None if folder else digest(data),forks=digest(FORK),
                traces=len(unique),total=total,groups=views)


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--workers",type=int,default=2)
    cli.add_argument("--data",type=Path,default=DATA)
    cli.add_argument("--partial",type=Path)
    cli.add_argument("--cache",type=Path)
    cli.add_argument("--save",type=Path)
    opt=cli.parse_args()
    report=calculate(opt.data,opt.workers,opt.partial,opt.cache)
    if opt.save:
        require(not opt.partial,"cannot publish partial data")
        save_json(opt.save,report)
    elif not opt.partial:
        require(report==json.loads(REPORT.read_bytes()),"different ballots")
    print(jsonline(report))
