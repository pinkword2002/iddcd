"""Synthetic probes for the diagnostic counter, outside the 56 outcomes."""
from collections import Counter
from types import SimpleNamespace
import unittest

from audit_support223 import CALM, Watch, fixture, fixture_result


def observer(second):
    obj=object.__new__(Watch)
    net,book,lens=fixture(((1,(4,40,0)),second))
    obj.network222=net
    obj.t=89
    obj.wm=SimpleNamespace(service=book)
    obj.parts=Counter()
    obj.opportunities={}
    obj.first_example={}
    obj._lens221=lens
    obj._report222={"mask":("T",)}
    return obj


def advance(obj):
    obj.t+=1
    net=obj.network222
    net.advance(obj.t)
    net.settle(obj.t,CALM)
    net.prepare(obj.t,obj.wm.service,obj._lens221,CALM,0)


class TestSupport(unittest.TestCase):
    def test_examples(self):
        items=fixture_result()
        self.assertEqual(items["veto"]["current"]["T"],[0,1,0,0])
        self.assertEqual(items["duplicate"]["current"]["T"],[0,1,1,1])
        self.assertEqual(items["duplicate"]["next"]["R"],[0,0,1,1])

    def test_inert_backup_can_veto(self):
        obj=observer((0,(0,8,1)))
        obj.observe(None,CALM)
        self.assertEqual(obj.output()["counts"],
                         dict(open=1,admitted=1,one=1,veto_candidate=1,veto_one=1))
        before=obj.output()
        advance(obj)
        obj.observe(None,CALM)
        self.assertEqual(obj.output(),before)

    def test_duplicate_separates_once_per_window(self):
        obj=observer((1,(4,32,0)))
        obj.observe(None,CALM)
        self.assertEqual(obj.output()["counts"],
                         dict(open=1,admitted=1,one=1,duplicate_candidate=1,duplicate_admitted=1))
        for _ in range(3):
            advance(obj)
            obj.observe(None,CALM)
        data=obj.output()
        self.assertEqual(data["counts"]["still_eligible"],1)
        self.assertEqual(data["counts"]["later_distinct"],1)
        self.assertEqual(data["earliest"]["later_distinct"],
                         dict(start=90,step=91,primary=1,backup=2,sites=1))

    def test_guard_and_divergence(self):
        obj=observer((1,(4,32,0)))
        obj.observe(None,(.75,0.,0.,0.,0.))
        self.assertEqual(obj.output()["counts"],{})
        obj._report222["mask"]=()
        with self.assertRaises(AssertionError):
            obj.observe(None,CALM)


if __name__=="__main__":
    unittest.main()
