"""Small constructive checks for provenance, new evidence and separable authority."""
from copy import deepcopy
import json
from unittest import TestCase, main

from network222 import (COST,DEMO,BUFFER,LIMIT,FEATURES,FAR,VERSION,ChangeMemory,Network222,
                        Structure222,covers,validate_packet)
from state215 import encode_state,decode_state
import kernel222  # register the finite graph in the journal codec


def x(i,j=0):
    return (i,j)+(0,)*(len(FEATURES)-2)


def rule(j,k,le=1):
    return (((j,k,le),),)


def experience(g,t,f,truth):
    g.feedback(t,("A",t%2),0,int(truth),f,None)


class Ledger(TestCase):
    def test_prospective_features(self):
        h=ChangeMemory()
        self.assertIsNone(h.encode(0,(0,0,0,0)))
        h.observe(10,0,1)
        self.assertEqual(h.encode(12,(0,9,5,1))[:6],(2,2,FAR,2,6,2))
        self.assertEqual(h.encode(12,(1,9,9,1))[5],FAR)
        h.observe(20,1,0)
        self.assertEqual(h.encode(20,(0,0,5,1))[7:],(1,1,1,1))
        h.observe(65,3,4)
        h.observe(74,None,None)
        self.assertEqual(h.encode(74,(0,0,5,1))[6:8],(2,2))
        h.observe(129,None,None)
        self.assertIsNone(h.encode(129,(0,0,5,1)))

    def test_induction_and_severance_without_credit(self):
        g=Network222("adaptive222")
        for i in range(1,32):
            g.demonstrate(i,[(x(j),int(j<10)) for j in range(20)])
        self.assertEqual(len(g.examples),DEMO)
        self.assertTrue(g.imitation)
        self.assertEqual(g.stats["fp"]+g.stats["fn"],0)
        self.assertGreater(len(g.nodes),0)
        self.assertFalse(g.eligible())
        g.sever(31)
        self.assertEqual((g.packet()["rules"],len(g.examples),g.imitation),([],0,()))
        for t in range(32,36):
            experience(g,t,x(8),1)
        self.assertTrue(g.evaluate(x(8),g.eligible())[0])
        self.assertFalse(g.evaluate(x(11),g.eligible())[0])
        self.assertEqual(g.stats["external_grants"],1)
        h=Network222("native222")
        data=json.loads(json.dumps(g.packet()))
        self.assertEqual(data,dict(format=VERSION,rules=[[1,[[[0,9,1]]]]]))
        h.transplant(0,data)
        self.assertFalse(h.eligible())
        for t in range(1,5):
            experience(h,t,x(6),1)
        self.assertEqual(h.stats["exported_grants"],1)
        self.assertTrue(h.evaluate(x(6),h.eligible())[0])
        h.disabled=True
        self.assertFalse(h.evaluate(x(6),h.eligible())[0])

    def test_no_prebirth_or_same_site_grant(self):
        p=Structure222(1,1,5,1,rule(0,10),"external",())
        with self.assertRaises(RuntimeError):
            p.see(5,1,x(5),1,False)
        for t in range(6,14):
            p.see(t,1,x(5),1,False)
        self.assertFalse(p.live)
        self.assertEqual(p.see(14,2,x(5),1,False),"granted")
        with self.assertRaises(RuntimeError):
            p.see(14,2,x(5),1,False)
        for t in range(15,48):
            if p.see(t,1,x(5),0,False)=="revoked":
                break
        self.assertTrue(p.revoked)
        self.assertEqual((p.live,p.samples,len(p.sites)),(False,0,0))
        for i in range(1,5):
            p.see(t+i,i%2,x(5),1,False)
        self.assertTrue(p.live)

    def test_conflict_differentiation_requires_independent_credit(self):
        g=Network222("adaptive222")
        parent=g._add(0,1,1,rule(0,7),"external")
        for t in range(1,17):
            experience(g,t,x(1,t%2),t%2)
        g._differentiate(16,[parent])
        children=[v for v in g.nodes.values() if v.parents]
        self.assertEqual(len(children),2)
        self.assertTrue(all(not p.live and p.samples==0 and p.source for p in children))
        self.assertEqual({p.sign for p in children},{0,1})
        self.assertEqual([p.sign for p in children if covers(p.clauses,x(1,0))],[0])
        self.assertEqual([p.sign for p in children if covers(p.clauses,x(1,1))],[1])

    def test_fusion_without_parents_and_local_withdrawal(self):
        g=Network222("adaptive222")
        a=g._add(0,0,1,rule(0,1),"generated")
        b=g._add(0,0,1,rule(1,1),"generated")
        left,right=x(1,4),x(4,1)
        for t in range(1,17):
            experience(g,t,(left,right)[(t//2)%2],1)
        g._fuse(16,[a,b])
        p=g.nodes[3]
        self.assertEqual(set(p.parents),{1,2})
        self.assertFalse(p.live)
        g._remove(16,a)
        g._remove(16,b)
        for t in range(17,25):
            experience(g,t,(left,right)[(t//2)%2],1)
        self.assertTrue(p.live and p.eligible(left) and p.eligible(right))
        self.assertFalse(p.eligible(x(4,4)))
        for t in range(25,45):
            experience(g,t,right if (t-1)%4<2 else left,int((t-1)%4<2))
        self.assertGreater(g.stats["region_revoked"],0)
        self.assertTrue(p.live)
        self.assertTrue(p.eligible(right))
        self.assertFalse(p.eligible(left))
        self.assertEqual(g.stats["eliminated"],2)
        raw=encode_state(g)
        recovered=decode_state(raw)
        self.assertEqual(raw,encode_state(recovered))
        self.assertTrue(recovered.nodes[3].eligible(right))
        self.assertFalse(recovered.nodes[3].eligible(left))

    def test_capped_agreement_and_opposition(self):
        g=Network222("adaptive222")
        a=g._add(0,0,1,rule(0,1),"generated")
        b=g._add(0,0,1,rule(0,2),"generated")
        c=g._add(0,1,1,rule(0,1),"external")
        d=g._add(0,1,0,rule(0,1),"external")
        for p in (a,b,c,d):
            p.live=True
        self.assertFalse(g.evaluate(x(1),[(.055,a),(.055,b)])[0])
        self.assertTrue(g.evaluate(x(1),[(.055,a),(.055,c)],True)[0])
        self.assertFalse(g.evaluate(x(1),[(.09,a),(.1,d)],True)[0])
        self.assertEqual((g.stats["competitive"],g.stats["joint"]),(1,1))
        g.mode="solo222"
        self.assertFalse(g.evaluate(x(1),[(.055,a),(.055,c)])[0])

    def test_source_isolation_and_capacity(self):
        g=Network222("adaptive222")
        fixed=g._add(1,0,1,rule(0,5),"generated")
        for t in range(1,40):
            g._add(t*49,1,1,rule(0,t),"external")
        self.assertIs(g.nodes[fixed.uid],fixed)
        self.assertEqual(len(g.nodes),LIMIT+1)
        self.assertGreater(g.stats["eliminated"],0)
        self.assertEqual(g.stats["peak"],LIMIT+1)
        self.assertFalse(g.eligible())
        same=g._add(39*49,1,1,rule(0,39),"external")
        self.assertIsNone(same)
        for t in range(2100,2600):
            experience(g,t,x(t%8,t%3),int(t%8<4))
        self.assertEqual(len(g.receipts),BUFFER)
        self.assertLessEqual(g.stats["peak"],2*LIMIT)
        for p in g.nodes.values():
            self.assertLessEqual(len(p.history),32)
            self.assertLessEqual(len(p.sites),2)

    def test_no_code_or_authority_from_data(self):
        g=Network222("adaptive222")
        ok={"format":VERSION,"rules":[[1,[[[0,5,1]]]]]}
        validate_packet(ok)
        for packet in (None,{},dict(ok,weight=99),dict(ok,rules=ok["rules"]*(LIMIT+1)),
                       dict(ok,rules=[["score",[]]]),dict(ok,rules=[[1,[]]]),
                       dict(ok,rules=[[1,[[[0,True,1]]]]]),dict(ok,rules=[[0,[[[0,999,1]]]]]),
                       dict(ok,rules=ok["rules"]+[[1,[[["lambda",5,1]]]]])):
            with self.assertRaises(ValueError):
                g.transplant(0,packet)
            self.assertEqual(g.serial,0)


if __name__=="__main__":
    main()
