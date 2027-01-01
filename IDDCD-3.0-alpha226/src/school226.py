"""Controlled demonstration interventions on identical real intake histories.

Only the temporal language gets demonstrations in this experiment. The old
predicate learner still uses personal receipts. At most one label vector per
ordinary opportunity, including the three-source panel. No live teacher is
present during post-cut decisions (except the separately named direct rule).
"""
from argparse import ArgumentParser
from base64 import b64encode
from contextlib import contextmanager
from random import Random
import sys
from unittest.mock import patch

from calendar226 import CUT, BLOCK, world as schedule
from calibrate221 import world
from data219 import HERE, save_json
from horizon224 import pack
from kernel226 import FILES, study_id
from lab225 import bind, contract, collect, clone, tick, monitored, require
from mind226 import Individual226
from network222 import Network222
from rights226 import Rights226
from rival222 import Teacher222
from rival225 import Quorum225
from rival226 import Anchor226
import bench226 as b

NAME = "school226"
FIRST, WORLD_COUNT = 32640000,128
DRAW, REPS = 32649978,50000
N = CUT+6*BLOCK
TIMES = {"standard":(24,6),"brief":(8,0),"patient":(48,12)}
CANDIDATES = tuple(TIMES)
TUTORS = (*CANDIDATES,"anchor","quorum")
HEADS = ("self",*TUTORS,"sham","timer","panel")
SLOTS = ("slot0","slot1","slot2")
ARMS = (*HEADS,"mute",*SLOTS)
BASES = ("self","standard","timer","brief","patient","anchor","quorum",
         "sham","slot0","average")
PANEL = ("panel","mute",*SLOTS)
TOTAL = len(HEADS)*(CUT-1)+len(ARMS)*(N-CUT+1)


