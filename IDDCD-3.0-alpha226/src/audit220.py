"""Independent recovery stress test for Alpha 220, standard-library Python.

The controller receives no calendar, role map, trial duration or alternative
receipt. See audit_plan220.md for the precommitted comparisons and scope.
"""
from argparse import ArgumentParser
from collections import Counter, deque
from dataclasses import dataclass
from hashlib import sha256
from itertools import permutations
import json
from math import fsum, isfinite
from pathlib import Path
from random import Random
from statistics import fmean
from struct import Struct
from unittest.mock import patch

from audit217 import Budget, DEFINITIONS, Mute12, check_six, compare_scope, require, usage
from audit218 import clone, record_calls
from audit219 import Ledger, Shock, near, settle
from check218 import DRIFT, physical, road_layout
from data219 import HERE, digest, load_rows, save_json, save_rows
from mind219 import Individual219
from prev212 import Habitat212, SITES212

PLAN = "c14e594304873450c155ab1c21869c0eb52d5c91c0be05af3a21234be4a2d3fa"
SEEDS = range(2209000, 2209128)
CASES = ("restored", "swapped")
ARMS = ("adaptive220", "adaptive219", "mute12")
LIMITS = dict(D=.005, S=.01, L=25, Y=12, O=.01, U=0., T=0., N=.01)
REPS, DRAW = 50_000, 2209999
WARM, BLOCKS, DOWN, OPEN, COOL, END = 192, 20, 24, 32, 24, 128
SPAN = DOWN + OPEN + COOL
STEPS = WARM + BLOCKS*SPAN + END
CLEAR = Shock()
SITE = {s:i for i,s in enumerate(SITES212)}
MEMO = Struct("<HB5db?d")
RECORDS = "audit220.jsonl.gz"
REPORT = "audit220.json"


def check_sources():
    for f, sha in {**DEFINITIONS, "audit_plan220.md": PLAN}.items():
        require(digest(HERE/f) == sha, "definition or plan changed", f)


def sources():
    names = ("audit220.py", "audit_plan220.md", "audit219.py", "audit218.py",
             "audit217.py", "check218.py", "data219.py", "prev212.py",
             "mind219.py", "mind220.py", "recovery220.py", "mind218.py", "mind217.py",
             "mind216.py", "mind215.py", "regulator216.py", "offer219.py", "benefit217.py",
             "predict219.py", "routing219.py", "foresight218.py", "scope217.py",
             "prior219.json", "world213.py", "world214.py", *DEFINITIONS)
    return {name:digest(HERE/name) for name in names}


def pairs(seed):
    seq = list(permutations(range(5), 2))
    Random("IDDCD/independent220/" + str(seed)).shuffle(seq)
    return seq


def stream(seed):
    require(seed in SEEDS or 2209800 <= seed < 2209900, "unallocated world seed")
    return seed - 100 if 2209800 <= seed < 2209900 else seed + 300


def make(arm, seed):
    require(arm in ARMS, "unknown strategy")
    if arm == "mute12":
        return Mute12(714)
    if arm == "adaptive219":
        a = Individual219(714)
    else:
        from mind220 import Individual220
        a = Individual220(714,mode=arm)
    # Only an initialized coin stream is installed. Constructors are not
    # handed an integer that could be decoded into the environment seed.
    a.benefit.coins = Random("IDDCD217/benefit/"+str(stream(seed)))
    return a


def swap(catalog, u, v):
    return {s:(v if j==u else u if j==v else j, k)
            for s,(j,k) in catalog.items()}


def affected(catalog, u, v):
    mask = frozenset(s for s,(j,_) in catalog.items() if j in (u,v))
    require(len(mask)==8, "unbalanced outage")
    return Shock(mask, u)


@dataclass(frozen=True, slots=True)
class Step:
    code: int
    site: int
    gaps: tuple
    need: int
    double: bool
    lost: float


def overflow(before, drift, expenses, served):
    """Count growth removed by the upper clip on net, post-supply pressure."""
    return sum(max(0., d+g+c-y-1.) for d,g,c,y in
               zip(before, drift, expenses, served, strict=True))


def delivery(intake):
    return next((j for j,y in enumerate(intake) if y>0.), -1)


