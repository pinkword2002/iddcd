"""Diagnostic ordered replacement, from a direct rule to the intact 226 graph.

All subjects learn ordinary personal histories. Extracted clocks are separate
research comparators. The sealed authority rules are unchanged in both full arms.
"""
from argparse import ArgumentParser
from copy import deepcopy
from random import Random
import sys
from unittest.mock import patch

import bench226 as b
from calibrate221 import world
from data219 import HERE, save_json
from horizon224 import pack
from kernel226 import FILES, study_id
from lab225 import bind, contract, collect, clone, monitored, require
from rival225 import Rival225, attach


NAME = "bridge226"
ARMS = tuple("PTXGNF")
CONTRASTS = ("T-P","X-P","X-half","X-T","G-X","N-G","F-N","F-T","F-P")
CUT, N, POST = b.CUT, 2240, 1216
FIRST, WORLDS, REPS, DRAW = 32660000,128,50000,32669992
EXEC = 2*CUT + len(ARMS)*POST
COLD = 8*CUT + len(ARMS)*POST


def specs(dev=False):
    rng = Random("226/extracted/clock/held" if not dev else "226/clock/dev")
    return [(i+(32600700 if dev else FIRST), b.CASES[i%4], rng.getrandbits(64))
            for i in range(4 if dev else WORLDS)]


def check(freeze=False):
    require(study_id()==b.PROGRAM,"candidate changed")
    sources = (*FILES, "core226.sha256","policy226.md","bench226.py","bench225.py",
                "proof226.py","rival222.py","rival225.py","check225.py","factor_verify225.py",
                "bridge226_plan.md","bridge226.py","check_bridge226.py","bridge226_stats.py",
                "analysis225.py","check_duration226.py","duration226.py")
    return bind(NAME,contract(sources,dict(candidate=b.PROGRAM,worlds=specs(),cut=CUT,post=POST,
                    arms=ARMS,contrasts=CONTRASTS,steps=EXEC,draw=DRAW,reps=REPS)),freeze)


class Extracted:
    """Use only the sealed personal program, record dates and our own feedback."""
    def __init__(self, student, records, gated):
        require(student.sealed and not student.book and not student.search and student.cap==31,
                "unsealed or restricted source")
        self.node = deepcopy(student)
        self.last = {s:entry[2]+1 for s,entry in records.items()}
        self.gated = gated
        self.high = False

    def observe(self,t,site,old,new):
        prev = self.last.get(site,0)
        self.last[site] = t
        self.node.receive(t,site,old,new,prev)

    def mask(self,t,book):
        p = self.node
        if p.chosen is None or (self.gated and
                (not p.live or (self.high and p.confidence()<.50))):
            return ()
        return p.chosen.mask(t,book,())


class Carrier(Rival225):
    def _navigate(self,o,d):
        self.judge225.high = max(d)>=.75
        return super()._navigate(o,d)


def warm(spec, m, tools):
    seed,scene,stream = spec
    w,parts = world(seed,scene,N)
    line = [p for p in parts for _ in range(p.count)]
    require(len(line)==N,"world length")
    a = b.actor(m,stream)
    path,events = b.previous.warm(a,w,line,tools)
    b.allclear(a)
    return a,w,line,path,events


def simulate(spec, shared=True):
    cache,results = {},{}
    path = events = initial = None
    with monitored() as tools:
        for arm in ARMS:
            group = b.BASE if arm in "PTXG" else b.FULL
            groups = [group,b.FULL] if arm in "XG" else [group]
            for model in groups:
                if not shared or model not in cache:
                    cache[model]=warm(spec,model,tools)
                prepared,_,line,hits,paid = cache[model]
                if path is None:
                    path,events = hits,paid
                require(hits==path and paid==events,"different prefix")
                if model==b.FULL:
                    learned = prepared.network222.program
                    if initial is None:
                        initial=learned.report()
                    require(learned.report()==initial,"different demonstration")
            a,w=clone(*cache[group][:2])
            if arm in "PTXG":
                attach(a,"timer" if arm=="T" else "plain",events)
                if arm in "XG":
                    a.__class__ = Carrier
                    a.judge225 = Extracted(learned,a.wm.service,arm=="G")
            else:
                a.mode226 = "noopen226" if arm=="N" else b.FULL
            # Only T contains the published teacher as an executing clock.
            disabled = {"rival222":None,"rival226":None} if arm!="T" else {}
            with patch.dict(sys.modules,disabled):
                row = b.follow(a,w,line,tools,arm in "NF")
            if arm in "XG":
                row["transfer"] = a.judge225.node.report()
            results[arm]=row
        require(sum(tools[1][k] for k in ("normal","familiar","direct"))==
                (EXEC if shared else COLD),"action budget")
    if initial["expr"]==(2,0,24,6):
        require(results["X"]["actions"]==results["T"]["actions"],"exact rule mismatch")
    if not initial["expr"]:
        require(results["X"]["actions"]==results["P"]["actions"]==results["G"]["actions"],
                "undemonstrated rule")
    return dict(prefix=pack(path),origin=initial,arms=results)


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("action",choices=("dev","freeze","run"))
    p.add_argument("--workers",type=int,default=1)
    opts = p.parse_args()
    if opts.action=="dev":
        for spec in specs(True):
            row=simulate(spec)
            save_json(HERE/".runtime"/f"bridge{spec[0]}.json",[spec,row])
            print(spec[0],row["origin"]["expr"],flush=True)
    elif opts.action=="freeze":
        print(check(True))
    else:
        collect(NAME,check(),specs(),simulate,opts.workers)
