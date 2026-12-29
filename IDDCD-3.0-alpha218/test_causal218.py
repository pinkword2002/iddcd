"""Independent checks of the timing estimand. Only development worlds are used."""
from collections import Counter
from contextlib import nullcontext
from dataclasses import replace
from math import fsum
from random import Random
from statistics import fmean
from unittest import TestCase
from unittest.mock import patch

from foresight218 import FADE, horizon
from mind217 import Individual217
from mind218 import Individual218
from scenes217 import World217
from state215 import encode_state, decode_state


def advance(a, w, assignment=None):
    cmd = a.decide(w.public, w.gaps, force217=assignment)
    r = w.step(cmd, a.last["tokens"])
    a.receive(r)
    return r


def evidence(cmd, info, r):
    """First successful press or the second of two unsuccessful presses."""
    return cmd in (4, 5) and (any(r.intake) or info["kind"] == "trial")


def forbid_world(*args, **kwargs):
    raise AssertionError("agent ran unchosen world")


class Causal218(TestCase):
    def test_deadline_at_exact_decimal_boundary(self):
        # Binary division and ceil would make several deadlines a tick late.
        for x, v, t in [(.73,.01,2), (.69,.02,3), (.67,.02,4), (.60,.03,5),
                        (.64999,.02,6), (.75,0.,2), (.3,0.,6)]:
            self.assertEqual(horizon((.11,x,.18,.51,.3),(.01,v,.02,.01,.01)),t)
        self.assertEqual(horizon((.73,.69,.67,.6,.3),(.01,.02,.02,.03,.01)),2)

    def test_online_labels_and_residuals_from_receipts_only(self):
        w = World217(2180357, "patch")
        a = Individual218(stream=2180358)
        coins = Random("IDDCD217/benefit/2180358")
        launches, calls, closed, losses, seen = {}, {}, {}, {}, Counter()
        samples = []
        for t in range(1,641):
            g = fmean(w.gaps)
            b = a.timing218
            tables, adj = dict(b.tables), dict(b.adjustments)
            price = b.rate
            before = w.gaps
            with patch.object(World217,"step",forbid_world):
                cmd = a.decide(w.public,w.gaps)
            plan, row = a.trace218["timing"], a.trace217["offer"]
            self.assertEqual((b.tables,b.adjustments),(tables,adj))
            if row:
                self.assertAlmostEqual(row["initial"],g)
                self.assertEqual(row["chosen"],coins.random() < row["p"])
                self.assertEqual(row["kind"]=="cross",plan is not None)
                calls[t] = row
            if plan:
                self.assertIsNotNone(row)
                self.assertGreaterEqual(t-max(launches,default=-6),6)
                self.assertEqual((t,row["p"],row["chosen"]),
                                 (plan["start"],plan["p"],plan["chosen"]))
                for key in ("cdf","check_cdf","pool","road"):
                    cdf = list(plan[key])
                    self.assertEqual(len(cdf),6)
                    self.assertEqual(cdf[0],0.)
                    self.assertEqual(cdf,sorted(cdf))
                    self.assertLessEqual(cdf[-1],1.)
                self.assertEqual(plan["due"],plan["cdf"][plan["deadline"]-1])
                self.assertAlmostEqual(plan["price"],price)
                self.assertAlmostEqual(plan["prior"],plan["gain"]-plan["opportunity"])
                self.assertAlmostEqual(plan["net"],plan["prior"]+plan["adjustment"])
                self.assertEqual(plan["origin"],w.public.site)
                self.assertNotEqual(plan["origin"],plan["target"])
                launches[t] = plan
                seen["start" if plan["chosen"] else "skip"] += 1
            r = w.step(cmd,a.last["tokens"])
            if evidence(cmd,a.last,r):
                closed[t] = r.site,any(r.intake)
            losses[t] = fmean(r.gaps)
            with patch.object(World217,"step",forbid_world):
                a.receive(r)
            self.assertAlmostEqual(b.rate,.97*price+.03*fmean(min(x,y) for x,y in
                                   zip(before,r.intake,strict=True)))
            # Neither arrival nor absence is used before six complete ticks.
            z = launches.get(t-5)
            if not z:
                self.assertEqual(tables,b.tables)
                self.assertIsNone(b.arrival)
            else:
                start = z["start"]
                when = next((i for i in range(start,t+1)
                             if i in closed and closed[i][0]!=z["origin"]),None)
                first = None if when is None else when-start+1
                hit = when is not None and closed[when][1]
                self.assertEqual(b.arrival,dict(start=start,chosen=z["chosen"],first=first,
                    successful=hit,ontime=first is not None and first<=z["deadline"]))
                # A started trajectory must not update any natural forecast.
                if z["chosen"]:
                    for k in b.tables.keys() | tables.keys():
                        if k[0] is not True:
                            self.assertEqual(tables.get(k),b.tables.get(k))
                else:
                    samples.append((z,first or 7))
                    mass,tot = b.tables["pool",]
                    weights = [(FADE**i/(1-x["p"]),d) for i,(x,d) in
                               enumerate(reversed(samples))]
                    self.assertAlmostEqual(mass,fsum(v for v,_ in weights))
                    for h,value in enumerate(tot,1):
                        self.assertAlmostEqual(value,fsum(v for v,d in weights if d<=h))
            # No opportunity-price debit is allowed to enter the target twice.
            c = calls.get(t-11)
            if not c or c["kind"]!="cross":
                self.assertEqual(adj,b.adjustments)
            if not c:
                self.assertIsNone(b.last)
                continue
            gain = c["initial"]-fmean(losses[i] for i in range(t-11,t+1))
            p = c["p"]
            gamma = (int(c["chosen"])-p)*(gain-(1-p)*c["m1"]-p*c["m0"])/(p*(1-p))
            self.assertAlmostEqual(b.last["reward"],gain,places=12)
            self.assertAlmostEqual(b.last["gamma"],gamma,places=12)
            if c["kind"]=="cross":
                self.assertAlmostEqual(b.last["residual"],gamma-launches[t-11]["prior"],places=12)
        self.assertTrue(seen["start"] and seen["skip"])
        report = a.progress218()
        self.assertEqual(len(samples),report["natural"])
        self.assertEqual(report["completed"],sum(t+11<=640 for t in launches))
        self.assertEqual(report["labels"],sum(t+5<=640 for t in launches))
        self.assertAlmostEqual(report["forecast_brier"],
                               fmean((x["due"]-(d<=x["deadline"]))**2 for x,d in samples))

    def test_two_arm_identity_on_identical_public_history(self):
        a,w = Individual218(stream=2180359),World217(2180358,"patch")
        forks = set()
        for _ in range(512):
            before = encode_state((a,w))
            actual = advance(a,w)
            event = a.trace217["offer"]
            if not event or event["kind"] in forks:
                continue
            forks.add(event["kind"])
            sides = []
            for choice in (False,True):
                x,y = decode_state(before)
                first = advance(x,y,choice)
                if event["chosen"]==choice:
                    self.assertEqual(first,actual)
                    self.assertEqual(encode_state((x,y)),encode_state((a,w)))
                self.assertEqual(x.trace217["offer"],dict(event,chosen=choice))
                if event["kind"]=="cross":
                    self.assertEqual(x.trace218["timing"],dict(a.trace218["timing"],chosen=choice))
                receipts = [first] + [advance(x,y) for _ in range(11)]
                self.assertEqual(x.benefit.last["start"],event["start"])
                sides.append((fmean(fmean(r.gaps) for r in receipts),x.benefit.last["gamma"]))
            (d0,s0),(d1,s1) = sides
            self.assertAlmostEqual((1-event["p"])*s0+event["p"]*s1,d0-d1,places=12)
            if len(forks)==2:
                break
        self.assertEqual(forks,{"cross","recall"})

    def test_skip_assignment_is_not_removing_the_module(self):
        # Same public prefix; a cross invitation occupies the single assignment
        # slot, whereas disabling the whole module can allow recall instead.
        a,w = Individual218(stream=2180356),World217(2180355,"burst")
        for _ in range(22):
            advance(a,w)
        b = decode_state(encode_state(a))
        b.arm = "passive218"
        self.assertEqual(a.decide(w.public,w.gaps,force217=False),5)
        self.assertEqual(b.decide(w.public,w.gaps),2)
        self.assertEqual(a.trace217["offer"]["kind"],"cross")
        self.assertEqual(b.trace217["offer"]["kind"],"recall")
        self.assertEqual((a.trace216["read"],b.trace216["read"]),(0,1))
        self.assertTrue(b.trace216["reversal"])

    def test_passive_controls_are_one_anchor(self):
        w = World217(2180350,"patch")
        a = Individual217(mode="passive217",stream=321)
        b = Individual218(mode="passive218",stream=321)
        for _ in range(192):
            cmd = a.decide(w.public,w.gaps)
            self.assertEqual(b.decide(w.public,w.gaps),cmd)
            self.assertEqual(a.last,b.last)
            self.assertEqual(a.trace217,b.trace217)
            r = w.step(cmd,a.last["tokens"])
            a.receive(r)
            b.receive(r)

    def test_removed_decision_inputs_have_no_residual_action_effect(self):
        # Diagnostics may still be computed. Intervening on them must not
        # change applied bids, assignment probabilities, arms or trajectories.
        def absurd_forecast(active,*args,**kwargs):
            return (0.,)+(float(active),)*5
        for mode,field in (("no_forecast218","gain"), ("no_cost218","opportunity"),
                           ("no_learning218","adjustment")):
            w = World217(2180357,"patch")
            a = Individual218(mode=mode,stream=2180358)
            b = Individual218(mode=mode,stream=2180358)
            changed = 0
            for _ in range(384):
                timing = b.timing218
                if mode=="no_forecast218":
                    perturb = patch.object(timing,"_cdf",absurd_forecast)
                elif mode=="no_learning218":
                    perturb = patch.object(timing,"_adjust",lambda bucket:(.018,999.))
                else:
                    perturb = nullcontext()
                    timing.credit_price = 1.
                u = a.decide(w.public,w.gaps)
                with perturb:
                    v = b.decide(w.public,w.gaps)
                self.assertEqual(u,v)
                self.assertEqual(a.trace217["offer"],b.trace217["offer"])
                x,y = a.trace218["timing"],b.trace218["timing"]
                if x:
                    changed += int(x[field]!=y[field])
                    for key in ("bucket","prior","net","p","chosen"):
                        self.assertEqual(x[key],y[key],(mode,key))
                    if mode=="no_learning218":
                        self.assertEqual(x["p"],x["p0"])
                r = w.step(u,a.last["tokens"])
                a.receive(r)
                b.receive(r)
            self.assertGreater(changed,0,mode)

    def test_reject_stale_receipt_at_each_closing_tick(self):
        a,w = Individual218(stream=2180362),World217(2180361,"outage")
        while not a.timing218.invited and w.t<300:
            advance(a,w)
        self.assertTrue(a.timing218.invited)
        for i in range(2,13):
            cmd = a.decide(w.public,w.gaps)
            r = w.step(cmd,a.last["tokens"])
            if i in (6,12):
                raw = encode_state(a)
                with self.assertRaises(ValueError):
                    a.receive(replace(r,serial=r.serial+1))
                self.assertEqual(encode_state(a),raw)
            a.receive(r)
            raw = encode_state(a)
            with self.assertRaises(ValueError):
                a.receive(r)
            self.assertEqual(encode_state(a),raw)


if __name__=="__main__":
    import unittest
    unittest.main()