class NoWorld:
    """Block direct simulator instance reads during each policy callback.

    This synchronous local harness runs exactly one callback at a time.
    """
    protected = False

    @staticmethod
    def read(instance, field):
        if NoWorld.protected:
            raise AssertionError(("forbidden simulator read", field))
        return object.__getattribute__(instance,field)

    @staticmethod
    def call(fn,*args):
        require(not NoWorld.protected, "nested policy callback")
        NoWorld.protected = True
        try:
            return fn(*args)
        finally:
            NoWorld.protected = False

    @staticmethod
    def test(w):
        try:
            NoWorld.call(getattr,w,"law")
        except AssertionError as e:
            require(e.args==( ("forbidden simulator read", "law"), ), "wrong guard")
        else:
            raise AssertionError("direct access not blocked")


class PublicHistory:
    """Reconstruct 220's urgency and observed reattempt ledger from paid events."""
    def __init__(self):
        self.age = (0,)*5
        self.expenses = (0.,)*5
        self.rates = list(DRIFT)
        self.errors = [.004]*5
        self.last_hit = -1
        self.failures = {}
        self.groups = {}
        self.expected = None
        self.total = self.success = self.different = self.unknown = 0
        self.loss = self.baseline = 0.
        self.screens = self.changed = 0
        self.edges = {}
        self.near = {}
        self.cooldown = 5
        self.visits = self.peak = 0

    def verify_index(self,a,o,n,known,report,holds):
        # Replay bounded breadth-first expansion on observed transitions.
        # This independent walk is evaluator-only and never changes a bid.
        queue = [(o.site,0)]
        visited = {o.site}
        hints,covered = {},set()
        options = distant = 0
        frontier = False
        for pos,(s,dist) in enumerate(queue):
            if pos==6:
                break
            for action in (1,2,3):
                end = self.edges.get((s,action))
                if end is None:
                    frontier = True
                elif end not in visited:
                    visited.add(end)
                    queue.append((end,dist+1))
            role,when = known.get(s,(None,-10000))
            if dist and role is not None:
                hints.setdefault(role,(s,dist,n-1,when))
            ready = n-1+dist-when>=self.cooldown if dist else o.ready
            if ready and holds.get(s,0)<=n-1+dist:
                options += 1
                distant += int(dist>0)
                covered.add(role)
        require(a.last["expanded"]==min(6,len(queue)) and
                a.last["valued"]==options+int(frontier), "public graph mismatch", n)
        missing = [p for i,p in enumerate(report["urgent"]) if p>0 and i not in covered]
        require(near(max(missing,default=0.),report["blind"]), "false uncovered need", n)
        if a.params220[5]:
            self.near[o.site] = hints
            calls = distant*len(missing)
            self.visits += calls
            self.peak = max(self.peak,calls)
        require(a.near220==self.near and self.peak<=25,
                "unwitnessed neighbourhood memory", n)

    def inspect(self,a,o,d,cmd,trial,n,known,holds):
        report = a._report220
        require(report["start"]==n and report["age"]==self.age and
                report["anchor"]==tuple(j for j in range(5) if d[j]==max(d)),
                "wrong age, focus or clock", n)
        # Pristine rooms have a static map with three distinct exits.
        require(report["alias"] is None,"invented endpoint ambiguity", n)
        if report["screen"]:
            self.screens += 1
            self.changed += int(report["changed"])
            require(report["changed"]==(report["neutral"]!=report["priority"])
                    and report["enabled"], "wrong ranking indicator", n)
            for i,gap in enumerate(d):
                rate = self.rates[i]+self.expenses[i]
                weight = 1.+a.params220[3]*min(1., self.age[i]/20.)
                score = min(1.,max(0., (gap+7.*rate-.48)/.27))*weight
                require(near(rate,report["growth"][i]) and near(score,report["urgent"][i]),
                        "priority inconsistent with public history", n,i)
            self.verify_index(a,o,n,known,report,holds)
        if o.site in known and not o.ready:
            self.cooldown = max(self.cooldown,n-known[o.site][1])
        if not trial and cmd in (4,5) and o.site in self.failures:
            t,k,global_,_ = self.failures[o.site]
            elapsed = n-t
            key = (int(k>1),int(global_),int(elapsed>12)+int(elapsed>36))
            released = global_ and self.last_hit>t
            half = 7 if released else 16 if global_ else 38
            penalty = (.63,.882,.9,.9)[k-1]*(.30 if released else 1.)
            q0 = 1.-penalty*2.**((1.-elapsed)/half)
            mass,success = self.groups.get(key,(0.,0.))
            adjustment = (success-q0*mass)/(5.+mass)
            q = max(.08,min(1.,q0+adjustment*2.**(-max(elapsed-37,0)/40.)))
            pred = a.return220.latest
            require(pred and pred[:2]==(o.site,n) and pred[4]==key and
                    near(pred[2],q) and near(pred[3],q0), "unearned reattempt estimate",n)
            self.expected = tuple(pred)
        require(self.expected==a.return220.latest,"stale or changed retry forecast", n)

    def accept(self,a,d,r,kind,double,known,services):
        n,s = r.serial,r.site
        if r.action in (1,2,3):
            self.edges[s,r.action] = r.after.site
        self.age = tuple(k+1 if g>=.75 else 0 for g,k in zip(r.gaps,self.age))
        self.expenses = tuple(.91*x+.09*c for x,c in zip(self.expenses,r.expense))
        for i,h in enumerate(r.gaps):
            drift = h-d[i]+r.intake[i]-r.expense[i]
            if not 0.<h<1. or not -.05<=drift<=.12:
                continue
            delta = drift-self.rates[i]
            fast = abs(delta)>max(.004,2*self.errors[i])
            self.rates[i] = min(.1,max(0.,self.rates[i]+delta*(.30 if fast else .105)))
            self.errors[i] = .88*self.errors[i]+.12*abs(delta)
        require(a.age220==self.age and a.cost220==self.expenses and
                a.goals.growth.rates==self.rates, "unexplained pressure history", n)
        lib = a.return220
        if kind>=0 or double:
            prior = self.failures.get(s)
            if prior is not None:
                require(self.expected is not None and self.expected[0]==s and
                        n-self.expected[1] in (0,1), "missing pre-service estimate", n)
                _,_,q,q0,key = self.expected
                m,y = self.groups.get(key,(0.,0.))
                hit = int(kind>=0)
                self.groups[key] = (1.+.96*m,hit+.96*y)
                self.total += 1
                self.success += hit
                self.unknown += hit and prior[3] is None
                self.different += hit and prior[3] is not None and kind!=prior[3]
                self.loss += (q-hit)**2
                self.baseline += (q0-hit)**2
            self.expected = None
            if double:
                extent = compare_scope(services,n,None)[0]
                k = 1 if not prior or n-prior[0]>56 else min(4,prior[1]+1)
                self.failures[s] = (n,k,extent=="global",known.get(s,(None,))[0])
            else:
                self.failures.pop(s,None)
                self.last_hit = n
        require(self.last_hit==a.last_hit220 and self.failures==lib.failed and
                self.groups==lib.cells and self.expected==lib.latest,
                "nonfactual recovery credit", n)

    def check(self,a):
        lib = a.return220
        require(self.total==lib.tested and self.success==lib.returned and
                self.unknown==lib.unknown and self.different==lib.replaced and
                self.success-self.different-self.unknown==lib.restored and
                self.total-self.success==lib.missed and near(self.loss,lib.loss) and
                near(self.baseline,lib.base_loss) and self.screens==a.screens220 and
                self.changed==a.reorders220, "recovery or ranking totals differ")


