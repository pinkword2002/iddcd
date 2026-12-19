import unittest
import numpy as np
from iddcd12.identify import ROUTES,modifier,probability,cells,candidates,likelihood


class Identification(unittest.TestCase):
    def test_midpoint(self):
        for kind in ROUTES:
            self.assertEqual(modifier(np.array([.5]),kind)[0],1.)

    def test_alias_exact(self):
        for span in ('fixed','narrow','wide'):
            x=cells(span)
            np.testing.assert_array_equal(probability(x,.32,.3,'hidden_via'),probability(x,.32,.3,'mixed'))

    def test_fixed_tie(self):
        x=cells('fixed')
        fit=[candidates(x,k) for k in ROUTES]
        rng=np.random.default_rng(42)
        train,test=rng.integers(10,size=(2,30,27))
        score=likelihood(fit,10,train,test)
        np.testing.assert_allclose(score.std(1),0,atol=1.e-12)

    def test_population_truth(self):
        x=cells('wide')
        fit=[candidates(x,k) for k in ROUTES]
        mean=np.stack([probability(x,.32,.3,k) for k in ROUTES])
        score=likelihood(fit,1,mean,mean)
        np.testing.assert_array_equal(np.argmin(score,axis=1),[0,1,2])
