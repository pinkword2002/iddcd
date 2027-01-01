"""Independent ballot replay from physical receipts and the earlier 221/222 engines.

The 12/48-step numeric grades supplied here are checked separately in check224.
No 224 policy is called. We independently rebuild the active graph, eligibility,
pre-treatment priorities, vote draws, vetoes, child G pauses and selected export.
"""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import batched
from math import exp
from pathlib import Path
from random import Random
from types import SimpleNamespace as Obj
from unittest.mock import patch
import json

import audit_rights223 as old
from audit_rights223 import margin,match,terms,values_by_id
from check218 import require
from data219 import HERE,load_rows,digest,save_json,jsonline

ARCHIVE=HERE/"runs224.jsonl.gz"
OUT=HERE/"ledger224.json"


def record(book,key,value):
    count,paid=book.get(key,(0.,0.))
    book[key]=.93*count+1.,.93*paid+value


def mean(book,key,prior):
    count,paid=book.get(key,(0.,0.))
    return paid/(count+prior)


def logit(v):
    return 1./(1.+exp(-min(12.,max(-12.,v))))


def signed(p):
    labels=[y for x,y in p.history][-6:]
    return (2*p.sign-1)*(sum(labels)-.47*len(labels))/(2+len(labels))


def risk(p,v,t):
    if len(p.history)>=4 and signed(p)<-.045:
        return "prediction"
    if v.freeze>t:
        return "return"
    return None


