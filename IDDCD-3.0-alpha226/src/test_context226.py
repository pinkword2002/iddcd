"""Context boundary tests use a development individual only."""
from unittest import TestCase,main
from copy import deepcopy

from context226 import prepare, change, pilot, specs
from lab225 import monitored,clone
from rights223 import ALL,E,D
from induce226 import Clause226
from state215 import encode_state,decode_state


class Boundary(TestCase):
    @classmethod
    def setUpClass(cls):
        with monitored() as tools:
            cls.a,cls.w,_,_,cls.start = prepare(pilot()[0],tools)
        assert cls.start["live"]

    def instance(self):
        return clone(self.a,self.w)[0]

    def test_reset_loses_the_rule(self):
        person = self.instance()
        before = person.t
        person.enter()
        current = person.report226()["program"]
        self.assertEqual(before,person.t)
        self.assertTrue(current["sealed"])
        self.assertIsNone(current["expr"])
        self.assertIsNone(person.teacher222)
        self.assertRaises(ValueError,change,person,"carry")

    def test_no_clock_scores_or_delegation(self):
        for arm in ("carry","mute","fixed"):
            x = self.instance()
            old = x.network222.program
            change(x,arm)
            node = x.network222.program
            self.assertIsNot(old.chosen,node.chosen)
            self.assertEqual(old.chosen.expr,node.chosen.expr)
            self.assertEqual((node.labels,node.live,node.grants,node.n,node.rights),
                             (0,False,0,0.,E))
            self.assertFalse(any(node.chosen.due) or any(node.chosen.start))
            self.assertEqual(bool(node.cap&D),arm!="mute")
            self.assertFalse(x.network222.duration.last)
            self.assertEqual(decode_state(encode_state(x)).report226(),x.report226())
            self.assertRaises(ValueError,change,x,"fixed")

    def test_unqualified_never_carried(self):
        for arm in ("carry","mute","fixed"):
            x = self.instance()
            x.network222.program.live = False
            change(x,arm)
            self.assertIsNone(x.network222.program.chosen)

    def test_no_import_of_new_authority(self):
        person = self.instance()
        person.limit226(ALL^D)
        snap=encode_state(person)
        self.assertRaises(ValueError,change,person,"carry")
        self.assertEqual(snap,encode_state(person))

    def test_distinguish_expression_only_from_known_rule(self):
        x = self.instance()
        e = (2,0,24,-1)
        x.network222.program.chosen = Clause226(e)
        other=deepcopy(x)
        change(x,"carry")
        change(other,"fixed")
        self.assertEqual(x.network222.program.chosen.expr,e)
        self.assertEqual(other.network222.program.chosen.expr,(2,0,24,6))

    def test_balance(self):
        assignment = [(s%4,kind,delta) for s,kind,_,delta in specs()]
        self.assertEqual(len(set(assignment)),32)
        self.assertTrue(all(assignment.count(x)==2 for x in assignment))


if __name__=="__main__":
    main()
