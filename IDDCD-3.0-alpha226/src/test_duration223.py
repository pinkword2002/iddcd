"""Check the two implementations of a multi-period calendar independently."""
from collections import Counter
from unittest import TestCase,main
import duration223 as d


class CalendarTests(TestCase):
    def test_rotation_and_lock(self):
        self.assertEqual(d.check(),"0373289f3762a7fb240c2c1e60bc38860a130617972f3ff38567278754c58cc5")
        items=list(d.specs())
        self.assertEqual(sum(n*len(m) for _,_,_,_,n,m in items),403200)
        self.assertEqual(Counter(s[2] for s in items),{m:3 for m in d.CASES})
        self.assertEqual(len({s[3] for s in items}),12)

    def test_schedules_repeat_but_randomness_continues(self):
        seed=32389000
        for c in d.CASES:
            w,parts=d.world(seed,c,d.N)
            state,ticks,_,mark=d.calendar(seed,c,d.N)
            self.assertEqual(d.b.b.signature(parts),mark)
            self.assertEqual((w.t,w.gaps),(0,state[1]))
            self.assertEqual(len(ticks),5*2240)
            self.assertEqual([x[2:4] for x in ticks[:2240]],[x[2:4] for x in ticks[-2240:]])
            self.assertNotEqual(ticks[0][4:],ticks[-2240][4:])
            self.assertEqual(d.numeric.DAYS,2240)

    def test_weighted_denominators(self):
        def piece(n,loss):
            return dict(n=n,windows=0,allowed=0,severe={m:loss for m in d.ARMS},
                       commands={m:0 for m in d.ARMS[1:]})
        summary=d.total([piece(1216,5),piece(2240,45)])
        self.assertEqual(summary["S"][d.b.OWN],50/3456)
        self.assertEqual(summary["active"],0)


if __name__=="__main__":
    main()
