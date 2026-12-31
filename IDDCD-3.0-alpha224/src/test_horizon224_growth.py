"""First-parent sampling, legal ceilings and the explicit zero-trigger denominator."""
from base64 import b64encode
from collections import Counter
from types import SimpleNamespace
import unittest

import horizon224 as h
import horizon224_growth as g
import horizon224_growth_check as c
from calibrate221 import calendar
from check218 import physical


def packed(arm, *, resume=96):
    if arm == "pause":
        bits = [1 if i<resume else 17 for i in range(1,193)]
        return dict(tracked=[5],rights=b64encode(bytes(bits)),openings=[],classified=[],
                    status=[[s,[1]] for s in (0,96,192)])
    masks = [u for i in range(192) for u in (17,17 if i<24 or arm=="child" else 31 if i<36 else 23)]
    return dict(tracked=[5,13], rights=b64encode(bytes(masks)),
                openings=[] if arm=="child" else [[25,[13],[True]]],
                classified=[] if arm=="child" else [[25,[1]]],
                status=[[0,[1,1]],[96,[1,2]],[192,[1,2]]])


class ParentChecks(unittest.TestCase):
    def test_first_parent_and_cohort(self):
        events = [[13,"fused",[7,5]],[14,"differentiated",[7]],[15,"differentiated",[5]]]
        c.births(events)
        self.assertEqual(g.candidates(events),(5,[13,15]))
        with self.assertRaises(AssertionError):
            c.births([[9,"fused",[1,1]]])
        with self.assertRaises(AssertionError):
            g.candidates([])

    def test_selective_birth(self):
        def unit(t,uid,source,parents):
            return SimpleNamespace(born=t,uid=uid,source=source,operation="differentiated",
                                   parents=parents,live=False)
        net = SimpleNamespace(nodes={4:unit(1056,4,True,()),5:unit(1104,5,True,(4,)),
                                    6:unit(1056,6,False,(4,)),7:unit(1056,7,True,(4,))})
        self.assertEqual(g.newborns(net,1056),[[7,"differentiated",[4]]])
        self.assertEqual(g.statuses(net,[4,7,9]),[1,1,0])

    def test_pause_clock(self):
        masks,*_ = c.flags(packed("pause"),"pause",5,[13])
        self.assertFalse(masks[5][94]&16)
        self.assertTrue(masks[5][95]&16)
        with self.assertRaises(AssertionError):
            c.flags(packed("pause",resume=95),"pause",5,[13])

    def test_child_vote(self):
        _,nom,dec,witness = c.flags(packed("free"),"free",5,[13])
        self.assertEqual((nom,dec,witness),({13},{13},{13}))
        c.flags(packed("child"),"child",5,[13])
        with self.assertRaises(AssertionError):
            c.flags(packed("free"),"child",5,[13])
        data = packed("child")
        data.update(openings=[[25,[13],[False]]],classified=[[25,[None]]])
        with self.assertRaises(AssertionError):
            c.flags(data,"child",5,[13])

    def test_no_trigger(self):
        k,scene,stream = 62419911,"relay",1625
        state,ticks,*_ = calendar(k,scene,2240)
        log = []
        for i in range(2048):
            state,_,high,hit,*_ = physical(state,ticks[i],i,0,0)
            log.append((0,16*high+32*hit,0))
        row = dict(trigger=None,seed=k,scene=scene,stream=stream,prefix=h.pack(log),
                   scan=[[t,[]] for t in range(1056,2049,48)],routes=dict(normal=2048))
        counts = Counter()
        self.assertIsNone(c.observed(row,(k,scene,stream),counts))
        self.assertEqual((counts["no_trigger"], counts["executed"]),(1,2048))
        row["scan"][0][1].append([13,"differentiated",[5]])
        with self.assertRaises(AssertionError):
            c.observed(row,(k,scene,stream),counts)


if __name__ == "__main__":
    unittest.main()
