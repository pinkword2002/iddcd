"""Independent challenge. No import from the main study, its worlds file or scores.

Only this evaluator has access to hidden flags. Only the publicly observed packet,
current need gaps and actual receipt cross into the subject. Single process.
"""
from collections import Counter, deque
from copy import deepcopy
from dataclasses import asdict, replace
import json
from pathlib import Path
from random import Random
from statistics import fmean
from tempfile import TemporaryDirectory
from unittest.mock import patch

from memory215 import event215, recall215
from mind215 import Individual215
from models214 import Competition214
from prev212 import LABELS179, SITES212, development139
from scenes214 import Habitat214
from world213 import EvidencePort213

ROOT = Path(__file__).resolve().parent
STEPS = 448
SUBJECT = "independent-review"
EPOCH = 11
ROUTES = {
    "normal": (("IN","C","P","U"),("U","P","C","ACT")),
    "direct": (("IN","C","U"),("U","C","ACT")),
    "familiar": (("IN","P","U"),("U","P","ACT"))}


def check(ok, *where):
    if not ok:
        raise AssertionError(where)


def data(x):
    return json.dumps(x, sort_keys=True, allow_nan=False, ensure_ascii=False)


def must_reject(fn, *args):
    try:
        fn(*args)
    except (ValueError, TypeError, RuntimeError):
        return
    raise AssertionError("accepted an invalid packet")


def check_cost(o, before, rates, action, tokens, r):
    effort = .0013*(action in (1,2,3)) + .003*(action in (4,5)) + .009*(action==6) + .000012*tokens
    charge = effort, .008*o.weather, 0., 0., .005*(o.help==1)
    check(charge==r.expense and (action,r.site)==(r.action,o.site), "cost mismatch",r.serial)
    gaps = tuple(min(1.,max(0.,g+b+c-y)) for g,b,c,y in zip(before,rates,charge,r.intake,strict=True))
    check(gaps==r.gaps, "need accounting",r.serial)
    return sum(gaps)/5, int(max(gaps)>=.75)


def hostile_index():
    """An index may filter by ID but cannot supply, duplicate or rewrite facts."""
    checks = 0
    for actor in ("A","主体乙"):
        for epoch in (0,11):
            site=(True,0,1)
            good=event215(actor,epoch,3,site,4,True)
            wrong=[event215(actor+"x",epoch,1,site,4,False),
                   event215(actor,epoch+1,2,site,4,False),
                   event215(actor,epoch,4,site,4,False),
                   dict(good,origin="copy"),dict(good,kind="trial")]
            for reverse in (False,True):
                for contaminant,retained in ((good,True),(dict(good,success=False),False),
                                              (dict(good,status="revoked"),False)):
                    test=wrong+[good,contaminant]
                    if reverse:
                        test.reverse()
                    rows=recall215(test,actor,epoch,4,site,exact=False)
                    check(rows==((good,) if retained else ()),"evidence filter",test)
                    checks+=1
            check(not recall215([good],actor,epoch,4,site,candidate_ids=("absent",)), "foreign ID")
            check(not recall215([good],actor,epoch,4,site,revoked=[good["id"]]),"withdrawal")
            checks+=2
    return checks


class Transient(Habitat214):
    """Two unobserved one-step mechanisms with the same next public observation."""
    restore = None

    def _change(self):
        if self.restore is not None:
            site,original=self.restore
            self.law[site]=original
            self.restore=None
        super()._change()


