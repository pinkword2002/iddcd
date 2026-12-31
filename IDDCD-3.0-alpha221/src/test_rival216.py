"""Local audits of the fixed competing policy. --study prints development data."""
from __future__ import annotations
from collections import deque
from hashlib import sha256
import json
from math import log
from statistics import fmean
import sys
import unittest

from mind215 import Individual215
from models214 import features214
from rival216 import Rate216, Rival216
from scenes214 import Habitat214


class _FixedHold(Rival216):
    """Keep Alpha 214's original deferral even when the temporal estimate wins."""
    def receive(self, receipt):
        Individual215.receive(self, receipt)


class _TimeOnly(Rival216):
    """Discard the feature election after scoring. Other settings as in rival."""
    def receive(self, receipt):
        super().receive(receipt)
        self.models.axis = None


def check(condition, name):
    if not condition:
        raise AssertionError(name)


def _episode(make, scene, seed, steps, exercise=False):
    w = Habitat214(seed, scene)
    a = make(714)
    gap = severe = firsts = space = changes = calls = fees = trials = 0
    peak = values = 0
    latest = deque()
    actions = bytearray()
    own = isinstance(a, Rival216)
    for t in range(steps):
        at = a.models.axis if own else None
        o, d = w.public, w.gaps
        pending = a.provisional
        act = a.decide(o, d)
        actions.append(act)
        decision = a.last
        if exercise:
            totals = (a.queries, a.valued, a.expanded, a.calls, a.models.n)
            check(act == a.decide(o, d), "retry changed selected action")
            check(totals == (a.queries, a.valued, a.expanded, a.calls, a.models.n), "retry charged")
            check(len(a.perspectives()["six"]) == 6, "six perspectives")
        if o.ready and o.meter is not None:
            check(act == 4+o.meter, "purchased observation not honored")
        elif pending and pending[0] == o.site and o.ready:
            check(act == 5-pending[1] and decision["kind"] == "trial", "retry commitment")
        if act == 6:
            latest.append(t)
            while latest[0] <= t-32:
                latest.popleft()
            check(len(latest)<=2, "paid verification budget")
        if act in (4,5):
            check(o.ready, "unavailable action")
            if decision["kind"] == "trial":
                trials += 1
            else:
                firsts += 1
                space += int(at is not None)
        check(decision["calls"]<=1 and not a.scanned and not a.queries215, "access budget")
        peak = max(peak, decision["expanded"])
        values = max(values, decision["valued"])
        calls += decision["calls"]
        fees += decision["tokens"]
        r = w.step(act, decision["tokens"])
        a.receive(r)
        if own:
            changes += int(at != a.models.axis)
        check(a.models.n == firsts == a.encoded, "first-press time")
        gap += sum(r.gaps)/5
        severe += max(r.gaps)>=.75
    check(peak<=6 and values<=7 and calls == a.calls and fees == a.tokens, "budget")
    check(not a.hits215 and not a.refs and a.t == steps, "episode reuse")
    return dict(gap=gap/steps, severe=severe/steps, actions=sha256(actions).hexdigest(),
                firsts=firsts, trials=trials, group_uses=space, changes=changes,
                releases=getattr(a,"releases",0), tokens=fees, calls=calls, paid=a.queries,
                expanded_max=peak, valued_max=values)


def study():
    # Readout after implementation freeze. Use the same exogenous seed for all four arms.
    arms = {"base":lambda seed:Individual215(seed,mode="base"), "rival":Rival216,
            "fixed_hold":_FixedHold, "time_only":_TimeOnly}
    scenes = ("clean","switch","burst")
    rows = []
    for scene in scenes:
        for seed in range(2164240,2164256):
            results = {name:_episode(make,scene,seed,896) for name,make in arms.items()}
            rows.append(dict(scene=scene,seed=seed,arms=results))
    summary = {}
    for scene in (*scenes,"all"):
        sample = [r["arms"] for r in rows if scene in ("all",r["scene"])]
        summary[scene] = {name:{k:fmean(r[name][k] for r in sample)
                              for k in ("gap","severe","firsts","group_uses","releases","changes")}
                          for name in arms}
    return dict(steps=896,actions=len(rows)*len(arms)*896,summary=summary,worlds=rows)


class RivalTests(unittest.TestCase):
    def test_forecasts_scored_before_learning(self):
        rates = Rate216()
        history = []
        error = 0.
        for t in range(128):
            x = features214((bool(t%2), (t//2)%2, t%5+1), True)
            outcome = bool(t%2) if t < 64 else bool((t//16)%2)
            for j, level in enumerate(x[:3]):
                relevant = [(i,y) for i,(u,y) in enumerate(history,1) if u[j] == level]
                bad = sum(.94**(t-i)*y for i,y in relevant)
                total = sum(.94**(t-i) for i,_ in relevant)
                self.assertAlmostEqual(rates.estimate(j,level),(bad+1)/(total+3))
            p = rates.predict(x)
            error -= log(p if outcome else 1-p)
            rates.update(x,outcome)
            history.append((x,outcome))
            self.assertAlmostEqual(rates.loss,error)
            self.assertEqual(rates.n,t+1)
            if t==63:
                self.assertEqual(rates.axis,0)
        self.assertIsNone(rates.axis)
        self.assertGreaterEqual(rates.changes,2)
        self.assertLessEqual(sum(map(len,rates.by_field)),9)
        self.assertFalse(rates.rows)
        self.assertFalse(rates.experts)

    def test_retries_and_limits(self):
        outputs=[_episode(Rival216,scene,2164213,288,exercise=True)
                 for scene in ("clean","switch","burst")]
        self.assertGreater(sum(o["paid"] for o in outputs),0)
        self.assertGreater(sum(o["trials"] for o in outputs),0)
        self.assertGreater(sum(o["releases"] for o in outputs),0)

    def test_no_index_needed_and_enter_reset(self):
        def fail(*args):
            self.fail("episode lookup in competing model")
        a = Rival216(epoch=3)
        w = Habitat214(2164214,"switch")
        for t in range(128):
            act = a.decide(w.public,w.gaps,lookup=fail)
            r = w.step(act,a.last["tokens"])
            a.receive(r)
            old = a.models.n
            with self.assertRaises(ValueError):
                a.receive(r)
            self.assertEqual(a.models.n,old)
        self.assertGreater(a.models.n,0)
        self.assertEqual(a.queries215,0)
        self.assertEqual(a.explain()["rival216"]["released_holds"],a.releases)
        a.enter()
        self.assertEqual(a.epoch,4)
        self.assertEqual((a.models.n,a.models.axis,a.releases),(0,None,0))
        self.assertFalse(a.episodes)


if __name__=="__main__":
    if sys.argv[1:]==["--study"]:
        print(json.dumps(study(),sort_keys=True,indent=2))
    else:
        unittest.main()
