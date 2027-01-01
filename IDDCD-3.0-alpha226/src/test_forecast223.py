"""Prospective-baseline audit, including look-ahead and support checks."""
from random import Random
from unittest import TestCase,main

from forecast223 import Baseline
from forecast_check223 import predict,uncertainty
from forecast_study223 import FIRST,N,specs,lock
from fork223 import specs as previous
from bench223 import specs as main_study


class ForecastChecks(TestCase):
    def test_batch_equivalence(self):
        rng=Random(225)
        obs=[[rng.random() for _ in range(5)] for t in range(2240)]
        learner=Baseline()
        y=[learner.observe(t,g) for t,g in enumerate(obs)]
        starts=[0,1,11,12,13,16,38,51,201,721,1172,1397,1980,2239]
        old=predict(obs,starts)
        self.assertEqual(learner.samples,557)
        self.assertEqual((len(learner.targets),len(learner.queue)),(12,3))
        for t in starts:
            self.assertAlmostEqual(old[t],y[t],places=11)
        with self.assertRaises(ValueError):
            learner.observe(2241,obs[-1])

    def test_future_is_unobserved(self):
        x=[(.1,.3,.4,.5,.6)]*120
        altered=x[:99]+[(.9,.7,.8,.2,.6)]*21
        self.assertEqual(predict(x,[12,18,66,98]),predict(altered,[12,18,66,98]))
        self.assertNotEqual(predict(x,[118]),predict(altered,[118]))
        a=Baseline()
        a.observe(0,x[0])
        for t in range(1,12):
            a.observe(t,x[t])
        self.assertFalse(a.samples)
        a.observe(12,x[12])
        self.assertEqual(a.samples,1)

    def test_known_zero_and_nonzero_effects(self):
        unadjusted,residual,optimal,truth=uncertainty({"0":.2,"1":.2},[.4],.5,.2,0)
        self.assertGreater(unadjusted,0.)
        self.assertEqual(residual,0.)
        self.assertAlmostEqual(optimal,0.)
        self.assertEqual(truth,0.)
        raw,new,best,squared=uncertainty({"0":.3,"1":.5},[.4],.0,.4,0)
        self.assertAlmostEqual(squared,.04)
        self.assertAlmostEqual(best,0.)
        self.assertLess(new,raw)
        with self.assertRaises(AssertionError):
            uncertainty({"0":.3},[.4],.0,.4,0)

    def test_independent_worlds(self):
        lock()
        used={sp[1] for sp in main_study()}|{sp[0] for sp in previous()}
        keys={sp[1] for sp in specs()}
        self.assertEqual(keys,set(range(FIRST,FIRST+N)))
        self.assertFalse(used&keys)
        self.assertEqual(sum(sp[4]*len(sp[5]) for sp in specs()),573440)


if __name__=="__main__":
    main()
