"""Tests and single-process developer study for Rival217."""
import json
from collections import deque
from dataclasses import replace
from hashlib import sha256
from statistics import fmean
import sys
import unittest

from audit216 import schedule
from mind216 import Individual216
from prev212 import Percept212, Receipt212
from retry216 import Backoff216
from rival217 import Rival217
from scenes214 import Habitat214
from shift216 import Shift216

TASKS = ("clean", "switch", "burst", "outage", "reversal")
STEPS = 768
TRAIN = range(2174200, 2174212)
CHECK = range(2174240, 2174256)


def check(condition, *message):
    if not condition:
        raise AssertionError(message)


def controlled(hold, threshold):
    class Alternative(Rival217):
        HOLD = hold
        MIN_SITES = threshold
    return Alternative


def run(constructor, seed, task, steps=STEPS, strict=False):
    a = constructor(714)
    env = (Shift216(seed, "changed") if task == "reversal"
           else Habitat214(seed, "clean" if task == "outage" else task))
    shocks = schedule(seed) if task == "outage" else None
    is_rival = isinstance(a, Rival217)
    total = severe = immediate = worst = streak = firsts = tokens = 0
    read_before = max_read = max_fee = max_expanded = max_valued = 0
    latest = None
    paid, reads = deque(maxlen=32), deque(maxlen=32)
    history = bytearray()
    for i in range(steps):
        if shocks is not None:
            env._fault = env.site in shocks[i][1]
        o, d, pending = env.public, env.gaps, a.provisional
        act = a.decide(o, d)
        history.append(act)
        z = a.last
        if strict:
            snapshot = a.trace216, a.calls, a.queries, a.queries215, a.models.n
            check(a.decide(o, d) == act, "invalid repetition")
            check(snapshot == (a.trace216, a.calls, a.queries, a.queries215, a.models.n),
                  "duplicate charge")
            check(len(a.perspectives()["six"]) == 6, "six views")
        if o.ready and o.meter is not None:
            check(act == 4 + o.meter, "meter not honored")
        elif pending and pending[0] == o.site and o.ready:
            check(act == 5 - pending[1] and z["kind"] == "trial", "alternate not attempted")
        if act in (4, 5):
            check(o.ready, "unavailable")
            if z["kind"] != "trial":
                firsts += 1
                immediate += int(o.site == latest)
        paid.append(int(act == 6))
        reads.append(a.queries215 - read_before)
        read_before = a.queries215
        max_read = max(max_read, sum(reads))
        max_fee = max(max_fee, sum(paid))
        max_expanded = max(max_expanded, z["expanded"])
        max_valued = max(max_valued, z["valued"])
        check(max_read <= 10 and max_fee <= 2 and max_expanded <= 6 and max_valued <= 7,
              "budget", task, seed, i)
        check(z["calls"] <= 1 and not a.scanned, "unpriced access")
        tokens += z["tokens"]
        r = env.step(act, z["tokens"])
        a.receive(r)
        latest = r.site if z["kind"] == "trial" and not any(r.intake) else None
        total += sum(r.gaps)/5
        high = int(max(r.gaps) >= .75)
        severe += high
        streak = streak+1 if high else 0
        worst = max(worst, streak)
    check(a.models.n == a.encoded == firsts and a.t == steps and a.tokens == tokens,
          "time, tokens or first press mismatch")
    if is_rival:
        check(a.models.generated == a.models.trials == 0, "unexpected fitting")
        check(a.queries215 == 0 and not a.refs and not a.hits215, "unexpected recall")
        check(len(a.recent_misses) <= 8 and a.released <= a.spread <= a.backoffs,
              "miss accounting")
    return dict(gap=total/steps, severe=severe/steps, longest=worst,
                immediate=immediate, failures=a.backoffs, paid=a.queries,
                tokens=tokens, calls=a.calls, reads=a.queries215, firsts=firsts,
                releases=getattr(a,"released",0), fee_max=max_fee, read_max=max_read,
                expanded_max=max_expanded, valued_max=max_valued,
                actions=sha256(history).hexdigest())


