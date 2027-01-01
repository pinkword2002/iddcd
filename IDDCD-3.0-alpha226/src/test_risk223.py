"""Examples where the same mean hides different negative transfer."""
import unittest
from base64 import b64encode
from zlib import compress

import risk223 as r


class HarmTests(unittest.TestCase):
    def test_ties_and_thresholds(self):
        self.assertEqual(r.harms([44,45,46,45],[44,44,45,45],1),
            dict(neither=1, introduced=0, removed=1, persisted=2, reduced_but_persisted=1))
        self.assertEqual(r.harms([-1,0,1,2],[0,1,0,1],0),
            dict(neither=1, introduced=1, removed=1, persisted=1, reduced_but_persisted=1))

    def test_equal_means_different_people(self):
        a,b=[75,-75],[-75,75]
        self.assertEqual(r.terms(a),r.terms(b))
        self.assertEqual(r.harms(a,b,1), dict(neither=0, introduced=1, removed=1,
                                              persisted=0, reduced_but_persisted=0))

    def test_opposite_inside_receiver(self):
        row = dict(severe=dict(filtered=[50,70], legacy=[55,65], blank=[60,60]),
                   same_packet=dict(legacy=False),same_commands=dict(legacy=[False,False]))
        calc=r.diagnose([row],"legacy")
        self.assertEqual(calc["opposite_by_case"],1)
        self.assertEqual(calc["filtered_minus_reference"]["tied"],1)

    def test_bit_mask_and_no_grant(self):
        raw=b64encode(compress(bytes([18,8,16+32])*r.LENGTH)).decode()
        item=dict(actions=raw,post=dict(n=r.LENGTH,S=1),cut=dict(imported=0,live=0))
        self.assertEqual(r.same(item),(r.LENGTH,bytes([2])*r.LENGTH))
        rows=[dict(case=c,seed=r.FIRST,steps=r.LENGTH,packets={m:dict(rules=[]) for m in r.METHODS},
                   arms={m:item for m in r.METHODS}) for c in r.CASES]
        out=r.inspect(r.FIRST,rows)
        self.assertEqual(out["donor"],32310000)
        self.assertTrue(all(all(v) for v in out["same_commands"].values()))
        item["cut"]["live"]=1
        with self.assertRaisesRegex(ValueError,"imported decisions"):
            r.inspect(r.FIRST,rows)
        item["post"]["S"]=0
        with self.assertRaisesRegex(ValueError,"endpoint"):
            r.same(item)


if __name__=="__main__":
    unittest.main()
