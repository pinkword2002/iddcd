"""Independent, event-based reconstruction of forecasts and release decisions.

This file does not call the tested learner or its likelihood functions.
Integer physics gives one factual receipt at a time. The evaluator's future
labels are joined only after the personal clock and masks have been checked.
"""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import dataclass
from math import fsum, isclose
from itertools import chain
import json

from calendar226 import numeric, N, CUT, EPOCHS, BLOCK, END, OUTAGE, factors
from check225 import replay
from factor_verify225 import Reader, mask
from horizon224 import unpack
from data219 import HERE, digest, jsonline
from analysis225 import finalize
from lab225 import readback, require
from proof226 import verify
import duration226 as lab
import bench226 as bench

GRID = (5.,15.,36.,84.,220.,float("inf"))
WEIGHTS = (.18,.27,.28,.15,.08,.04)


def close(x,y):
    return isclose(x,y,rel_tol=0.,abs_tol=2.e-12)


def basis(d):
    return tuple(1./(1.+(d/s)**2) for s in GRID)


LUT = [basis(i) for i in range(241)]


def tail(w,x):
    return fsum(m*f for m,f in zip(w,LUT[x],strict=True))


@dataclass
class Ticket:
    home: int
    away: int
    start: int
    confirmed: int
    familiar: bool
    complex: bool = False
    resolved: int = 0

    def key(self):
        return tuple(sorted((self.home,self.away)))


class Reconstruction:
    """Sufficient statistics reconstructed solely from dated successful visits."""
    def __init__(self):
        self.exits = {}
        self.seen = {}
        self.tests = {}
        self.grade = {}
        self.confirmations = {}
        self.switch_start = self.last = self.reverse = -1000
        self.training = [[],[]]
        self.priors = [WEIGHTS,WEIGHTS]
        self.counts = Counter()

    def add_bin(self,q):
        if q.complex or not q.resolved and q.confirmed==q.start:
            return
        a = LUT[q.confirmed-q.start]
        z = LUT[q.resolved-q.start] if q.resolved else (0.,)*6
        evidence = [p*(x-y) for p,x,y in zip(self.priors[q.familiar],a,z,strict=True)]
        self.training[q.familiar].append([f/fsum(evidence) for f in evidence])
        # Rebuild all discounted contributions, instead of updating a running mass.
        mass = [[fsum(v[i]*.965**k for k,v in enumerate(reversed(channel)))
                 for i in range(6)] for channel in self.training]
        for side in (0,1):
            values = [3*w+x+.25*y for w,x,y in zip(WEIGHTS,mass[side],mass[1-side],strict=True)]
            self.priors[side] = tuple(f/fsum(values) for f in values)
        self.counts["updates"] += 1

    def at(self,t,event):
        for s,q in tuple(self.exits.items()):
            if q.resolved:
                if q.resolved + 16 <= t:
                    del self.exits[s]
            elif q.start+144 < t:
                self.counts["right" if q.confirmed>q.start else "silent"] += 1
                self.add_bin(q)
                del self.exits[s]
        if event is None:
            return
        when,s,old,k = event
        prev,date,n = self.seen.get(s,(None,0,0))
        require(when==t and old==prev,"paid ledger mismatch")
        self.seen[s] = (k,t,n+1 if k==prev else 1)
        target = self.tests.pop(s,None)
        if target and target[0]+4>=t:
            c,a = self.grade.get(target[1],(0.,0.))
            self.grade[target[1]] = (.9*c+1.,.9*a+int(k!=prev))
            self.counts["tested"] += 1
            self.counts["error"] += (k!=prev)
        if prev is None:
            return
        q = self.exits.get(s)
        if q is None or q.resolved:
            if prev==k:
                if q is None:
                    self.confirmations[s] = (k,date,t)
                    self.counts["same"] += 1
            else:
                if self.last + 20 < t:
                    self.switch_start = t
                self.last = self.reverse = t
                self.confirmations.pop(s,None)
                self.counts["starts"] += 1
                self.counts["reversal"] += int(q is not None)
                self.exits[s] = Ticket(prev,k,t,t,n>=2)
        elif k == q.home:
            q.resolved = t
            self.add_bin(q)
            self.counts["returns"] += 1
            self.counts["strong"] += q.familiar and not q.complex
        else:
            if k!=prev:
                self.reverse = t
            if k!=q.away and not q.complex:
                self.counts["third"] += 1
                q.complex = True
            q.confirmed = t

    def alarms(self,t):
        for s,q in self.exits.items():
            if q.resolved or q.start<=CUT or t-q.start not in lab.AGES:
                continue
            yes = no = 0
            for v in self.exits.values():
                if v.key()!=q.key() or abs(v.start-q.start)>48 or v.complex:
                    continue
                if v.resolved:
                    yes += v.resolved>q.confirmed
                else:
                    no += v.confirmed>q.confirmed
            yes,no = min(2,yes),min(2,no)
            a = t-q.start
            vals = []
            ratio = (1.,4.,8.)[yes]/(1.+no)
            weights = self.priors[q.familiar]
            for w,bias in ((weights,ratio),(WEIGHTS,ratio),(weights,1.)):
                base = tail(w,q.confirmed-q.start)
                denom = bias*base+(1.-bias)*tail(w,a)
                vals.extend(tail(w,a+h)/denom for h in lab.HORIZONS)
            yield t,q.start,q.confirmed,s,q.home,q.away,int(q.familiar),int(q.complex),yes,no,a,*vals

    def permissions(self,t,plan):
        """Rebuild the old-version score. Eligibility is checked separately."""
        active = {k:v for k,v in self.exits.items() if not v.resolved}
        if not self.exits:
            return []
        rows = []
        visible = 0
        for s,(role,date,_) in self.seen.items():
            if not plan["before"]>>s&1:
                continue
            value, tag, yes, extra = 0.,"unknown",0,0
            if s in active:
                tag = "disputed"
            else:
                signals = [(int(role in v.key()),int(v.familiar),v.resolved,v.start,v.key())
                           for j,v in self.exits.items() if v.resolved and s!=j and
                           not v.complex and t-v.resolved<12 and date<v.start and
                           v.resolved-v.start<=48]
                maybe = [v for v in active.values() if role in v.key() and v.start>date]
                if signals:
                    related,f,at,start,_ = max(signals)
                    if at<self.reverse or any(v.confirmed>at for v in maybe):
                        tag = "counter"
                    else:
                        yes = min(2,len([v for v in signals if v[0]>=related and abs(v[3]-start)<=48]))
                        discount = (.64 if related else .34)+.11*f+.12*(yes-1)
                        tag = "related" if related else "other"
                        left = 0
                        onset = self.switch_start if self.switch_start<=at else start
                        if at-min(start,onset)>24:
                            if yes<2 or not related:
                                tag = "stagger"
                            discount *= .55
                elif maybe:
                    r = max(maybe,key=lambda v:v.confirmed)
                    tag,start,f = "duration",r.start,r.familiar
                    left,discount = r.confirmed-r.start,0.
                if tag in ("duration","other","related"):
                    extra = min(2,sum(1 for z,(k,l,r) in self.confirmations.items()
                                    if k==role and z!=s and l<start<=r and t-r<16))
                    w = self.priors[f]
                    value = 1.-(1.-discount)*.82**extra*tail(w,t-start+2)/tail(w,left)
                    limit = ((.71 if plan["high"] else .65) if yes else
                             (.91 if plan["high"] else .87))
                    if value>=limit:
                        self.tests[s] = (t,tag)
                        n,bad = self.grade.get(tag,(0.,0.))
                        if bad+1 <= (n+5)*(.24 if plan["high"] else .30):
                            visible |= 1<<s
            rows.append((t+1,s,lab.TAGS.index(tag),yes,extra,value))
        require(visible==plan["released"],"release receipt reconstruction",t,visible,plan)
        return rows