def twin_challenge(ctor):
    """On first attempt one key fails for opposite reasons. Never feed a hypothetical outcome."""
    a=ctor(714,actor=SUBJECT,epoch=EPOCH)
    w=Transient(2168000,"switch")
    for n in range(1,STEPS+1):
        clone=deepcopy(a,{id(a.port.bank):a.port.bank})
        action=a.decide(w.public,w.gaps)
        if (action not in (4,5) or not w.public.ready or a.last["kind"]=="trial"
                or a._query is None or a.models.n<3):
            a.receive(w.step(action,a.last["tokens"]))
            continue
        worlds=[]
        for blocked in (False,True):
            env=deepcopy(w)
            site=env.site
            env.restore=(site,env.law[site])
            env.law[site]=(env.law[site][0],action-4 if blocked else 5-action)
            env._fault=blocked
            worlds.append(env)
        before=data(clone.trust.report())
        result=[]; hidden=[]; decisions=[]
        for env in worlds:
            m=deepcopy(clone,{id(clone.port.bank):clone.port.bank})
            picked=m.decide(env.public,env.gaps)
            check(picked==action and m.last==a.last,"nonpublic input",n)
            decisions.append(data(getattr(m,"trace216",{})))
            # A separate evaluator-only clone assesses the unselected key.
            tokens=m.last["tokens"]
            hidden.append(any(deepcopy(env).step(9-action,tokens).intake))
            r=env.step(action,tokens)
            check(not any(r.intake),"not a failure")
            m.receive(r)
            cf=m.counterfactual()
            check(cf["would_serve"] is None and cf["bounds"]==(0.,1.),"invented potential outcome")
            check(data(m.trust.report())==before,"penalized witness for ambiguous failure")
            result.append(r)
        check(result[0]==result[1] and decisions[0]==decisions[1] and hidden==[True,False],
              "twins are distinguishable")
        return dict(step=n,site=site,action=action,attributed=a.last.get("attributed"),
                    alternate_served=hidden,identical_receipts=True,trust_unchanged=True,
                    claim_for_unknown_key=None)
    raise AssertionError("no testable attributed failure")


def schedule(seed):
    """Exogenous episodes of local/all-station unavailability, hidden from agent."""
    rng=Random(f"independent216/{seed}")
    phases=[]
    while len(phases)<768:
        vulnerable=frozenset(rng.sample(SITES212,10))
        for name,lo,hi,affected in [
                ("open",95,134,frozenset()),("local",46,95,vulnerable),
                ("all",12,31,frozenset(SITES212)),("recovery",96,132,frozenset())]:
            phases.extend([(name,affected)]*rng.randint(lo,hi))
    return phases[:768]


def stress(ctor,seed):
    a=ctor(714)
    w=Habitat214(seed,"clean")
    stages=Counter()
    costs=Counter()
    worst=streak=0
    total=severe=0
    for phase,blocked in schedule(seed):
        o,d,rates=w.public,w.gaps,w.rates
        w._fault=w.site in blocked
        action=a.decide(o,d)
        r=w.step(action,a.last["tokens"])
        gap,high=check_cost(o,d,rates,action,a.last["tokens"],r)
        a.receive(r)
        stages[phase]+=1
        costs[phase]+=high
        total+=gap
        severe+=high
        streak=(streak+1) if high else 0
        worst=max(streak,worst)
    check(a.t==768,"incomplete")
    return dict(mean_gap=total/768,severe=severe/768,longest=worst,
                reads=a.queries215,paid=a.queries,tokens=a.tokens,
                phase_ticks=dict(stages),phase_severe=dict(costs))


def stress_table(ctor):
    test={"base":lambda seed:Individual215(seed,"base"),
          "full":lambda seed:Individual215(seed,"full"),"adaptive":ctor}
    runs=[dict(seed=s,arms={k:stress(fn,s) for k,fn in test.items()})
          for s in range(2168400,2168408)]
    metrics=("mean_gap","severe","longest","reads","paid","tokens")
    groups={k:{v:fmean(row["arms"][k][v] for row in runs) for v in metrics} for k in test}
    wins={}
    for k in ("base","full"):
        wins[k]={}
        for m in ("mean_gap","severe"):
            diffs=[r["arms"]["adaptive"][m]-r["arms"][k][m] for r in runs]
            wins[k][m]=dict(lower=sum(x<0 for x in diffs),equal=diffs.count(0),
                            higher=sum(x>0 for x in diffs))
    return dict(runs=runs,means=groups,adaptive_vs=wins)