class Watch(Ledger):
    """219 accounting contract plus a separate ledger of known roles and credits."""
    def __init__(self, arm, seed):
        # Both adaptive strategies inherit 219's assignments and delayed credit.
        self.arm = "mute12" if arm=="mute12" else "adaptive219"
        self.budget = Budget()
        self.checks = deque(maxlen=32)
        self.service = deque(maxlen=18)
        self.recent = deque(maxlen=12)
        self.waiting = {}
        self.draw = Random("IDDCD217/benefit/"+str(stream(seed)))
        self.last_cross = -6
        self.miss = self.pending = None
        self.known = {}
        self.cross = {}
        self.history = PublicHistory() if arm=="adaptive220" else None

    def observe(self, a, w, shock, calls, paired):
        o,d,rates,n = w.public,w.gaps,w.rates,w.t+1
        reads = a.queries215
        holds = a.hold.copy() if self.history is not None else None
        calls.clear()
        cmd = NoWorld.call(a.decide, o, d)
        c = self.budget.counts
        check_six(a,o,cmd,n,calls,c)
        tokens = self.budget.track(a,o,cmd,n)
        read = a.queries215 - reads
        retry = a.last["kind"]=="trial"
        require(retry==(self.pending is not None) and
                (not retry or (cmd in (4,5) and self.pending==(o.site,9-cmd))),
                "second click obligation", n)
        offer,take = self.allocation(a,o,d,cmd,n,read,None)
        if self.history is not None:
            self.history.inspect(a,o,d,cmd,retry,n,self.known,holds)
        if offer:
            v = a._choice219
            self.cross[n+11] = (n, take, v["p"], v["m1"], v["m0"], sum(d)/5.)
        code = cmd + 8*tokens + 4096*read + 8192*take + 16384*bool(offer)
        signature = None
        if paired:
            signature = (code, o.site, a.focal, offer, a._board.get("selected"),
                         a.last["kind"], a.last["route"], a.refs)
        closed = a.reg.closed
        if shock.pressure is not None:
            rates = tuple(x + (.02 if i==shock.pressure else 0.) for i,x in enumerate(rates))
        r,gap,_ = settle(w,cmd,tokens,shock)
        kind = delivery(r.intake)
        hit = kind!=-1
        done = hit or retry
        double = retry and not hit
        self.pending = (o.site,cmd) if cmd in (4,5) and not done else None
        self.miss = o.site if double else None
        if done:
            self.service.append((n,o.site,double))
        NoWorld.call(a.receive, r)
        if self.history is not None:
            self.history.accept(a,d,r,kind,double,self.known,self.service)
        if hit:
            self.known[o.site] = (kind,n-1)
        require(a.t==w.t==n and a.reg.closed==closed+done and usage(a)==self.budget.last,
                "clock or bill mismatch", n)
        known = a.wm.service.get(o.site)
        require(len(a.wm.service)==len(self.known) and
                ((known[0],known[2]) if known else None)==self.known.get(o.site),
                "unearned station role", n)
        self.credit(a,gap,n)
        if self.arm!="mute12":
            legacy = self.cross.pop(n,None)
            late = a.feedback219.last
            if legacy is None:
                require(late is None, "unassigned 219 benefit", n)
            else:
                start, chosen, p, r1, r0, initial = legacy
                reward = initial - fmean(self.recent)
                score = r1-r0+(reward-(r1 if chosen else r0))/(p if chosen else p-1.)
                require(late and (late["start"],late["stop"],late["chosen"])==(start,n,chosen)
                        and near(late["reward"],reward) and near(late["score"],score),
                        "misassigned 219 return", n)
        c.update(success=int(hit), failed=int(double))
        frame = Step(code,SITE[o.site],r.gaps,kind,double,overflow(d,rates,r.expense,r.intake))
        return frame, (signature,r) if paired else None

    def finish(self,a):
        c = self.budget.counts
        if self.history is not None:
            self.history.check(a)
            c.update(index_visits=self.history.visits,peak_index=self.history.peak)
        if self.arm=="mute12":
            require(not c.get("checks",0) and not c["reads"], "static budget")
        else:
            p = a.progress217()
            require(p["chosen"]["cross"]==c["checks"]==
                    p["verified"]+p["abandoned"]+p["pending_check"]
                    and p["chosen"]["recall"]==c["reads"] and len(self.waiting)==p["unfinished"]
                    and a.progress219()["pending"]==len(self.cross), "unsettled assignments")
        return dict(c)


