"""Independent substitution checks on artificial personal receipts."""
from unittest import TestCase,main
from induce226 import Clause226,Induction226
from bridge226 import Extracted,specs,EXEC,COLD,ARMS,N
from bridge226_stats import delta
from check_bridge226 import contrast
from rival222 import Teacher222


def initial():
    h = Induction226(0)
    h.finish(False)
    h.chosen = Clause226((2,0,24,6))
    h.receive(11,0,1,0,2)
    return h


class Transfer(TestCase):
    def test_only_own_receipts(self):
        r=initial()
        view={1:(1,None,1,0),2:(1,None,2,0)}
        plain,check=(Extracted(r,view,k) for k in (False,True))
        self.assertEqual(plain.mask(11,view),(1,2))
        self.assertFalse(check.mask(11,view))
        plain.observe(12,1,1,1)
        self.assertEqual(plain.node.checked,1)
        self.assertFalse(check.node.checked)
        self.assertFalse(r.checked)
        self.assertFalse(plain.mask(18,view))
        check.node.live=True
        self.assertEqual(check.mask(18,view),(1,2))
        check.node.n=2.
        check.high=True
        self.assertFalse(check.mask(18,view))
        check.high=False
        self.assertEqual(check.mask(18,view),(1,2))

    def test_seal_and_absent(self):
        self.assertRaises(AssertionError,Extracted,Induction226(12),{},True)
        p=Induction226(0)
        p.finish(False)
        for use in (True,False):
            r=Extracted(p,{},use)
            r.observe(1,1,None,0)
            r.observe(4,1,0,2)
            self.assertFalse(r.mask(4,{}))

    def test_time_window_and_cost(self):
        h=initial()
        q=Teacher222()
        q.observe(2,0,None,1)
        q.observe(3,1,None,1)
        q.observe(4,2,None,1)
        q.observe(11,0,1,0)
        states={0:(0,None,10,0),1:(1,None,2,0),2:(1,None,3,0)}
        replay=Extracted(h,states,False)
        for t in range(11,42):
            if t==15:
                q.observe(t,1,1,1)
                replay.observe(t,1,1,1)
                states[1]=(1,None,14,0)
            self.assertEqual(q.mask(t,states),frozenset(replay.mask(t,states)))
        self.assertEqual((EXEC,COLD,N*len(ARMS)),(9344,15488,13440))
        self.assertEqual(len(set(s[0] for s in specs())),128)
        self.assertFalse(set(specs(True))&set(specs()))

    def test_attribution_order(self):
        c=dict(T=55,X=45,P=71,G=49,N=50,F=41)
        self.assertEqual(delta(c,"X-half"),-36)
        self.assertEqual(sum(delta(c,k) for k in ("X-T","G-X","N-G","F-N")),delta(c,"F-T"))
        a=[(0,0,0),(1,0,0)]
        b=[(0,0,2),(0,0,0)]
        d=contrast({"T":a,"X":b},c,"X","T")
        self.assertEqual((d["first_action"],d["first_mask"]),(2,1))
        self.assertRaises(AssertionError,contrast,{"T":a,"X":a},c,"X","T")
        self.assertRaises(AssertionError,contrast,{"T":a,"X":[(1,0,0),b[0]]},c,"X","T")


if __name__=="__main__":
    main()