def same_state(ref, actual):
    """Compare in-memory structure independently of production snapshot bytes."""
    from prev212 import REPLAY212
    def structure(v):
        if v is REPLAY212:
            return ("fixed-bank",)
        kind=type(v).__name__
        if isinstance(v,Random):
            return kind,v.getstate()
        if isinstance(v,dict):
            return kind,tuple((structure(k),structure(y)) for k,y in v.items())
        if isinstance(v,(tuple,list,deque)):
            return kind,getattr(v,"maxlen",None),tuple(map(structure,v))
        if isinstance(v,(set,frozenset)):
            return kind,frozenset(map(structure,v))
        if hasattr(v,"__dict__"):
            return kind,structure(vars(v))
        if hasattr(type(v),"__slots__"):
            return kind,tuple((k,structure(getattr(v,k))) for k in type(v).__slots__)
        return kind,v
    check(vars(ref).keys()==vars(actual).keys(),"attribute names")
    for k,v in vars(ref).items():
        check(structure(v)==structure(getattr(actual,k)), "state lost",k,ref.t)


def corrupt_copy(value):
    """Attack returned mutable containers only. Never mutate private agent fields."""
    edits=0
    if isinstance(value,(dict,tuple,list)):
        for child in list(value.values() if isinstance(value,dict) else value):
            edits+=corrupt_copy(child)
        if isinstance(value,dict):
            value["not_evidence"]=True
            edits+=1
        elif isinstance(value,list):
            value.append(12345)
            edits+=1
    return edits


def senses(a,o,action,messages,count):
    p=a.perspectives()
    six=p["six"]
    check(p["stamp"]==(EPOCH,a.t+1,o.site),"perspective epoch",a.t)
    check(len(six)==6 and six[1] is six[5] is None,"imagined blind spots")
    check(six[2] is o.present and six[3] is (not o.present and not o.trace),"environment",six)
    count["residual_environment"]+=int(not o.present and o.trace)
    attributed=a.last.get("attributed")
    if attributed is None:
        check(six[4] is None,"made-up report")
    else:
        check((six[4]>.5)==bool(attributed),"rewrote B report")
        if six[0] is not None and six[0]!=.5 and (six[4]>.5)!=(six[0]>.5):
            count["different_A_B"]+=1
    selected=p["objective"]["sources"]
    check(len(selected)==len(set(selected)),"source votes repeated")
    route=a.last["route"]
    check(p["route"]==ROUTES[route],"route code")
    count[route]+=1
    check(len(messages)<=1 and sum(x["tokens"] for x in messages)==a.last["tokens"]
          and sum(x["calls"] for x in messages)==a.last["calls"]<=1, "unbilled text")
    if route=="familiar":
        check(not messages,"familiar route opened current sensors")
    if route=="direct":
        check(len(messages)==1 and messages[0]["route"]=="direct" and
              len(messages[0]["trace"])<=1 and action!=6,"direct local cue")
    count["sensor_reads"]+=len(messages)
    return six


def no_habitat(*args,**kwargs):
    raise AssertionError("attempt to read private habitat during selection")


