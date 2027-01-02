"""Development data only. Never use published task intervals or study streams."""
from copy import deepcopy

from check218 import require
from .bridge import actor, admit, validate
from .feed import Local237, days, table
from .plan import DEV, draw, encode
from .simulate import cohort, trial
from .verify import audit, calendar, period, records, replay, workload


def rejects(f,exc):
    try:
        f()
    except exc:
        return
    raise AssertionError("negative test was accepted")


def run(*,placeholder):
    data,raw = table(),records()
    a = cohort(DEV,data,dev=True,placeholder=placeholder)
    totals = audit(a,raw,True)
    packet = a["packet"]
    require(packet["timer"],"no expression in the development fixture")
    for extra in (dict(teacher="bad"),{"timer":[True,0,24,6]},
                  {"except":["mode",12,1]},dict(graph={"rules":[],"address":0})):
        rejects(lambda:validate(packet|extra),ValueError)
    seed,stream = draw(DEV,"pair")
    rec = actor("retain",stream,packet,dev=placeholder)
    rejects(lambda:admit(rec,packet,"retain"),RuntimeError)
    b,_ = trial(DEV,"pair","retain",data,packet,dev=True,placeholder=placeholder)
    require(encode(b)==encode(a["target"]["pair"]["retain"]),"repeat mismatch")
    p = period(raw,"pair",True)
    start,ticks,_ = calendar(seed,"pair",p)
    jobs = workload(p)
    bad = deepcopy(b)
    bad["jobs"]["done"][1] += 1
    rejects(lambda:replay(bad,start,ticks,jobs),AssertionError)
    bad = deepcopy(b)
    bad["physical"] = "x"
    rejects(lambda:replay(bad,start,ticks,jobs),AssertionError)
    # Every closed record through h-1 remains the same. Changing the suffix
    # cannot change shifts, interventions or roles through hour h.
    for name in ("weather","pair","third"):
        w = Local237(seed,name,data,True)
        try:
            original = list(days(w.law,name,w.rows))
            for h in (96,117,192,341,768):
                future = w.rows[:h]+(None,)*(len(w.rows)-h)
                require(list(days(w.law,name,future))[:h+1]==original[:h+1],
                        "used future data in calendar")
        finally:
            if w.work:
                w.work.close()
    print("development only",dict(totals),"placeholder" if placeholder else "candidate",
          "negative controls and replay passed")