def specs():
    r = Random("226/temporal/teachers")
    return [(s,"dense" if s//4%2 else "sparse",r.getrandbits(64))
            for s in range(FIRST,FIRST+WORLD_COUNT)]


def order(seed):
    return tuple(Random(f"226/tutors/{seed}").sample(CANDIDATES,3))


def check(freeze=False):
    require(study_id()==b.PROGRAM,"unfrozen learner")
    sources = (*FILES,"core226.sha256","policy226.md","bench226.py","bench225.py",
               "calendar226.py","proof226.py","rival226.py","rival225.py","rival222.py",
               "check225.py","factor_verify225.py","school226.py","school226_plan.md",
               "school226_stats.py","check_school226.py","analysis225.py")
    return bind(NAME,contract(sources,dict(candidate=b.PROGRAM,worlds=specs(),cut=CUT,n=N,
                arms=ARMS,tests=BASES,clocks=TIMES,draw=DRAW,reps=REPS,paid=TOTAL)),freeze)


def source(name):
    if name=="anchor":
        return Anchor226()
    if name=="quorum":
        return Quorum225()
    timer = Teacher222()
    timer.span, timer.tail = TIMES[name]
    return timer


class Panel:
    def __init__(self, names):
        self.members = [source(k) for k in names]

    def observe(self, *args):
        for teacher in self.members:
            teacher.observe(*args)

    def mask(self,t,book):
        return self.members[t//4%3].mask(t,book)


def count_only(self,t,pairs):
    """The old demonstration learner is blocked, not its personal training."""
    self.stats["teacher_calls"] += 1
    self.stats["teacher_labels"] += len(pairs)
    self.stats["teacher_positive"] += sum(y for _,y in pairs)


@contextmanager
def fixed_slot(index):
    """At withdrawal, withhold other candidates. Nobody receives a positive grant."""
    original = Rights226.disconnect
    def leave(self,ok):
        require(ok and len(self.sources)==2,"unexpected withdrawal")
        for j,node in enumerate([self.program,*self.sources]):
            if j!=index:
                node.restrict(0)
        original(self,ok)
    with patch.object(Rights226,"disconnect",leave):
        yield


def teacher_case(name,seed,stream):
    if name=="timer":
        return b.actor("timer",stream)
    mode = {"self":"native226","sham":"sham226"}.get(name,"adaptive226")
    a = Individual226(714,mode=mode,stream=stream,teacher_steps=CUT)
    if name=="panel":
        a.channels226(3)
        a.teacher222 = Panel(order(seed))
    elif name in TUTORS:
        a.teacher222 = source(name)
    return a


def enrollment(name,seed,stream,env,line,tools,share):
    """Only the test harness sees the identity of the source."""
    original = "panel" if name in PANEL else name
    a = teacher_case(original,seed,stream)
    history = []
    with patch.object(Network222,"demonstrate",count_only):
        for p in line[:CUT-1]:
            history.append(tick(a,env,p,tools))
        targets = PANEL if name=="panel" and share else (name,)
        cohort = {}
        for target in targets:
            x,w = clone(a,env) if len(targets)>1 else (a,env)
            if target in SLOTS:
                with fixed_slot(SLOTS.index(target)):
                    end = tick(x,w,line[CUT-1],tools)
            else:
                end = tick(x,w,line[CUT-1],tools)
            if target=="mute":
                x.mode226 = "mute226"
            b.allclear(x)
            g = x.network222
            require(not any(unit.source for unit in g.nodes.values()) and
                    g.stats["external"]==0,"ordinary rule learned a demonstration")
            cohort[target] = (x,w,history+[end])
    return cohort


def withdrawn(a,w,line,tools):
    g = a.network222
    learned = isinstance(a,Individual226)
    before = a.report226() if learned else None
    trace = bytearray()
    route, gaps = [],[]
    # A second guard against donor callbacks: block importing the black boxes.
    # The positive direct comparator retains its own published timing object.
    with patch.dict(sys.modules,{"rival222":None,"rival225":None,"rival226":None}):
        for p in line[CUT:]:
            route.append(tick(a,w,p,tools))
            if learned:
                trace.extend(b.wire(a))
            gaps.append(tuple(w.gaps))
    b.allclear(a)
    require(not any(u.source for u in g.nodes.values()),"predicate leak")
    result = dict(actions=pack(route),metrics=b.metrics(route,gaps),
                  teacher={k:v for k,v in g.stats.items() if k.startswith("teacher_")})
    if learned:
        result.update(pre=before,new=a.report226(),detail=b64encode(trace).decode("ascii"))
    return result


def simulate(spec,share=True):
    seed,training,key = spec
    _,path,_ = schedule(seed)
    if training=="dense":
        _,sections = world(seed,"relay",2240)
        path[:CUT] = [p for p in sections for _ in range(p.count)][:CUT]
    else:
        require(training=="sparse","teaching scene")
    path = path[:N]
    with monitored() as tools:
        records = {}
        common = None
        for name in HEADS if share else ARMS:
            env = schedule(seed)[0]
            cohort = enrollment(name,seed,key,env,path,tools,share)
            for m,(a,w,head) in cohort.items():
                if common is None:
                    common = head
                require(head==common,"lesson changed actions",m)
                records[m] = withdrawn(a,w,path,tools)
        expected = TOTAL if share else N*len(ARMS)
        require(sum(tools[1][k] for k in ("normal","familiar","direct"))==expected,
                "unconfirmed route calls")
    require(set(records)==set(ARMS),"school cohort")
    require(records["mute"]["actions"]==records["self"]["actions"],
            "another learned channel leaked into the decision")
    require(records["panel"]["pre"]==records["mute"]["pre"],"panel training")
    budgets = {(r["teacher"]["teacher_calls"], r["teacher"]["teacher_labels"],
                r["teacher"]["teacher_receipts"]) for m,r in records.items() if m!="self"}
    require(len(budgets)==1,"unequal teaching volume")
    selected = records["panel"]["pre"]["selected"]
    fixed = SLOTS[selected] if selected is not None else "self"
    require(records["panel"]["actions"]==records[fixed]["actions"],"unauthorized alternative")
    return dict(prefix=pack(common),order=order(seed),arms=records)


if __name__=="__main__":
    ap = ArgumentParser()
    ap.add_argument("task",choices=("dev","freeze","run"))
    ap.add_argument("--workers",type=int,default=1)
    opt = ap.parse_args()
    if opt.task=="dev":
        for seed,name in [(32600300,"dense"),(32600303,"sparse")]:
            spec = seed,name,seed+10
            z = simulate(spec)
            save_json(HERE/".runtime"/f"school{seed}.json",[spec,z])
            print(seed,z["order"],z["arms"]["panel"]["pre"]["selected"],flush=True)
    else:
        seal = check(opt.task=="freeze")
        print(seal,flush=True)
        if opt.task=="run":
            collect(NAME,seal,specs(),simulate,opt.workers)