def counted_choice(a,o,d,known,check_wins,read_wins,count):
    """Count actual port and lookup calls while checking the decision-only time boundary."""
    before=a.queries215
    messages=[]
    requested=[]
    detailed=[]
    original=Competition214.predict
    def instrument(self,features):
        detailed.append(features)
        return original(self,features)

    saved=EvidencePort213.read
    def read(self,*args,**kw):
        packet=saved(self,*args,**kw)
        messages.append(deepcopy(packet))
        return packet
    def index(site,cutoff):
        check(cutoff==a.t+1,"future index")
        requested.append(site)
        return [r["id"] for r in reversed(a.episodes)]
    with (patch.object(EvidencePort213,"read",read),
          patch.object(Competition214,"predict",instrument),
          patch.object(Habitat214,"__getattribute__",no_habitat)):
        action=a.decide(o,d,lookup=index)
        issued=data(a.trace216)
        # A retry must not change the switch, open a second query, or charge again.
        check(action==a.decide(o,d,lookup=index) and data(a.trace216)==issued,"retry")
    trace=a.trace216
    first=int(action in (4,5) and a.last["kind"]!="trial")
    check(len(detailed)==trace["model_calls"]+first,"detailed prediction bill",a.t)
    count["navigation_predictions"]+=trace["model_calls"]
    count["first_prediction_repeated"]+=int(first and detailed[-1] in detailed[:-1])
    count["decide_predictions"]+=len(detailed)
    check(trace["read"]==a.queries215-before==len(requested)<=1,"unbilled retrieval",a.t)
    if requested:
        check(tuple(trace["query_site"])==requested[0],"wrong lookup")
    check_wins.append(int(action==6))
    read_wins.append(len(requested))
    check(sum(check_wins)<=2 and sum(read_wins)<=10,"rolling budget",a.t)
    count["peak_paid"]=max(count["peak_paid"],sum(check_wins))
    count["peak_reads"]=max(count["peak_reads"],sum(read_wins))
    check(0<=a.last["expanded"]<=6 and 0<=a.last["valued"]<=7 and a.scanned==0,"search limit",a.t)
    check(a.models.n==a.encoded==len(known),"decision changed labels",a.t)
    ids=set(a.refs)
    check(len(ids)==len(a.refs)<=4 and (requested or not ids),"citation bound")
    check(ids=={n for b in a.bindings for n in b["refs"]},"citation mismatch")
    active={r["seq"]:r for r in a.episodes}
    for n in ids:
        check(n in known and n in active and 1<=a.t+1-n<=96,"citation date",a.t,n)
        check(active[n]==known[n],"memory substitution",n)
    count["reads"]+=len(requested)
    count["references"]+=len(a.refs)
    count["switched"]+=int(trace["switched"])
    count["paid"]+=int(action==6)
    count["tokens"]+=a.last["tokens"]
    return action,senses(a,o,action,messages,count)