def distinguish(left,right,u,v):
    """Return the 1-based first distinguishing receipt, or 0 if none arrived."""
    require(len(left)==len(right)==OPEN, "incomplete paired interventions")
    for j,((a,x),(b,y)) in enumerate(zip(left,right,strict=True),1):
        require(a==b, "different intent on identical receipts", j)
        if x!=y:
            require(x.site==y.site and x.action==y.action and x.action in (4,5) and
                    x.expense==y.expense and x.after==y.after and
                    {delivery(x.intake), delivery(y.intake)}=={u,v},
                    "first divergence is not a switched service", j)
            return j
    return 0


def summarize_window(frames,u,known,disabled):
    require(len(frames)==OPEN, "bad reopening horizon")
    forgotten = {s:known[s] for s in disabled if s in known}
    starts = len(forgotten)
    mismatches = 0
    delay = OPEN
    for j,x in enumerate(frames):
        if x.need!=-1:
            if x.need==u and delay==OPEN:
                delay = j
            if x.site in forgotten:
                mismatches += forgotten.pop(x.site)!=x.need
    return dict(U=fmean(x.gaps[u] for x in frames),T=delay,
                N=fmean(x.gaps[k] for x in frames for k in range(5) if k!=u),
                known_failed=starts,unrecovered=len(forgotten),mismatch=mismatches)