def comparison(seeds, arms):
    rows = []
    for seed in seeds:
        for task in TASKS:
            row = {name:run(ctor,seed,task) for name,ctor in arms.items()}
            rows.append(dict(seed=seed,task=task,arms=row))
        print("developing competitor",seed,file=sys.stderr,flush=True)
    return rows


def summarize(rows):
    summary = {}
    for task in (*TASKS,"all"):
        part = [r["arms"] for r in rows if task in ("all",r["task"])]
        group = {}
        for name in part[0]:
            values = {k:fmean(row[name][k] for row in part)
                      for k in ("gap","severe","longest","immediate","failures","reads",
                                "paid","releases")}
            values["selection_loss"] = values["gap"] + .25 * values["severe"]
            group[name] = values
        summary[task] = group
    return summary


def develop():
    choices = {f"{h}-{k}":controlled(h,k) for h in (12,18,24) for k in (2,3)}
    rows = comparison(TRAIN, choices)
    summary = summarize(rows)
    winner = min(choices, key=lambda key:summary["all"][key]["selection_loss"])
    return dict(worlds=rows,summary=summary,winner=winner,actions=len(rows)*len(choices)*STEPS)


def verify_development(dev):
    options = [f"{h}-{k}" for h in (12,18,24) for k in (2,3)]
    rows = dev["worlds"]
    check([(r["seed"],r["task"]) for r in rows] ==
          [(k,t) for k in TRAIN for t in TASKS], "wrong development sample")
    check(all(set(r["arms"]) == set(options) for r in rows), "missing candidate")
    table = summarize(rows)
    check(dev["summary"] == table, "changed development means")
    selected = min(options, key=lambda k:table["all"][k]["selection_loss"])
    check(f"{Rival217.HOLD}-{Rival217.MIN_SITES}" == selected == dev["winner"],
          "selected constants differ")
    check(dev["actions"] == len(options)*len(rows)*STEPS,"wrong number of actions")


def validation(dev):
    verify_development(dev)
    arms = {"adaptive216":Individual216, "backoff216":Backoff216,
            "only12":controlled(12,99), "onlyH":controlled(Rival217.HOLD,99),
            "rival217":Rival217}
    rows = comparison(CHECK, arms)
    return dict(steps=STEPS,development=dev,worlds=rows,summary=summarize(rows),
                validation_actions=len(rows)*len(arms)*STEPS)


def verify_study(report):
    verify_development(report["development"])
    rows = report["worlds"]
    expected = {"adaptive216","backoff216","only12","onlyH","rival217"}
    check(all(set(r["arms"]) == expected for r in rows), "missing comparison")
    check([(r["seed"],r["task"]) for r in rows] ==
          [(k,t) for k in CHECK for t in TASKS],"wrong holdout")
    check(len(expected)*STEPS*len(rows) == report["validation_actions"]
          and report["steps"] == STEPS, "wrong holdout size")
    check(summarize(rows) == report["summary"], "holdout means")
    for section in (report,report["development"]):
        for row in section["worlds"]:
            for name,result in row["arms"].items():
                check(0<=result["gap"]<=1 and 0<=result["severe"]<=1,"score")
                check(result["read_max"]<=10 and result["fee_max"]<=2,"turn budget")
                check(result["expanded_max"]<=6 and result["valued_max"]<=7,"graph budget")
                if name not in ("adaptive216","backoff216"):
                    check(result["reads"] == 0,"unexpected access")
                if name in ("only12","onlyH"):
                    check(result["releases"] == result["immediate"] == 0,"fixed wait failed")
                check(result["releases"]<=result["failures"],"mismatch")


