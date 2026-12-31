"""Verify that an intact physical path cannot legitimize a forged permission history."""
from copy import deepcopy
from unittest import TestCase,main
from math import nextafter

from audit_rights223 import FORK,load_rows,replay


class Reconstruction(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.item=next(r for r in load_rows(FORK) if any(v["tests"] for v in r["forks"]))

    def validate(self,r):
        return replay(r["seed"],r["scene"],2240,r["stream"],r["factual"],fork=r)

    def test_rebuild(self):
        counted=self.validate(self.item)
        self.assertGreater(counted["starts"],0)
        self.assertEqual(counted["steps"],2240)

    def test_changed_probability_or_label(self):
        row=deepcopy(self.item)
        q=row["factual"]["windows"][0]
        q[4][0]=nextafter(q[4][0],1.)
        with self.assertRaisesRegex(AssertionError,"wrong pre-decision"):
            self.validate(row)
        row=deepcopy(self.item)
        row["factual"]["windows"][0][2][0][1]="bogus"
        with self.assertRaisesRegex(AssertionError,"wrong pre-decision"):
            self.validate(row)

    def test_false_rights_or_fictitious_backup(self):
        row=deepcopy(self.item)
        row["factual"]["rights"]="00"*32
        with self.assertRaisesRegex(AssertionError,"trace changed"):
            self.validate(row)
        row=deepcopy(self.item)
        alt=next(v for r in row["forks"] for v in r["tests"].values())
        alt["extra"]+=100000
        with self.assertRaisesRegex(AssertionError,"wrong alternate"):
            self.validate(row)


if __name__=="__main__":
    main()
