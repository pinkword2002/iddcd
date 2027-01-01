from unittest import TestCase,main
from copy import deepcopy
from reopen225 import Recurrence,specs
from signal225 import Observed
from reopen_stats225 import TrialBook


class Recovery(TestCase):
    def setUp(self):
        self.g=Recurrence()
        self.r=TrialBook()
        self.v=Observed()
        self.book={}
        self.g.mode="pair"

    def feed(self,t,s,p):
        old=self.book.get(s)
        self.book[s]=(p,None,t-1,0.)
        self.g.observe(t,self.book,(s,old[0] if old else None,p))
        self.v.receive(s,p,t)
        self.r.intake(t,s,p)

    def run_aba(self,offset=0):
        for t,s,p in [(1,1,0),(2,2,1),(3,3,2),(4,0,0),(12,0,1),
                      (13,4,1),(14,5,2),(16,5,3),(17,0,1),(20,0,0)]:
            self.feed(t+offset,s,p)

    def test_related_and_older_only(self):
        self.run_aba()
        self.assertEqual(set(self.g.held(20,self.book,[])),{3,4})
        self.g.mode="full"
        self.assertEqual(set(self.g.held(20,self.book,[])),{1,2,3,4})
        self.g.mode="broad"
        self.assertFalse(self.g.held(20,self.book,[]))

    def test_match_independent_integer_ledger(self):
        self.run_aba(1024)
        for t in range(1044,1061):
            self.g.observe(t,self.book)
            self.r.intake(t,0,-1)
            for m in ("pair","full","broad","off"):
                self.g.mode=m
                for visible in ([],[3],[1,3]):
                    protected=sum(1<<s for s in visible)
                    self.assertEqual(sum(1<<s for s in self.g.held(t,self.book,visible)),
                                     self.r.required(t,protected,m,False))

    def test_return_cannot_affect_its_own_decision(self):
        self.run_aba()
        self.assertFalse(self.v.active(20))
        self.assertTrue(self.v.active(21))
        self.assertTrue(self.v.active(32))
        self.assertFalse(self.v.active(33))
        self.g.observe(31,self.book)
        self.assertEqual(len(self.g.recurrences),1)
        self.g.observe(32,self.book)
        self.assertFalse(self.g.recurrences)

    def test_visiting_different_station_is_not_a_reversal(self):
        self.feed(1,2,0)
        self.feed(10,2,1)
        self.feed(20,1,0)
        self.assertFalse(self.g.recurrences)
        self.assertFalse(self.v.active(21))

    def test_first_b_sets_the_clock(self):
        self.feed(1,1,3)
        self.feed(10,1,4)
        self.feed(46,1,4)
        q=deepcopy(self.g)
        q.observe(58,self.book,(1,4,3))
        self.assertEqual(q.recurrences,[(70,10,4,3)])
        self.feed(59,1,3)
        self.assertFalse(self.g.recurrences)

    def test_disjoint_cases(self):
        seeds=[z[0] for z in specs()]
        self.assertEqual(seeds,list(range(32590000,32590064)))


if __name__=="__main__":
    main()