def outcomes(seed, fact, twins):
    require(len(fact)==STEPS and len(twins) in (0,BLOCKS*OPEN), "missing elapsed steps")
    hours = [0]*5
    episodes = []
    streak = longest = worst = 0
    spans = [0]*5
    known = {}
    disabled = set()
    order = pairs(seed)
    for t,x in enumerate(fact):
        above = max(x.gaps)>=.75
        streak = streak+1 if above else 0
        longest = max(longest,streak)
        for i,q in enumerate(x.gaps):
            high = int(q>=.75)
            spans[i] = spans[i]+1 if high else 0
            hours[i] += high
            worst = max(worst,spans[i])
        b,j = divmod(t-WARM,SPAN)
        if 0<=b<BLOCKS:
            if j==0:
                disabled.clear()
            if j<DOWN and x.double:
                disabled.add(x.site)
            if j==DOWN:
                u,v = order[b]
                before = fact[t-1].gaps
                rec = summarize_window(fact[t:t+OPEN],u,known,disabled)
                rec.update(u=u,v=v,initial=list(before),maximum=before[u]==max(before))
                if twins:
                    rec["swap"] = summarize_window(twins[b*OPEN:(b+1)*OPEN],u,known,disabled)
                episodes.append(rec)
        if x.need!=-1:
            known[x.site] = x.need
    require(len(episodes)==BLOCKS, "wrong number of episodes")
    metrics = dict(D=fmean(sum(x.gaps)/5. for x in fact),
                   S=sum(max(x.gaps)>=.75 for x in fact)/STEPS,L=longest,Y=worst,
                   O=sum(x.lost>0 for x in fact)/STEPS,
                   **{k:fmean(r[k] for r in episodes) for k in ("U","T","N")})
    memo = sha256()
    for x in (*fact,*twins):
        memo.update(MEMO.pack(x.code,x.site,*x.gaps,x.need,x.double,x.lost))
    return dict(scores=metrics,windows=episodes,severe=hours,overflow=fsum(x.lost for x in fact),
                physical=memo.hexdigest())


def trial(seed,case,arm):
    require(case in CASES, "invalid environment")
    w = Habitat212(seed,"pristine")
    original = w.law
    a,book = make(arm,seed), Watch(arm,seed)
    fact,twins,events = [],[],[]
    with patch.object(Habitat212,"__getattribute__",NoWorld.read), record_calls() as calls:
        NoWorld.test(w)

        def advance(num, shock=CLEAR):
            for _ in range(num):
                fact.append(book.observe(a,w,shock,calls,False)[0])

        advance(WARM)
        for u,v in pairs(seed):
            advance(DOWN, affected(original,u,v))
            temp = swap(original,u,v)
            if case=="restored":
                b,y,c = clone(a,w,book)
                y.law = temp
                left,right = [],[]
                for _ in range(OPEN):
                    x,call = book.observe(a,w,CLEAR,calls,True)
                    z,alt = c.observe(b,y,CLEAR,calls,True)
                    left.append(call)
                    right.append(alt)
                    fact.append(x)
                    twins.append(z)
                c.finish(b)
                events.append(distinguish(left,right,u,v))
            else:
                w.law = temp
                advance(OPEN)
                w.law = original
            advance(COOL)
        advance(END)
    costs = book.finish(a)
    return dict(seed=seed,case=case,arm=arm,budget=costs,first=events,
                ledger=[x.code for x in fact],probes=[x.code for x in twins],
                **outcomes(seed,fact,twins))


def calendar(seed):
    """Independent, integer-indexed transition sequence for physical replay."""
    rules = Random(f"rules/pristine/{seed}")
    noise = Random(f"signals/pristine/{seed}")
    doors = Random(f"map/pristine/{seed}")
    rooms = list(range(20))
    doors.shuffle(rooms)
    root = (rooms[0], tuple(rules.uniform(.11,.40) for _ in DRIFT), (0,)*20, 0)
    roads = road_layout(rooms,doors)
    roles = list(range(5))*4
    rules.shuffle(roles)
    roles = tuple(roles)
    buttons = tuple(4+rules.randrange(2) for _ in range(20))
    rules.randint(1,3)
    rates = DRIFT
    phases = pairs(seed)
    ticks = []
    for t in range(STEPS):
        if t and t%127==0:
            rates = tuple(x*rules.uniform(.72,1.36) for x in DRIFT)
        b,j = divmod(t-WARM,SPAN)
        in_block = 0<=b<BLOCKS
        off = frozenset()
        growth = rates
        shifted = roles
        if in_block:
            u,v = phases[b]
            if j<DOWN:
                off = frozenset(i for i,r in enumerate(roles) if r in (u,v))
                growth = tuple(x + (.02 if i==u else 0.) for i,x in enumerate(rates))
            elif j<DOWN+OPEN:
                shifted = tuple(v if k==u else u if k==v else k for k in roles)
        z = [noise.random() for _ in range(21)]
        lamp = z[0]<.51 and z[13]<.84 and z[14]<.54
        tail = (off,growth,z[15]<.18,lamp,.4+.17*z[16],z[17]<.044)
        ticks.append(((roads,buttons,roles,*tail),(roads,buttons,shifted,*tail)))
    return root, ticks


