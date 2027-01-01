"""Round-trip a short trajectory without relying on the simulator to audit it."""
from base64 import b64encode
from unittest import TestCase
from unittest.mock import patch
import zlib

import census218 as census
import ledger218 as ledger
import bench218 as study


class Ledger218(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.n=224
        cls.scene="patch"
        cls.seed=2180289
        cls.context=census.calendar(cls.seed,cls.scene,cls.n)
        cls.mode=study.OWN
        log=ledger.Ledger()
        with patch.object(study,"make",log.start),patch.object(study,"check_cost",log.observe):
            cls.ref=study.trajectory(cls.seed,cls.scene,cls.mode,2180288,cls.n)
        row=dict(seed=cls.seed,scene=cls.scene,stream=2180288,arms={cls.mode:cls.ref})
        cls.data=log.export(row,cls.n)["arms"][cls.mode]

    def test_lossless_and_no_action_effect(self):
        self.assertEqual(self.ref,study.trajectory(self.seed,self.scene,self.mode,2180288,self.n))
        self.assertEqual(ledger.unpack(self.data,self.n),tuple(census.lanes(self.data,self.n)))
        result=census.rebuild(self.context,self.mode,self.ref,self.data)
        self.assertEqual(result["longest"],self.ref["longest"])
        self.assertEqual(result["high"],self.ref["high"])
        self.assertEqual(result["tokens"],self.ref["tokens"])

    def test_lane_substitution_rejected(self):
        for lane in range(4):
            b=bytearray(b"".join(ledger.unpack(self.data,self.n)))
            b[lane*self.n+5]^=1
            other=b64encode(zlib.compress(b)).decode()
            with self.subTest(lane=lane),self.assertRaises(AssertionError):
                census.rebuild(self.context,self.mode,self.ref,other)
        with self.assertRaises(AssertionError):
            census.lanes(self.data,self.n-1)

    def test_streak_cannot_be_replaced_by_total(self):
        broken=dict(self.ref,longest=self.ref["longest"]+1)
        with self.assertRaises(AssertionError):
            census.rebuild(self.context,self.mode,broken,self.data)
