"""No Alpha 216 results are used to generate this independent challenge."""
from collections import deque
from copy import deepcopy
from statistics import fmean
import unittest

from mind215 import Individual215
from prev212 import Habitat212
from shift216 import LINES, Shift216, WARM, SPAN, TOTAL, effects, pair, window


class ShiftChecks(unittest.TestCase):
    def test_balanced_switch_and_return(self):
        stable,changed=(Shift216(2167001,x) for x in LINES)
        self.assertEqual(stable.law,changed.law)
        for step in (1,288,289,384,385,480,481,576,577,768):
            stable.t=changed.t=step-1
            a,b=({s:w.hazard(s) for s in w.law} for w in (stable,changed))
            if 289<=step<=384:
                self.assertTrue(all(abs(a[s]+b[s]-.76)<1e-12 for s in a))
            elif 385<=step<=480:
                self.assertEqual(set(b.values()),{.38})
            else:
                self.assertEqual(a,b)
            for role in range(5):
                self.assertAlmostEqual(fmean(b[s] for s in b if changed.law[s][0]==role),.38)

    def test_no_passive_signal_or_action_dependent_external_draw(self):
        normal=Habitat212(2167002,"pristine")
        stable,changed=(Shift216(2167002,x) for x in LINES)
        wanderer=Shift216(2167002,"changed")
        for tick in range(TOTAL):
            self.assertEqual(normal.public,stable.public)
            self.assertEqual(stable.public,changed.public)
            move=tick%4
            expected=normal.step(move)
            self.assertEqual(stable.step(move),expected)
            self.assertEqual(changed.step(move),expected)
            wanderer.step(4 if wanderer.public.ready else 3)
        self.assertEqual(stable._fail.getstate(),wanderer._fail.getstate())
        self.assertEqual(changed._fail.getstate(),wanderer._fail.getstate())

    def test_stale_cut_does_not_change_main_trajectory(self):
        example=pair(2167001,"full")
        self.assertEqual(example["stable"]["prefix"],example["changed"]["prefix"])
        a=Individual215(714,mode="full")
        w=Shift216(2167001,"changed")
        paid=deque(maxlen=3)
        window(a,w,"full",WARM,paid)
        sham=deepcopy(a,{id(a.port.bank):a.port.bank})
        self.assertIsNot(sham.episodes,a.episodes)
        mirror=window(sham,deepcopy(w),"full",SPAN,paid.copy())
        actual=window(a,w,"full",SPAN,paid)
        self.assertEqual(actual,mirror)
        self.assertEqual(actual[0],example["changed"]["reverse"])
        self.assertEqual(example["changed"]["clear"]["with_prefix_refs"],0)
        self.assertGreater(example["changed"]["reverse"]["with_prefix_refs"],0)

    def test_ambiguous_prefix(self):
        """Post-hoc counterexample, not an additional independent test world."""
        from mind216 import Individual216
        by_line = {}
        for line in LINES:
            a = Individual216(714, mode="adaptive")
            w = Shift216(2167116,line)
            prefix,_ = window(a,w,"adaptive",WARM,deque(maxlen=3),match=True)
            b = deepcopy(a,{id(a.port.bank):a.port.bank})
            b.episodes.clear()
            z = deepcopy(w)
            seen = []
            for branch,world in ((a,w),(b,z)):
                records = []
                for step in range(6):
                    obs = world.public,world.gaps
                    action = branch.decide(*obs)
                    price = branch.last["tokens"]
                    r = world.step(action,price)
                    records.append((obs,action,price,r))
                    if step == 5 and branch is a:
                        sample = branch.trace216
                        self.assertTrue(sample["reversal"])
                        self.assertTrue(sample["retained"])
                        self.assertLessEqual(max(sample["retained"]),WARM)
                    branch.receive(r)
                seen.append(records)
            kept,cleared = seen
            self.assertEqual(kept[:5],cleared[:5])
            self.assertEqual(kept[5][0],cleared[5][0])
            self.assertEqual((kept[5][1],cleared[5][1]),(3,4))
            self.assertEqual(any(cleared[5][-1].intake),line=="changed")
            by_line[line]=(prefix,kept,cleared)
        steady,changed = (by_line[line] for line in LINES)
        self.assertEqual(steady[0],changed[0])
        for branch in (1,2):
            self.assertEqual(steady[branch][:5],changed[branch][:5])
            self.assertEqual(steady[branch][5][:3],changed[branch][5][:3])

    def test_estimand_sign(self):
        # A stable benefit is not evidence that a reversal made memory harmful.
        a={"reverse":{"gap":.1,"severe":.2},"clear":{"gap":.2}}
        for key in ("common","return","settled"):
            a[key]=dict(a["reverse"])
        b=deepcopy(a)
        b["reverse"]["gap"]=.3
        p={"adaptive":{"changed":a,"stable":a},"unguarded":{"changed":b,"stable":a}}
        expected=(.2,-.2,-.2,0.,0.,0.)
        for have,want in zip(effects(p),expected,strict=True):
            self.assertAlmostEqual(have,want)


if __name__=="__main__":
    unittest.main()