def replay(state,ticks,path,offset,swap_roles,recent=()):
    """Rebuild debts, station history and rolling grants, without policy code."""
    trail = deque(recent[-31:],maxlen=32)
    trace = []
    before,peak,used = [],[0]*3,[0]*3
    for i,code in enumerate(path,offset):
        require(type(code) is int and 0<=code<32768, "illegal action packet")
        cmd, tokens = code&7, (code>>3)&511
        check, request = (code>>13)&1, code>>14
        require(not check or request and cmd in (1,2,3), "unearned check", i)
        require(not request or (not (code&4096) and
                all(z<16384 for z in list(trail)[-5:])), "overlapping checks or recall", i)
        trail.append(code)
        for k,(f,lim) in enumerate(((7,2),(4096,10),(8192,4))):
            total = sum((q&7)==6 if k==0 else bool(q&f) for q in trail)
            require(total<=lim, "overspent rolling budget", i,k)
            peak[k] = max(peak[k],total)
            used[k] += int(cmd==6 if k==0 else bool(code&f))
        tick = ticks[i][swap_roles]
        s,d = state[:2]
        before.append(state)
        state,_,_,hit,closed,_,y,c = physical(state,tick,i,cmd,tokens)
        trace.append(Step(code,s,state[1],delivery(y),bool(closed and not hit),
                          overflow(d,tick[4],c,y)))
    return trace,before,peak,used


def verify_physical(row,clock=None):
    root,ticks = clock or calendar(row["seed"])
    base,states,peak,used = replay(root,ticks,row["ledger"],0,row["case"]=="swapped")
    branch = []
    first = []
    if row["case"]=="restored":
        for b in range(BLOCKS):
            i = WARM+b*SPAN+DOWN
            alt = row["probes"][b*OPEN:(b+1)*OPEN]
            frames = replay(states[i],ticks,alt,i,True,row["ledger"][:i])[0]
            branch.extend(frames)
            j = next((k+1 for k,(x,y) in enumerate(zip(base[i:i+OPEN],frames,strict=True))
                      if x!=y),0)
            if j:
                x,y = base[i+j-1],frames[j-1]
                require(x.code==y.code and x.site==y.site and x.need!=y.need and
                        x.need>=0 and y.need>=0, "unexplained receipt divergence", b)
            first.append(j)
    b = row["budget"]
    require(peak==[b.get(k,0) for k in ("peak_paid","peak_reads","peak_checks")] and
            used==[b.get(k,0) for k in ("paid","reads","checks")] and
            b["tokens"]==sum((q>>3)&511 for q in row["ledger"]) and first==row["first"],
            "bill or first changed service does not match")
    result = outcomes(row["seed"],base,branch)
    require(result=={k:row[k] for k in result}, "physical results differ",
            row["seed"],row["case"],row["arm"])
    return True


def paired(index):
    """Paired seed bootstrap, not a bootstrap of individual ticks or blocks."""
    n = len(SEEDS)
    m = len(CASES)*(len(ARMS)-1)*len(LIMITS)
    require(0<n<=256 and len(index)==n*len(CASES)*len(ARMS), "wrong population")
    rng = Random(DRAW)
    draws = [bytes(rng.randrange(n) for _ in range(n)) for _ in range(REPS)]
    tail = int(.025*REPS/m)
    require(tail>=1, "insufficient bootstrap replicates")
    tables = []
    for case in CASES:
        for other in ARMS[1:]:
            for key,margin in LIMITS.items():
                scale = STEPS if key in ("S","O") else BLOCKS if key=="T" else 1
                d = [index[s,case,ARMS[0]]["scores"][key]-index[s,case,other]["scores"][key]
                     for s in SEEDS]
                if scale!=1:
                    d = [round(q*scale)/scale for q in d]
                samples = sorted(fsum(map(d.__getitem__,pick))/n for pick in draws)
                lo,hi = samples[tail],samples[-tail-1]
                passed = hi<0. if margin==0. else hi<=margin
                tables.append(dict(case=case,against=other,measure=key,margin=margin,
                      delta=fmean(d),lo=lo,hi=hi,passed=passed,
                      verdict="better" if hi<0. else "worse" if lo>0. else "open",
                      win=sum(q<0. for q in d),lose=sum(q>0. for q in d)))
    return tables


