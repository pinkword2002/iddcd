from unittest import TestCase
from factual219 import estimate,contrast
class Identity(TestCase):
    def test_relative_loss_and_selection(self):
        for r1,r0 in ((.1,.2),(.2,-.3),(.1,.1)):
            for p in (.11,.5,.86):
                v=dict(start=1,m0=.012,m1=.026,p=p,p0=.22,raw=.014,legacy_prior=.002,gain=.017)
                by=[]
                for take,y in ((False,r0),(True,r1)):
                    a=estimate([.5]+[.5-y]*12,[dict(v,chosen=take)],.3)
                    by.append(a[0][-1])
                for name,g in (("offline",.014),("time",.002),("null",0.)):
                    gain=r1-r0
                    self.assertAlmostEqual((1-p)*by[0][name]+p*by[1][name],
                                           (gain-g)**2-(gain-.017)**2)
                self.assertAlmostEqual((1-p)*by[0]["gain"]+p*by[1]["gain"],r1-r0)
    def test_right_censoring(self):
        self.assertEqual(estimate([.2]*12,[dict(start=1,p=.23,chosen=False)],.4),[])
    def test_coupling_invariance(self):
        a,b,f,g=.04,-.02,.01,-.002
        self.assertAlmostEqual(contrast(f,g,a)+contrast(f,g,b),2*contrast(f,g,(a+b)/2))