def trajectory(ctor,kernel,seed,scene,path):
    cfg=dict(actor=SUBJECT,epoch=EPOCH,backend="native",seed=seed,scene=scene,mode="adaptive")
    a=ctor(714,mode="adaptive",actor=SUBJECT,epoch=EPOCH)
    w=Habitat214(seed,scene)
    count=Counter()
    checks,reads=deque(maxlen=32),deque(maxlen=32)
    gap=severe=0
    known={}
    unique=set()
    previous=None
    expected_gain=0.
    committed=None
    advantages=[0.]*4
    def reopen(k):
        k.close()
        count["reopens"]+=1
        return kernel(path,**cfg)
    k=kernel(path,**cfg)
    try:
        for n in range(1,STEPS+1):
            o,d,rates=w.public,w.gaps,w.rates
            oldtrust=a.trust.report()["updates"]
            act,six=counted_choice(a,o,d,known,checks,reads,count)
            intent=k.issue()
            check(intent["key"] not in unique,"duplicate effect key")
            unique.add(intent["key"])
            if n in (1,63,129,281):
                k=reopen(k)
            check(k.issue()==intent,"plan changed after retry",n)
            for field,x in (("action",act),("tokens",a.last["tokens"]),("seq",n),
                            ("route",a.last["route"]),("six",six),("trace216",a.trace216),
                            ("refs",a.refs),("risk",a.bindings),("focus",a.focal)):
                check(data(intent[field])==data(x),"intent mismatch",seed,scene,n,field)
            if n%17==1 or a.refs and n%5==0:
                for call in (a.perspectives,a.explain,k.issue,lambda:a.trace216):
                    expect=deepcopy(call())
                    count["copy_edits"]+=corrupt_copy(call())
                    check(expect==call(),"mutable output",n,call.__name__)
                must_reject(k.settle,dict(key=intent["key"],receipt=dict(serial=n)))
            packet=k.execute()
            if n in (2,64,192,321):
                k=reopen(k)
            check(k.execute()==packet,"duplicate effects",n)
            r=w.step(act,a.last["tokens"])
            delta,high=check_cost(o,d,rates,act,a.last["tokens"],r)
            gap+=delta
            severe+=high
            check(data(packet["receipt"])==data(asdict(r)),"world mismatch",n)
            if n%13==1:
                must_reject(a.receive,replace(r,serial=n+1))
                if n>1:
                    must_reject(a.receive,replace(r,serial=n-1))
                must_reject(k.settle,dict(packet,key="wrong-subject"))
                conflict=deepcopy(packet)
                conflict["receipt"]["expense"][0]+=.1
                must_reject(k.settle,conflict)
            check(a.t==k.agent.t==n-1,"early learning")
            # The grade is due only on an actual first press. Independently
            # reconstruct the pre-response pool, not the learner's response.
            hit=any(r.intake)
            press=act in (4,5)
            first=press and a.last["kind"]!="trial"
            if first:
                check(committed is None,"overlap")
                committed=(o.site,tuple(a.reg.active))
                if a.refs:
                    link,=a.bindings
                    p=link["prior"]
                    total=weighted=0.
                    for index in link["refs"]:
                        event=known[index]
                        eq=sum(x==y for x,y in zip(o.site,event["site"]))
                        check(eq>=2,"unrelated episode")
                        wgt=(1. if eq==3 else .2)*2**(-(n-index)/32)
                        weighted+=wgt*(float(not event["success"])-p)
                        total+=wgt
                    q=p+max(-.16,min(.16,weighted/(3+total)))
                    check(abs(q-link["proposal"])<2.e-15,"independent forecast mismatch")
                    y=int(not hit)
                    expected_gain+=(p-y)**2-(q-y)**2
                    count["graded"]+=1
            if press and (not first or hit):
                check(committed and committed[0]==o.site,"censored event counted")
                y=int(not hit)
                forecasts=committed[1]
                loss=(forecasts[0]-y)**2
                advantages=[.949*x+loss-(p-y)**2 for x,p in zip(advantages,forecasts[1:])]
                committed=None
                count["opportunities"]+=1
            if first and not hit and not r.after.ready:
                committed=None
                count["censored"]+=1
            grades=[]
            original=Competition214.predict
            def instrument(self,features):
                grades.append(features)
                return original(self,features)
            with patch.object(Competition214,"predict",instrument):
                a.receive(r)
            check(len(grades)==int(first),"unexpected feedback forecasting")
            count["feedback_predictions"]+=len(grades)
            must_reject(a.receive,r)
            check(a.reg.closed==count["opportunities"] and a.reg.adv==advantages,"spurious activation")
            check(a.reg.score_count==count["graded"] and abs(expected_gain-a.reg.loss_gain)<1.e-10,
                  "memory scored on an unrealized action")
            check((a.reg.pending is None)==(committed is None),"aborted service retained")

            event=k.settle(packet)
            check(k.settle(packet)==event==k.event(n),"settled retry",n)
            if n in (1,64,128,257,448):
                k=reopen(k)
                same_state(a,k.agent)
            if act in (4,5):
                check(o.ready and a.counterfactual()["would_serve"] is None,"phantom result")
                if a.last["kind"]!="trial":
                    known[n]=event215(SUBJECT,EPOCH,n,o.site,act,any(r.intake))
                else:
                    check(previous is not None and previous.action==9-act and
                          not any(previous.intake) and previous.site==o.site,"false retry")
                    count["trials"]+=1
            previous=r
            check(a.models.n==a.encoded==k.agent.models.n==k.agent.encoded==len(known),"extra label",n)
            if not any(r.intake) and act!=6:
                check(a.trust.report()["updates"]==oldtrust,"invalid testimony",n)
        check(len(unique)==k.log.count==k.log.done==STEPS,"unresolved action")
        check(a.tokens==count["tokens"] and a.queries==count["paid"] and a.queries215==count["reads"],
              "resource mismatch")
        check(a.explain()["development"]==development139()==dict(realization=None,transcendence=None),
              "unwarranted development conclusion")
        return dict(seed=seed,scene=scene,steps=STEPS,mean_gap=gap/STEPS,severe=severe/STEPS,
                    firsts=len(known),**dict(count))
    finally:
        k.close()


