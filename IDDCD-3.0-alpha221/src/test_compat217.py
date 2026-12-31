"""Compatibility tests against archived 216 controls, not a new benchmark."""
from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase
from audit216 import schedule
from mind215 import Individual215
from mind216 import Individual216
from retry216 import Backoff216
from scenes217 import World217
from stress216 import Hold12


class Previous(TestCase):
    def test_predefined_schedule(self):
        for seed in (2170147,2170148):
            w=World217(seed,"outage")
            for phase,blocked in schedule(seed):
                self.assertEqual((w.regime,frozenset(w.affected)),(phase,blocked))
                w.step(1)

    def test_archived_controls(self):
        cases=json.loads(Path(__file__).with_name("reference216.json").read_text())
        self.assertEqual(len(cases),28)
        for r in cases:
            with self.subTest(k=r["key"],seed=r["seed"],scene=r["scene"]):
                w=World217(r["seed"],r["scene"])
                a={"adaptive":Individual216,"full":Individual215,
                   "backoff":Backoff216,"hold12":Hold12}[r["key"]](714)
                history=bytearray()
                loss=severe=0
                for _ in range(r["steps"]):
                    act=a.decide(w.public,w.gaps)
                    history.append(act)
                    rec=w.step(act,a.last["tokens"])
                    a.receive(rec)
                    loss+=sum(rec.gaps)/5
                    severe+=max(rec.gaps)>=.75
                self.assertEqual(sha256(history).hexdigest(),r["commands"])
                self.assertAlmostEqual(loss/r["steps"],r["gap"],places=13)
                self.assertEqual(severe/r["steps"],r["severe"])
                self.assertEqual(a.queries215,r["reads"])