def validate(rows):
    order = [(s,c,m) for s in SEEDS for c in CASES for m in ARMS]
    require([(r["seed"],r["case"],r["arm"]) for r in rows]==order,
            "duplicate, incomplete or unordered histories")
    index = dict(zip(order,rows,strict=True))
    for seed in SEEDS:
        for arm in ARMS:
            a,b = (index[seed,c,arm] for c in CASES)
            i = WARM+DOWN
            require(a["ledger"][:i]==b["ledger"][:i] and
                    a["probes"][:OPEN]==b["ledger"][i:i+OPEN],
                    "covert use of future changes or branch interference", seed,arm)
            require(a["windows"][0]["initial"]==b["windows"][0]["initial"] and
                    a["windows"][0]["swap"]==
                    {k:b["windows"][0][k] for k in a["windows"][0]["swap"]},
                    "same-historical intervention not reproduced in first block")
    for (seed,case,arm),r in index.items():
        c = r["budget"]
        count = BLOCKS if case=="restored" else 0
        require(len(r["ledger"])==STEPS and len(r["probes"])==OPEN*count and
                len(r["windows"])==BLOCKS and len(r["first"])==count and
                all(0<=t<=OPEN for t in r["first"]), "wrong horizon")
        require(c["peak_paid"]<=2 and c["peak_reads"]<=10 and c.get("peak_checks",0)<=4
                and c.get("peak_index",0)<=25 and c.get("index_visits",0)<=25*STEPS
                and sum(c.get(k,0) for k in ("normal","familiar","direct"))==STEPS
                and len(r["severe"])==5 and all(0<=t<=STEPS for t in r["severe"])
                and (arm!="mute12" or not c.get("checks",0) and not c["reads"]),
                "unavailable privilege")
        z = r["scores"]
        require(set(z)==set(LIMITS) and all(isfinite(q) for q in z.values()) and
                all(0<=z[k]<=1 for k in ("D","S","U","N","O")) and
                0<=z["Y"]<=z["L"]<=round(z["S"]*STEPS)<=STEPS and
                z["O"]<=z["S"] and round(z["S"]*STEPS)<=sum(r["severe"]) and
                0<=r["overflow"] and 0<=z["T"]<=OPEN, "impossible load")
        for k in ("U","T","N"):
            require(z[k]==fmean(x[k] for x in r["windows"]), "window mismatch")
        for (u,v),x in zip(pairs(seed),r["windows"],strict=True):
            require((u,v)==(x["u"],x["v"]) and
                    x["maximum"]==(x["initial"][u]==max(x["initial"])) and
                    bool(count)==("swap" in x), "wrong recovery cohort")
            for q in ([x,x["swap"]] if count else [x]):
                require(0<=q["T"]<=OPEN and type(q["T"]) is int and
                        0<=q["U"]<=1 and 0<=q["N"]<=1 and
                        0<=q["mismatch"]<=q["known_failed"]-q["unrecovered"] and
                        0<=q["unrecovered"]<=q["known_failed"]<=8,
                        "impossible recovery counts")
    return index


def describe(rows):
    windows = [x for r in rows for x in r["windows"]]
    return dict(**{k:fmean(r["scores"][k] for r in rows) for k in LIMITS},
                role_severe=[sum(r["severe"][j] for r in rows)/(len(rows)*STEPS)
                             for j in range(5)],
                overflow=fmean(r["overflow"] for r in rows), windows=len(windows),
                U_max=sum(x["maximum"] for x in windows),
                no_U=sum(x["T"]==OPEN for x in windows),
                **{k:sum(x[k] for x in windows)
                   for k in ("known_failed","unrecovered","mismatch")},
                **{k:sum(r["budget"].get(k,0) for r in rows)
                   for k in ("checks","reads","paid","tokens","index_visits")})


def count_and_first(events):
    return dict(n=len(events), first=events[0] if events else None)