def epoch_and_filter(ctor):
    """Check the active interface, not only the 215 scorer, under misleading lookup results."""
    a=ctor(714,actor=SUBJECT,epoch=EPOCH)
    w=Habitat214(2168000,"switch")
    attempts=0
    for n in range(1,STEPS+1):
        clone=None
        if attempts<4 and a.episodes:
            clone=deepcopy(a,{id(a.port.bank):a.port.bank})
        act=a.decide(w.public,w.gaps)
        if clone is not None and a.refs:
            trace=a.trace216
            def restrict(site,seq):
                check(seq==n and site==trace["query_site"],"lookup stamp")
                return [f"{SUBJECT}:{EPOCH-1}:{k}" for k in a.refs]+[
                    f"foreign:{EPOCH}:{a.refs[0]}",f"{SUBJECT}:{EPOCH}:{n}"]
            clone.decide(w.public,w.gaps,lookup=restrict)
            check(clone.trace216["read"]==1 and not clone.refs,"cross-scope read")
            check(not clone.trace216["applied"] and clone.models.n==a.models.n,"false adjustment")
            attempts+=1
        a.receive(w.step(act,a.last["tokens"]))
        if (attempts==4 and a.reg.costs and w.public.meter is None):
            break
    check(attempts==4,"insufficient eligible retrievals")
    prior=a.encoded
    window=tuple(a.reg.costs)
    paid=tuple(a.audits)
    a.enter()
    check(a.epoch==EPOCH+1 and a.prior_encoded==prior and a.encoded==a.models.n==0
          and len(a.episodes)==0 and not a.refs,"new epoch")
    check(tuple(a.reg.costs)==window and tuple(a.audits)==paid,"budget replenished by epoch switch")
    a.decide(w.public,w.gaps)
    check(not a.refs and a.perspectives()["stamp"][0]==EPOCH+1,"stale memory in new epoch")
    return dict(filtered=attempts,tick=n,retained_budget_debits=len(window),
                prior_encoded=prior,new_encoded=a.encoded)


def diagnostic(ctor):
    """Post-hoc necessity checks, separate from the three preregistered arms."""
    results={}
    for mode in ("mute","always","fixed"):
        runs=[stress(lambda seed:ctor(seed,mode=mode),world) for world in range(2168400,2168408)]
        results[mode]=dict(seeds=[2168400+i for i in range(len(runs))],runs=runs,
                           means={k:fmean(r[k] for r in runs)
                                  for k in ("mean_gap","severe","longest","reads")})
    return results


def run():
    from mind216 import Individual216
    from kernel216 import Kernel216
    check(tuple(LABELS179)==("生理","安全","认可","尊重","满足他人"),"need order")
    scratch=ROOT/".runtime"
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=scratch) as d:
        cases=[trajectory(Individual216,Kernel216,seed,scene,Path(d)/f"{scene}-{seed}")
               for seed in (2168000,2168001) for scene in ("clean","switch","burst")]
    return dict(cases=cases,evidence_checks=hostile_index(),twins=twin_challenge(Individual216),
                boundary=epoch_and_filter(Individual216),stress=stress_table(Individual216),
                exploratory=diagnostic(Individual216))


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=ROOT,help="output directory for audit216.json")
    parser.add_argument("--stdout",action="store_true",help="emit complete JSON without a file")
    args=parser.parse_args()
    answer=run()
    raw=json.dumps(answer,ensure_ascii=False,allow_nan=False,indent=2,sort_keys=True)
    if args.stdout:
        print(raw)
    else:
        args.out.mkdir(parents=True,exist_ok=True)
        (args.out/"audit216.json").write_text(raw+"\n",encoding="utf-8")
        print(json.dumps(answer["stress"]["means"],ensure_ascii=False))
