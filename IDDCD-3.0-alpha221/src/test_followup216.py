"""The two engineering follow-ups remain isolated from prospective comparisons."""
from unittest import TestCase
from unittest.mock import patch

from effort216 import Shared216,sample
from mind216 import Individual216
from models214 import Competition214
from prev212 import Receipt212,Percept212
from retry216 import Backoff216
from test_control216 import SITE,GAPS,ZERO


class RetrySafety(TestCase):
    def test_one_miss_is_not_a_reason_to_delay(self):
        a=Backoff216()
        o=Percept212(SITE)
        press=a.decide(o,GAPS)
        a.receive(Receipt212(1,press,SITE,GAPS,ZERO,ZERO,o))
        self.assertFalse(a.streaks)
        follow=a.decide(o,GAPS)
        self.assertEqual(follow,9-press)
        a.receive(Receipt212(2,follow,SITE,GAPS,ZERO,ZERO,o))
        self.assertEqual(a.streaks[SITE],(1,2))
        self.assertEqual(a.hold[SITE],5)
        self.assertNotIn(a.decide(o,GAPS),(4,5))

    def test_station_local_reset_and_cap(self):
        # Inject post-validation closed outcomes to test just the new backoff.
        a=Backoff216()
        one=Percept212(SITE)
        other=Percept212((True,1,3))
        a.last={"kind":"trial"}
        def completed(t,o,hit=False):
            a.t=t
            y=(.2,0.,0.,0.,0.) if hit else ZERO
            a.receive(Receipt212(t,4,o.site,GAPS,y,ZERO,o))
        with patch.object(Individual216,"receive",return_value=None):
            for t,x in zip((1,8,20,40,70),(3,6,12,24,24)):
                completed(t,one)
                self.assertEqual(a.hold[SITE],t+x)
            completed(75,other)
            self.assertEqual(a.streaks[other.site],(1,75))
            self.assertEqual(a.streaks[SITE],(4,70))
            completed(122,other,True)
            self.assertNotIn(other.site,a.streaks)
            completed(135,one)
            self.assertEqual(a.streaks[SITE],(1,135))
            a.hold[SITE]=144
            completed(137,one)
            self.assertEqual(a.hold[SITE],144)
        a.enter()
        self.assertFalse(a.streaks)


class SharedPrediction(TestCase):
    def test_predict_before_and_after_update(self):
        a,b=Competition214(),Shared216()
        for i in range(192):
            feat=(i%2,i//3%2,i%5+1,int(i>=25))
            for _ in range(3):
                self.assertEqual(a.predict(feat),b.predict(feat))
            for model in (a,b):
                model.update(feat,(i%19<3 or i%6==2))
            self.assertFalse(b.memo)
            self.assertEqual(a.report(),b.report())
        self.assertEqual(b.calculations,192)
        self.assertEqual(b.requests,4*192)

    def test_direct_trajectory_matches(self):
        a=sample(2160291,"burst","adaptive",392)
        b=sample(2160291,"burst","shared",392)
        for field in ("decision_digest","commands","requests","lookups","tokens"):
            self.assertEqual(a[field],b[field])
        self.assertLess(b["calculations"],b["requests"])
