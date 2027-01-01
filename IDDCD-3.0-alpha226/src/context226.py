"""Supplementary expression-only intervention at an explicit boundary.

The ordinary model's enter() is unchanged. No retained decision credential,
local clock, memory entry or personal score is injected here.
"""
from argparse import ArgumentParser
from dataclasses import replace
from random import Random
from unittest.mock import patch
import sys

import bench226 as b
import calendar226 as c
from calibrate221 import world as lessons
from data219 import HERE,save_json,jsonline
from horizon224 import pack
from induce226 import Clause226, GRAMMAR
from kernel226 import FILES,study_id
from lab225 import bind,contract,collect,monitored,clone,require
from rights223 import E,D,ALL


NAME = "context226"
CUT = b.CUT
POST = 6*c.BLOCK
N = CUT+POST
FIRST,TOTAL = 32650000,64
ARMS = ("continuous","reset","carry","mute","fixed")
FUTURES = ("same","rotate")
DIRECT = (2,0,24,6)
DRAW,REPS = 32659999,50000
EXEC = CUT+len(ARMS)*len(FUTURES)*POST


def specs():
    gen = Random("226/voluntary-context/restart/held")
    for i in range(TOTAL):
        yield (FIRST+i,"dense" if i%8>=4 else "sparse",gen.getrandbits(64),1+i//8%4)


def check(freeze=False):
    require(study_id()==b.PROGRAM,"candidate changed")
    sources = (*FILES,"core226.sha256","policy226.md","bench226.py","bench225.py",
               "proof226.py","calendar226.py","lab225.py","rival222.py","check225.py",
               "context226.py","context226_plan.md","check_context226.py",
               "context226_stats.py","analysis225.py","check_duration226.py")
    return bind(NAME,contract(sources,dict(candidate=b.PROGRAM,worlds=list(specs()),cut=CUT,
                    arms=ARMS,futures=FUTURES,known=DIRECT,steps=EXEC,draw=DRAW,reps=REPS)),freeze)


def change(a,arm):
    """Same-person, one-time transition. The test harness supplies the arm."""
    a._available()
    if (arm not in ARMS or a.mode226!="adaptive226" or a.t!=CUT or a.locked
            or a.pending is not None or a.teacher222 is not None or a.entered==a.t):
        raise ValueError("not at the first detached transition")
    p = a.network222.program
    if not p.sealed or p.cap!=ALL or p.search or p.book:
        raise ValueError("expected the full, sealed source, with no retained labels")
    if arm=="continuous":
        return
    chosen = None
    if p.live and p.chosen and p.rights&E and p.valid>=.7 and p.holdout>=4:
        chosen = p.chosen.expr
        if chosen not in GRAMMAR:
            raise ValueError("unrecognized expression")
    a.enter()
    g = a.network222
    r = g.program
    require(r.sealed and not r.chosen and not r.live and not g.duration.last
            and not r.sites and not r.checked and not g.stats["teacher_labels"] and
            not g.sources and not a.wm.service and not g.nodes,"nonempty boundary")
    if arm=="mute":
        a.limit226(ALL ^ D)
    if arm!="reset" and chosen is not None:
        # Frozen architecture, controlled memory edit. Start an empty clock.
        r.chosen = Clause226(DIRECT if arm=="fixed" else chosen)
        r.rights = E
    require(not (r.labels or r.live or r.valid or r.train or r.grants or r.correct
                 or r.last_switch>=0 or r.rights&D),"authority or score imported")


def materials(spec):
    seed,style,stream,offset = spec
    w,line,_ = c.world(seed)
    require(style in ("sparse","dense") and 1<=offset<=4,"assignment")
    if style=="dense":
        _,prior = lessons(seed,"relay",2240)
        line[:CUT] = [q for q in prior for _ in range(q.count)][:CUT]
    line = line[:N]
    def shifted(part):
        return replace(part,law={k:((role+offset)%5,other)
                                for k,(role,other) in part.law.items()})
    return w,{"same":line,"rotate":line[:CUT]+[shifted(z) for z in line[CUT:]]}


def prepare(spec,tools):
    w,future = materials(spec)
    a = b.actor(b.FULL,spec[2])
    history,_ = b.previous.warm(a,w,future["same"],tools)
    b.allclear(a)
    return a,w,future,pack(history),a.network222.program.report()


def test(a,w,line,arm,tools):
    absent = {"rival222":None,"rival225":None,"rival226":None}
    with patch.dict(sys.modules,absent):
        change(a,arm)
        begin = a.network222.program.report()
        record = b.follow(a,w,line,tools,True)
        require(a.teacher222 is None,"live tutor")
    record.update(start=begin)
    return record


def simulate(spec,shared=True):
    with monitored() as tools:
        a,w,future,head,start = prepare(spec,tools)
        arms = {}
        i=0
        for f in FUTURES:
            arms[f] = {}
            for arm in ARMS:
                if not shared and i:
                    a,w,future,alt,s = prepare(spec,tools)
                    require(alt==head and start==s,"prefix changed")
                child,world = clone(a,w) if shared else (a,w)
                arms[f][arm] = test(child,world,future[f],arm,tools)
                i+=1
            rows=arms[f]
            require(rows["reset"]["actions"]==rows["mute"]["actions"],"decision-free leakage")
            if start["expr"]==DIRECT or not start["live"]:
                require(rows["fixed"]["actions"]==rows["carry"]["actions"],"clock equivalence")
            if not start["live"]:
                require(rows["reset"]["actions"]==rows["carry"]["actions"],"ineligible carry")
        actual=sum(tools[1][k] for k in ("normal","familiar","direct"))
        require(actual==(EXEC if shared else i*N),"route budget",actual)
    return dict(prefix=head,origin=start,futures=arms)


def pilot():
    return [(32600600+i,"sparse" if i in (0,3) else "dense",9285+i,i+1) for i in range(4)]


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("task",choices=("dev","freeze","run"))
    cli.add_argument("--workers",type=int,default=1)
    opt=cli.parse_args()
    if opt.task=="dev":
        for spec in pilot():
            data=simulate(spec)
            save_json(HERE/".runtime"/f"context{spec[0]}.json",[spec,data])
            print(spec[0],data["origin"]["expr"],data["origin"]["live"],flush=True)
    else:
        seal=check(opt.task=="freeze")
        print(seal,flush=True)
        if opt.task=="run":
            collect(NAME,seal,list(specs()),simulate,opt.workers)