def mechanism(rows):
    changes,loss,win = [],[],[]
    for r in rows:
        for b,(w,first) in enumerate(zip(r["windows"],r["first"],strict=True),1):
            q = w["swap"]
            u,t = q["U"]-w["U"], q["T"]-w["T"]
            changes.append((u,t,first))
            event = dict(seed=r["seed"],block=b,u=w["u"],v=w["v"],first=first,
                         original=[w["U"],w["T"]],swapped=[q["U"],q["T"]])
            if u>.05 and t>=4:
                loss.append(event)
            if u<-.05 and t<=-4:
                win.append(event)
    return dict(n=len(changes),unchanged=sum(j==0 for _,_,j in changes),
                delta_U=fmean(x[0] for x in changes),delta_T=fmean(x[1] for x in changes),
                loss=count_and_first(loss),gain=count_and_first(win))


def conflicts(index,case,other):
    local,overall = [],[]
    for s in SEEDS:
        a,x = (index[s,case,arm]["windows"] for arm in (ARMS[0],other))
        for b,(left,right) in enumerate(zip(a,x,strict=True),1):
            u,n = left["U"]-right["U"], left["N"]-right["N"]
            d = (u+4*n)/5
            episode = dict(seed=s,block=b,urgent=left["u"],delta_U=u,delta_N=n,delta_D=d)
            if u<-.01 and n>.01:
                local.append(episode)
            if d<-.01 and u>.01:
                overall.append(episode)
    return dict(n=BLOCKS*len(SEEDS),local=count_and_first(local),
                overall=count_and_first(overall))


def aggregate(rows):
    index = validate(rows)
    tests = paired(index)
    means = {c:{a:describe([index[k,c,a] for k in SEEDS]) for a in ARMS} for c in CASES}
    probes = {a:mechanism([index[k,"restored",a] for k in SEEDS]) for a in ARMS}
    trade = {c:{a:conflicts(index,c,a) for a in ARMS[1:]} for c in CASES}
    peaks = {k:max(r["budget"].get(k,0) for r in rows)
             for k in ("peak_paid","peak_reads","peak_checks","peak_index")}
    return dict(steps=len(rows)*STEPS,probe_steps=sum(len(r["probes"]) for r in rows),
                estimates=tests,passed=sum(x["passed"] for x in tests),
                wide=all(x["passed"] for x in tests),verdicts=dict(Counter(x["verdict"] for x in tests)),
                means=means,changes=probes,conflicts=trade,peak=peaks)


def run():
    for k in SEEDS:
        for c in CASES:
            for a in ARMS:
                yield trial(k,c,a)
        n = k-SEEDS.start+1
        if not n%4:
            print("audit220",n,"/",len(SEEDS),flush=True)


def metadata():
    return dict(plan=PLAN,seeds=list(SEEDS),resamples=REPS,draw=DRAW,
                stream_offset=300,steps=STEPS,source=sources())


def verify(directory, mode):
    base = Path(directory)
    path,trace = base/REPORT,base/RECORDS
    check_sources()
    meta = metadata()
    if mode=="run":
        rows = list(run())
        report = aggregate(rows)
        require(metadata()==meta,"source drift during experiment")
        save_rows(trace,rows)
        save_json(path,dict(**meta,digest=digest(trace),results=report))
        return report
    expected = json.loads(path.read_bytes())
    require(expected["digest"]==digest(trace) and
            all(expected[k]==v for k,v in meta.items()), "archive or source changed")
    rows = list(load_rows(trace))
    if mode=="check":
        for row,repeat in zip(rows,run(),strict=True):
            require(row==repeat, "replication differs",row["seed"],row["case"],row["arm"])
    if mode=="sample":
        validate(rows)
        for row in rows[:len(CASES)*len(ARMS)]:
            require(row==trial(row["seed"],row["case"],row["arm"]), "sample differs")
        return expected["results"]
    if mode=="ledger":
        seed = None
        for row in rows:
            if row["seed"]!=seed:
                seed = row["seed"]
                clock = calendar(seed)
            verify_physical(row,clock)
    report = aggregate(rows)
    require(report==expected["results"] and metadata()==meta,"statistic or source changed")
    return report


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=HERE,help="result directory")
    mode = p.add_mutually_exclusive_group()
    for name,desc in (("quick","recompute summary and intervals"),
                      ("ledger","rebuild physical outcomes from archived actions"),
                      ("sample","simulate all first-seed histories"),
                      ("check","re-run and compare all decisions")):
        mode.add_argument("--"+name,dest="mode",action="store_const",const=name,help=desc)
    opt = p.parse_args()
    result = verify(opt.out,opt.mode or "run")
    print("audit220",result["steps"],"+",result["probe_steps"],"steps",
          result["passed"],"/",len(result["estimates"]),result["verdicts"])


if __name__=="__main__":
    main()