class Observer(old.Audit):
    def __init__(self,stream,row,guard):
        super().__init__(stream)
        self.long={}
        self.menu={}
        self.pair={}
        self.draw=Random("IDDCD224/slate/"+str(stream))
        self.due={}
        self.study=row
        self.details=iter(row["value224"])
        self.safety=guard

    def _add(self,t,src,sign,clauses,kind,parents=()):
        p=super()._add(t,src,sign,clauses,kind,parents)
        if p is not None:
            m=self.measures[p.uid]
            m.freeze=m.seen=0
            m.forecast=mean(self.long,("new",kind,sign),10.) if parents and src else None
        return p

    def _remove(self,t,p):
        self.long.pop(p.uid,None)
        self.pair={k:v for k,v in self.pair.items() if p.uid not in k}
        super()._remove(t,p)

    def grade(self,t,x,y,rights):
        parents=set()
        for i,p in self.nodes.items():
            if not match(p.clauses,x):
                continue
            if rights[i]&4 and match(terms(p),x):
                self.audit["proposal_checks"]+=1
                m=self.measures[i]
                m.amount=.9*m.amount+1.
                m.score=.9*m.score+(y-.47 if p.sign else .47-y)
                self.audit["proposal_wins"]+=p.sign==y
            parents.update(j for j in p.parents if j in self.nodes)
        self.audit["development_checks"]+=len(parents)

    def norm(self,k,f):
        def value(table):
            return .65*mean(table,k,6.)+.35*mean(table,f,12.)
        return .45*value(self.families)+.55*value(self.long)

    def open(self,t,d,own,foreign,values,archived,branch,n):
        self.audit["screens"]+=len(foreign)
        notices={i:risk(self.nodes[i],self.measures[i],t) for i in foreign}
        self.audit["danger"]+=list(notices.values()).count("prediction")
        self.audit["cooling"]+=list(notices.values()).count("return")
        eligible=[i for i in foreign if not self.safety or not notices[i]]
        self.audit["matches"]+=len(eligible)
        if not eligible:
            return
        high=max(d)>=.55
        table={i:values_by_id(self.nodes[i],values) for i in own+eligible}
        personal=[[0.,0.] for _ in values]
        for i in own:
            col,seq=table[i]
            for v,x in zip(personal,seq,strict=True):
                v[col]=max(v[col],x)
        def vote(*ids):
            result=0
            for j,(lo,hi) in enumerate(personal):
                for i in ids:
                    col,v=table[i]
                    if col:
                        hi=max(hi,v[j])
                    else:
                        lo=max(lo,v[j])
                if hi-lo>.06:
                    result|=1<<j
            return result
        base=vote()
        diffs={i:vote(i)^base for i in eligible}
        live=[i for i in eligible if diffs[i]]
        self.audit["no_increment"]+=len(diffs)-len(live)
        if not live:
            return
        rates={}
        roles={}
        groups=defaultdict(list)
        pairs={}
        for i in eligible:
            p=self.nodes[i]
            v=self.measures[i]
            k=(p.operation,p.sign,high)
            roles[i]=k
            rate=.80*(v.score/(v.amount+5.))+.35*signed(p)+.65*(margin(p)-.1)
            rates[i]=rate+5.*self.norm(i,k)-.03*(sum(map(len,p.clauses))-1)
            if diffs[i]:
                rivals=[]
                for j in eligible:
                    if p.sign!=self.nodes[j].sign:
                        pairs[i,j]=vote(i,j)^base
                        rivals.append(pairs[i,j])
                groups[p.sign,diffs[i],tuple(rivals)].append((rates[i],-i,diffs[i]))
        self.audit["duplicates"]+=len(live)-len(groups)
        self.audit["context_rescued"]+=len(groups)-len({s[:2] for s in groups})
        order=sorted((max(options) for options in groups.values()),reverse=True)
        shortlist=order[:2]
        veto=[]
        for v,j,x in order:
            for i in eligible:
                if diffs[i] or (-j,i) not in pairs:
                    continue
                flip=pairs[-j,i]^x
                if flip:
                    veto.append((v+.5*rates[i]+.04*flip.bit_count()/x.bit_count(),
                                 (v,j,x),(rates[i],-i,0),flip))
        self.audit["veto_available"]+=len(veto)
        guard=False
        ticket=None
        if veto:
            self.audit["veto_considered"]+=1
            _,one,two,change=max(veto)
            p=.2+.6*logit(35.*mean(self.menu,high,12.))
            draw=self.draw.random()
            guard=draw<p
            if guard:
                self.audit["veto_chosen"]+=1
                shortlist=[one,two]
            ticket=[["guard",high],p,draw,guard,-one[1],-two[1],change]
        ids=[-x[1] for x in shortlist]
        data=next(self.details,None)
        expected=next(archived,None)
        require(expected is not None and data is not None,"missing window",t)
        k,labels,names,delta,ps,bits,settled=expected
        require(k==t+1 and labels==ids and delta==[x[2] for x in shortlist] and
                names==[["role",*roles[i]] for i in ids] and data[3]==ticket and
                data[4]==[notices[i] for i in ids],"proposal slate changed",k,t,ids,labels)
        for i,y in zip(ids,data[5],strict=True):
            u=self.nodes[i]
            require(y==[u.operation,u.sign,list(u.parents),self.measures[i].forecast],
                    "birth or lineage changed",i,y)
        bonus=0.
        key=None
        if len(ids)==2:
            key=(guard,names[0][2]==names[1][2],bool(delta[0]&delta[1]))
            bonus=.45*mean(self.families,key,30.)+.55*mean(self.long,key,30.)
        actual=[.15+.65*logit(-.95+3.*rates[i]+3.*bonus) for i in ids]
        require(ps==actual and bits==[self.rand.random()<x for x in actual],
                "independent probabilities disagree",k,ps,actual)
        self.grant=Obj(ids=ids,z=bits,start=k,key=key,roles=[roles[i] for i in ids],
                       extra=data,early=settled,guard=guard)
        self.due[k+47]=self.grant
        self.audit["starts"]+=1
        self.audit["pairs"]+=int(len(ids)==2)

    def finish(self,t,d):
        if t in self.due:
            r=self.due.pop(t)
            meta=r.extra[3]
            targets=r.extra[5]
            capacity,_,_,action=r.extra[6]
            average,values,synergy=r.extra[7]
            parents=defaultdict(list)
            for i,k,child,v,flag in zip(r.ids,r.roles,targets,values,action,strict=True):
                record(self.long,k,v)
                if child[2]:
                    record(self.long,("new",*child[:2]),v)
                    for p in child[2]:
                        if p in self.measures:
                            parents[p].append((v,flag))
                if i in self.measures:
                    record(self.long,i,v)
                    m=self.measures[i]
                    m.seen+=flag==1
                    if (self.safety and flag==1 and self.long[i][0]>=2.7 and
                            mean(self.long,i,6.)<-.024 and t>=m.freeze):
                        m.freeze=t+48
                        self.audit["lag_holds"]+=1
            if r.key:
                record(self.long,r.key,synergy)
            if r.guard and all(i in self.measures for i in r.ids):
                pair=tuple(r.ids)
                total,cross,evidence=self.pair.get(pair,(0.,0.,0))
                p,q=self.probs[r.start]
                mass=sum((p if n&1 else 1-p)*(q if n&2 else 1-q) for n in capacity)
                effect=((3 in capacity)-(0 in capacity))*(r.extra[2]-average)/mass
                self.pair[pair]=(.95*total+effect,.95*cross+synergy,evidence+int(action[1]==1))
                self.audit["pair_grades"]+=1
            for parent,updates in parents.items():
                q=self.measures[parent]
                q.count=.95*q.count+1.
                q.dev=.95*q.dev+sum(v for v,f in updates)/len(updates)
                seen=any(f==1 for v,f in updates)
                self.audit["growth_records"]+=1
                self.audit["growth_action"]+=seen
                if q.count>=2.7 and q.dev<-.16 and t>=q.rest and seen:
                    q.count=q.dev=0.
                    q.rest=t+96
                    self.audit["development_stops"]+=1
            if meta:
                (_,high),p,_,z,*_=meta
                value=(r.extra[2]-average)*(1./p if z else -1./(1.-p))
                record(self.menu,high,value)
                self.audit["meta_updates"]+=1
        if self.grant and t==self.grant.start+11:
            g=self.grant
            for i,f,u in zip(g.ids,g.roles,g.early[1],strict=True):
                record(self.families,f,u)
                if i in self.measures:
                    self.measures[i].last_measure=t
                    record(self.families,i,u)
            if g.key:
                record(self.families,g.key,g.early[2])
            self.grant=None

    def verify_export(self,n):
        require(next(self.details,None) is None,"unconsumed exposure")
        rows=self.study["packet224"]
        eligible={}
        positives=set()
        for i,p in self.nodes.items():
            m=self.measures[i]
            if (not p.source or not p.live or m.amount<2 or m.score<=0
                    or risk(p,m,n) or any(not reg.live for reg in p.regions)):
                continue
            eligible[i]=[p.sign,[[list(ref) for ref in c] for c in p.clauses]]
            if m.seen and mean(self.long,i,6.)>0:
                positives.add(i)
        chosen=positives.copy()
        for (i,j),(team,cross,seen) in self.pair.items():
            if seen and team>0 and cross>0 and i in eligible and j in eligible:
                chosen.update((i,j))
        require(rows["all"]==self.study["all"] and rows["legacy"]==self.study["selected"] and
                rows["positive"]["rules"]==[p for i,p in eligible.items() if i in positives] and
                rows["joint"]["rules"]==[p for i,p in eligible.items() if i in chosen],
                "transfer certificate")
        for key in ("growth_action","growth_records","veto_available","veto_chosen",
                    "veto_considered","meta_updates","proposal_wins","lag_holds",
                    "danger","cooling","screens","pair_grades"):
            require(self.audit[key]==self.study["summary"][key],"screen changed",key)
        self.audit["added_by_pair"]=len(chosen-positives)