class TestRival217(unittest.TestCase):
    def setUp(self):
        self.sites = [(False,0,i) for i in (1,2,3)]
        self.o = Percept212(self.sites[0])
        self.d = (.42,.32,.25,.19,.13)
        self.zero = (0.,)*5

    def test_maturity_and_duplicate(self):
        a = Rival217()
        first = a.decide(self.o,self.d)
        miss = Receipt212(1,first,self.o.site,self.d,self.zero,self.zero,self.o)
        a.receive(miss)
        self.assertEqual((a.reg.closed,a.streak,a.recent_misses),(0,0,{}))
        self.assertIsNone(a.counterfactual()["would_serve"])
        alternate = a.decide(self.o,self.d)
        self.assertEqual(alternate,9-first)
        with self.assertRaises(ValueError):
            a.receive(miss)
        self.assertFalse(a.recent_misses)
        second = replace(miss,serial=2,action=alternate)
        a.receive(second)
        self.assertEqual((a.reg.closed,a.streak,a.recent_misses),(1,1,{self.o.site:2}))
        self.assertEqual(a.hold[self.o.site],2+a.HOLD)
        with self.assertRaises(ValueError):
            a.receive(second)
        self.assertEqual((a.models.n,a.reg.closed,a.streak),(1,1,1))

    def test_silence_does_not_count_as_a_closed_case(self):
        a = Rival217()
        first = a.decide(self.o,self.d)
        a.receive(Receipt212(1,first,self.o.site,self.d,self.zero,self.zero,
                             replace(self.o,ready=False)))
        self.assertEqual((a.reg.closed,a.spread,a.streak),(0,0,0))
        self.assertFalse(a.recent_misses)

    def test_spread_not_repetition_and_reset(self):
        a = Rival217()
        for j in range(a.MIN_SITES):
            a.t = 2+3*j
            site = self.sites[j]
            a._settle_miss(site)
            if j+1 < a.MIN_SITES:
                self.assertEqual(a.hold[site],a.t+a.HOLD)
        self.assertEqual((a.released,a.streak),(1,1))
        self.assertNotIn(site,a.hold)
        a.t += 2
        a._settle_miss(site)
        self.assertEqual((a.released,a.streak),(2,2))
        a.t += 2
        a._settle_miss(site)
        self.assertEqual((a.released,a.streak),(2,3))
        self.assertEqual(a.hold[site],a.t+a.HOLD)
        a.t += 16
        a._settle_miss(site)
        self.assertEqual((a.recent_misses,a.streak),({site:a.t},1))
        self.assertEqual(a.hold[site],a.t+a.HOLD)

    def test_other_success_clears_recent_failures(self):
        a = Rival217()
        first = a.decide(self.o,self.d)
        a.recent_misses[self.sites[1]] = 0
        a.last_miss = self.sites[1]
        a.receive(Receipt212(1,first,self.o.site,self.d,(.2,0.,0.,0.,0.),self.zero,self.o))
        self.assertEqual((a.reg.closed,a.streak,a.recent_misses,a.last_miss),(1,0,{},None))

    def test_public_episodes_and_constraints(self):
        for scene in TASKS:
            result = run(Rival217,2174400,scene,steps=240,strict=True)
            self.assertEqual(result["reads"],0)

    def test_no_lookups_and_epoch_reset(self):
        a = Rival217(actor="study", epoch=7)
        world = Habitat214(2174401,"burst")
        def forbidden(*args):
            raise AssertionError("used episodic store")
        for _ in range(280):
            cmd = a.decide(world.public,world.gaps,lookup=forbidden)
            a.receive(world.step(cmd,a.last["tokens"]))
        self.assertEqual(a.queries215,0)
        self.assertGreater(a.models.n,0)
        self.assertTrue(a.explain()["rival217"]["min_sites"] in (2,3))
        a.enter()
        self.assertEqual((a.epoch,a.recent_misses,a.spread,a.released,a.streak),(8,{},0,0,0))
        self.assertEqual(a.models.mode,"no_models")
        self.assertFalse(a.hold)


if __name__ == "__main__":
    if sys.argv[1:] == ["--study"]:
        report = validation(develop())
        verify_study(report)
        print(json.dumps(report,sort_keys=True,allow_nan=False,indent=2))
    else:
        unittest.main()
