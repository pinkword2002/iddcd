"""Preservation checks for historical contracts and the added probes."""
from fractions import Fraction
from pathlib import Path
from unittest import TestCase, main
import json

from bench222 import OWN, NATIVE, WARM, specs, verify_lock
from calibrate221 import world
from data219 import HERE, digest
from integer222 import percentile
from prev212 import ARCS179, SITES212


class Contract(TestCase):
    def test_originals(self):
        manifest=HERE/"definitions/ORIGINAL.sha256"
        self.assertEqual(digest(manifest),"26acb06b2a7da453fa8124aa15bd1d0b192e2974b96b6f302a4d90fa72b54d65")
        names=set()
        for line in manifest.read_text().splitlines():
            h,name=line.split("  ",1)
            names.add(name)
            self.assertEqual(digest(HERE/name),h)
        self.assertEqual(len(names),95)
        self.assertTrue({"definitions/IDDCD-core-designs.md","definitions/IDDCD-six-way-interaction.md"}<=names)
        self.assertIn("自我实现指相互关联的需要通过彼此作用同时得到满足。自我超越指获得自身原本不具备的能力。",
                      (HERE/"definitions/IDDCD-core-designs.md").read_text())
        self.assertEqual(ARCS179,dict(normal=(("IN","C","P","U"),("U","P","C","ACT")),
                                    direct=(("IN","C","U"),("U","C","ACT")),
                                    familiar=(("IN","P","U"),("U","P","ACT"))))
        self.assertIn((HERE/"runtime222.mmd").read_text().strip(),(HERE/"model222.md").read_text())

    def test_cohorts(self):
        self.assertEqual(verify_lock(),"4357015094159a43daa89bf3b5d8e0c3f845203ff90fe1b6ad107d2662529e06")
        count=list(specs())
        self.assertEqual((len(count),sum(len(s[5]) for s in count),sum(s[4]*len(s[5]) for s in count)),
                         (300,2576,7056640))
        self.assertEqual(len({s[1] for s in count}),108)
        self.assertEqual(WARM,1024)

    def test_demo_is_first_fixture(self):
        group,k,case,stream,n,arms=next(specs())
        fixture=json.loads((HERE/"example_world222.json").read_bytes())
        self.assertEqual((fixture["seed"],fixture["case"],fixture["stream"]),(k,case,stream))
        segments=world(k,case,n)[1]
        expected=[[s.count,[s.law[p][0] for p in SITES212],
                  sorted(SITES212.index(p) for p in s.shock.blocked),s.shock.pressure] for s in segments]
        self.assertEqual(fixture["segments"],expected)
        self.assertEqual(sum(v[0] for v in expected),2240)

    def test_integer_observation_tie(self):
        r,s=[144]*4,[156,132,144,144]
        deltas=[Fraction(x-y,1216) for x,y in zip(r,s)]
        self.assertEqual(sum(deltas),0)
        self.assertEqual(percentile([0]*11,Fraction(1,440)),0)
        self.assertEqual(percentile([-4,0,5],Fraction(3,4)),Fraction(5,2))


if __name__=="__main__":
    main()