def targets(row):
    group=row["group"]
    if group=="transfer":
        return ("joint","all","unsafe")
    if group=="relation" and row["case"]=="pair":
        return ("adaptive224","sham224")
    return ("adaptive224",)


def replay(r):
    summary=Counter()
    for m in targets(r):
        a=r["arms"][m]
        stream=r["stream"]
        u=Observer(stream,a,m!="unsafe")
        u.probs={w[0]:w[4] for w in a["windows"]}
        packet=r["packets"][m] if r["packets"] else None
        with patch.object(old,"Audit",return_value=u):
            if r["group"]=="duration":
                import duration223
                with patch.object(old,"calendar",duration223.calendar):
                    old.replay(r["seed"],r["case"],r["steps"],stream,a)
            else:
                old.replay(r["seed"],r["case"],r["steps"],stream,a,packet,shuffle=m=="sham224")
        u.verify_export(r["steps"])
        summary.update(u.audit)
    return summary


def run(archive,workers):
    metrics=Counter()
    with ProcessPoolExecutor(workers) as pool:
        for i,group in enumerate(batched(load_rows(archive),12),1):
            for info in pool.map(replay,group):
                metrics.update(info)
            if i%3==0:
                print(i*12,metrics["steps"],flush=True)
    require(metrics["paths"]==1176 and metrics["steps"]==2979840,"coverage",metrics)
    return dict(archive=digest(archive),metrics=dict(metrics))


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("--data",type=Path,default=ARCHIVE)
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--save",type=Path)
    parser.add_argument("--dev",action="store_true")
    args=parser.parse_args()
    if args.dev:
        for tag in ("relation","transfer"):
            r,=load_rows(HERE/".runtime"/"rows224"/("dev-"+tag+".gz"))
            print(replay(r))
    else:
        result=run(args.data,args.workers)
        if args.save:
            require(not args.save.exists(),"choose new destination")
            save_json(args.save,result)
        else:
            require(result==json.loads(OUT.read_bytes()),"different reconstruction")
        print(jsonline(result))
