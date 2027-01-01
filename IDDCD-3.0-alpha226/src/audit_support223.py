"""Post-freeze descriptive support audit. No altered action is ever settled."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from unittest.mock import patch

import audit223 as run
from data219 import HERE,digest,jsonline,load_rows,save_json
from mind223 import Individual223
from network222 import VERSION
from rights223 import Rights223,P,D

FILE="audit_support223.json"
CALM=(.1,)*5


def fixture(literals):
    """Feature-level example using a zero-credit packet and 13 subsequent measurements."""
    g=Rights223("adaptive223",148)
    g.transplant(0,dict(format=VERSION,rules=[[d,[[list(test)]]] for d,test in literals]))
    # Thirteen successful revisits, no arrival at the same station less than nine ticks apart.
    ledger={1:("T",1),2:("A",0),3:("B",0),4:("C",0),5:("D",0),6:("X",2),
            30:("X",4),34:("E",1),35:("F",1),57:("R",1)}
    for t,station in zip((45,59,73,87),"ABCD",strict=True):
        ledger[t]=(station,1)
        ledger[t+1]=("E",1)
        ledger[t+2]=("F",1)
    book={}
    for t in range(1,90):
        if t not in ledger:
            g.advance(t)
            continue
        site,new=ledger[t]
        previous=book.get(site)
        old=previous[0] if previous else None
        if previous:
            assert t-previous[2]-1>=9
        f=g.memory.encode(t-1,previous) if previous else None
        g.feedback(t,site,old,new,f,None)
        book[site]=(new,0,t-1,0)
    assert len(g.nodes)==2 and all(n.live for n in g.nodes.values())
    # Hold the visible domain fixed. The rest of the book is out of scope here.
    g.force=(True,)
    lens=set(book)-{"T","R"}
    g.prepare(89,book,lens,CALM,0)
    assert g.opened["ids"]==(1,)
    return g,book,lens


def fixture_result():
    out={}
    for name,tests in (("veto",((1,(4,40,0)),(0,(0,8,1)))),
                       ("duplicate",((1,(4,40,0)),(1,(4,32,0))))):
        g,book,lens=fixture(tests)
        members=[(p.margin,p) for p in g.nodes.values()]
        def decisions(t):
            rows={}
            for s in ("T","R"):
                x=g.memory.encode(t,book[s])
                rows[s]=[int(g.evaluate(x,[members[j] for j in subset])[0])
                         for subset in ((),(0,),(1,),(0,1))]
            return rows
        row=dict(offered=list(g.opened["ids"]),margin=[q for q,p in members],
                 current=decisions(89),eligible=[p.uid for w,p in g.eligible()])
        if name=="veto":
            assert row["current"]==dict(T=[0,1,0,0],R=[0,0,0,0])
            assert g.meter["no_increment"]==1
        else:
            assert g.meter["duplicates"]==1 and row["current"]==dict(T=[0,1,1,1],R=[0,0,0,0])
            g.advance(90)
            g.settle(90,CALM)
            g.prepare(90,book,lens,CALM,0)
            row["next"]=decisions(90)
            assert g.opened is None and row["next"]["R"]==[0,0,1,1]
        out[name]=row
    return out


class Watch(Individual223):
    """Observe action-boundary records after the real plan is already frozen."""
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.parts=Counter()
        self.opportunities={}
        self.first_example={}

    def _navigate(self,o,d):
        result=super()._navigate(o,d)
        self.observe(o,d)
        return result

    def note(self,key,evidence):
        stamp=self.network222.block["start"]
        self.opportunities.setdefault(key,set()).add(stamp)
        self.first_example.setdefault(key,dict(start=stamp,step=self.t+1,**evidence))

    def observe(self,o,d):
        g=self.network222
        if g.block is None or max(d)>=.75:
            return
        offer=g.opened
        if not offer and not getattr(self,"alternates",()):
            return
        if not offer and self.alternates[0][0]!=g.block["start"]:
            return
        current={p.uid:(max(.01,p.margin),p) for p in g.nodes.values()
                 if g.rights[p.uid]&P and g.profile[p.uid]["cap"]&D}
        foreign=[i for i,(_,p) in current.items() if p.source]
        own=[v for v in current.values() if not v[1].source]
        active=[p.uid for _,p in g.eligible() if p.source]
        x=[(site,g.memory.encode(self.t,k)) for site,k in self.wm.service.items()
           if site not in self._lens221 and k[2]+1<self.t]
        def mask(*external):
            ready=own+[current[j] for j in external]
            return tuple(site for site,q in x if g.evaluate(q,ready)[0])
        true_mask=mask(*active)
        assert true_mask==self._report222["mask"]
        if offer:
            self.parts["open"]+=1
            self.parts["admitted"]+=bool(active)
            self.parts["one"]+=len(active)==1
            self.alternates=[]
            baseline=mask()
            single={i:mask(i) for i in foreign}
            for p in offer["ids"]:
                assert single[p]!=baseline
                sign=current[p][1].sign
                for q in foreign:
                    if single[q]==baseline and current[q][1].sign!=sign and mask(p,q)!=single[p]:
                        self.note("veto_candidate",dict(primary=p,backup=q))
                        if active==[p]:
                            self.note("veto_one",dict(primary=p,backup=q))
                    if p==q or single[p]!=single[q] or current[q][1].sign!=sign:
                        continue
                    # Reconstruct the same-state signature independently via actual masks.
                    if any(mask(p,s)!=mask(q,s) for s in foreign if current[s][1].sign!=sign):
                        continue
                    assert q not in offer["ids"]
                    self.note("duplicate_candidate",dict(primary=p,backup=q))
                    if p in active:
                        other=[s for s in active if s!=p]
                        assert mask(*other,q)==true_mask
                        self.alternates.append((offer["start"],p,q))
                        self.note("duplicate_admitted",dict(primary=p,backup=q))
            return
        for stamp,p,q in self.alternates:
            if p in active and q in foreign:
                self.note("still_eligible",dict(primary=p,backup=q))
                alternative=mask(*(q if i==p else i for i in active))
                if alternative!=true_mask:
                    self.note("later_distinct",dict(primary=p,backup=q,
                              sites=len(set(alternative)^set(true_mask))))

    def output(self):
        return dict(counts={**self.parts,**{k:len(v) for k,v in self.opportunities.items()}},
                    earliest=self.first_example)


def replicate(seed,row):
    state=(Watch(714,stream=run.stream(seed),teacher_steps=1024),run.Habitat212(seed,"pristine"),run.Witness())
    train,tests,urgent=run.calendar(seed,state[1].law.copy())
    measurements={}
    with run.cached(),patch.object(run.Habitat212,"__getattribute__",run.NoWorld.read),run.record_calls() as calls:
        prior,_=run.path(state,"11",train,calls)
        assert jsonline(prior)==jsonline(row["train"])
        for tag in run.SCENES:
            copy=run.clone(*state)
            replay,_=run.path(copy,"11",tests[tag],calls,prior["meter"],urgent)
            assert jsonline(replay)==jsonline(row["forks"]["11"]["scene"][tag])
            measurements[tag]=copy[0].output()
    return measurements


def analyze(root):
    archive=root/run.DATA
    report=json.loads((root/run.REPORT).read_bytes())
    run.require(report["meta"]==run.stamp() and digest(archive)==report["sha256"],"wrong source")
    inputs=load_rows(archive)
    cohort=[]
    for seed in run.SEEDS[:16]:
        row=next(inputs)
        assert row["seed"]==seed and row["arm"]=="11"
        cohort.append(dict(seed=seed,probes=replicate(seed,row)))
        next(inputs)
        next(inputs)
    totals={}
    for tag in run.SCENES:
        n=Counter()
        w=Counter()
        for item in cohort:
            info=item["probes"][tag]["counts"]
            n.update(info)
            w.update({k:int(v>0) for k,v in info.items()})
        totals[tag]=dict(counts=dict(n),worlds=dict(w))
    return dict(source=digest(HERE/"audit_support223.py"),archive=digest(archive),
                fixtures=fixture_result(),rechecked=55296,summary=totals,rows=cohort)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--root",type=Path,default=HERE)
    p.add_argument("--write",action="store_true")
    opt=p.parse_args()
    output=opt.root/FILE
    result=analyze(opt.root)
    if opt.write:
        assert not output.exists()
        save_json(output,result)
    else:
        run.require(json.loads(output.read_bytes())==result,"different opportunities")
    print(jsonline(result["summary"]))