def verify_forks(study, plans, prefix, path, states, ticks):
    expected = {}
    for row in plans:
        t = row["t"]-1
        if row["released"] and t<END and (t-CUT)%BLOCK >= OUTAGE:
            expected.setdefault((t-CUT)//BLOCK,t)
    require(len(expected)==len(study["forks"]),"fork trigger count")
    branches = []
    for (block,t),f in zip(expected.items(),study["forks"],strict=True):
        require((block,t+1)==(f["batch"],f["at"]) and set(f["branches"])==set(lab.PULSES),
                "missed or extraneous fork")
        observed = path[t-CUT:t-CUT+192]
        baseline = [sum(bool(r[1]&16) for r in observed[:h]) for h in lab.LENGTHS]
        row = dict(batch=block,t=t,base=baseline,arms={})
        for kind,b in f["branches"].items():
            chosen = unpack(b["actions"],192)
            _,gaps,_ = replay(chosen,states[t],ticks,t,(prefix+path)[t-31:t])
            hits = [sum(max(g)>=.75 for g in gaps[:h]) for h in lab.LENGTHS]
            require(hits==b["S"],"counterfactual burden")
            first = plans[t-CUT]
            expected_mask = first["voted"] | (0 if kind=="wide12" else first["before"])
            require(chosen[0][2]==expected_mask,"wrong first gate")
            first_command = next((i+1 for i,(x,y) in enumerate(zip(chosen,observed,strict=True))
                                  if x[0]%8!=y[0]%8),None)
            row["arms"][kind] = dict(hit=hits,first=first_command,
                 mask=chosen[0][2]!=observed[0][2],same=chosen==observed)
        branches.append(row)
    expected_cost = N + END-CUT + len(expected)*192*len(lab.PULSES)
    require(study["paid"]==expected_cost,"fork costs")
    return branches


def reconstruct(seed,data):
    root,ticks,sig,base = numeric(seed)
    require(sig==data["calendar"],"duration calendar")
    prefix = unpack(data["prefix"],CUT)
    path = unpack(data["actions"],N-CUT)
    decisions = list(bench.plans(data,path))
    rd = Reader(root)
    book = Reconstruction()
    events,alarms,uses,states = [],[],[],{}
    opportunities = Counter()
    packed = lab.records(data["offers"],lab.REUSE)
    incoming = lab.records(data["alarms"],lab.ALARM)
    sentinel = object()
    changed,exposed = 0,0
    clocks = {f["at"]-1 for f in data["forks"]}
    for t,mark in enumerate(chain(prefix,path)):
        at = rd.state[0]
        law = ticks[t][2]
        if t in clocks:
            states[t] = rd.state
        versions = rd.versions.book
        wrong = mask(k for k,v in versions.items() if v[0]!=law[k])
        changed |= wrong
        if t>=CUT:
            q = decisions[t-CUT]
            require(q["lens"]==mask(rd.scope()) and rd.high()==q["high"],"wrong gate context")
            scores = book.permissions(t,q)
            if lab.enroll(t):
                proposals = {}
                # 225 iterates its isolation table, the temporal node the service book.
                # Identity and step are invariant. Their insertion orders need not match.
                logged = [next(packed,()) for _ in scores]
                for row,stored in zip(sorted(scores),sorted(logged),strict=True):
                    require(stored and stored[:5]==row[:5] and close(stored[5],row[5]),
                            "score changed",t,row,stored)
                    proposals[row[1]] = row
                offers = q["before"]
                opportunities["before"] += offers.bit_count()
                opportunities["missing"] += offers.bit_count()-len(proposals)
                opportunities["released"] += q["released"].bit_count()
                for s,entry in versions.items():
                    if not offers>>s&1:
                        continue
                    k = entry[0]
                    row = proposals.get(s)
                    tag = lab.TAGS[row[2]] if row else "missing"
                    open_now = bool(q["released"]>>s&1 and not q["mask"]>>s&1)
                    observed = "wrong" if wrong>>s&1 else "restored" if changed>>s&1 else "intact"
                    good4 = all(ticks[r][2][s]==k for r in range(t,t+4))
                    first = open_now and not (exposed>>s&1)
                    if first:
                        exposed |= 1<<s
                    uses.append((t,s,tag,observed,open_now,first,good4,row[5] if row else None))
        event = None
        if mark[1]&32:
            event = (t+1,at,versions.get(at,(None,))[0],law[at])
            events.append(event)
            changed &= ~(1<<at)
            exposed &= ~(1<<at)
        rd.advance(mark,ticks[t])
        book.at(t+1,event)
        if CUT<t+1<=END:
            for expected in book.alarms(t+1):
                stored = next(incoming,None)
                require(stored and stored[:11]==expected[:11] and
                        all(close(x,y) for x,y in zip(stored[11:],expected[11:],strict=True)),
                        "duration prediction mismatch",t,stored,expected)
                alarms.append(stored)
    require(next(packed,sentinel) is sentinel and next(incoming,sentinel) is sentinel,
            "extra records")
    final = data["new"]["duration"]
    require(all(book.counts[k]==y for k,y in final["tally"].items()),"event counts",book.counts,final)
    for k,name in enumerate(("weak","strong")):
        require(all(close(x,y) for x,y in zip(book.priors[k],final[name],strict=True)),"posterior")
    verify(events,decisions,steps=N,final=data["new"],teacher=data["teacher"])
    branches = verify_forks(data,decisions,prefix,path,states,ticks)
    return ticks,base,events,alarms,uses,opportunities,branches


def cold(specs,data):
    checked = steps = 0
    for spec,row in zip(specs,data,strict=True):
        if checked<4:
            other = lab.simulate(spec)
            require(jsonline(other)==jsonline(row),"changed duration branch",spec)
            checked += 1
            steps += row["paid"]
    return dict(rows=checked,executed=steps,archive=digest(HERE/(lab.NAME+".jsonl.gz")),
                lock=lab.check())


if __name__=="__main__":
    cli = ArgumentParser()
    cli.add_argument("--dev",action="store_true")
    cli.add_argument("--write",action="store_true")
    a = cli.parse_args()
    if a.dev:
        for seed in range(32600200,32600204):
            spec,row = json.loads((HERE/".runtime"/f"life{seed}.json").read_bytes())
            out = reconstruct(seed,row)
            print(seed,len(out[3]),out[5],len(out[6]))
    else:
        jobs = lab.specs()
        finalize("sample_duration226.json",cold(jobs,readback(lab.NAME,lab.check(),jobs)),a.write)
