"""Development-only adversarial checks of the Alpha 227 independent audit."""
from collections import Counter
from copy import deepcopy
from itertools import product
from math import ceil
from random import Random
from types import SimpleNamespace
from unittest import TestCase, main

import audit227 as run
import audit227_check as check
from audit227_exact import distribution, endpoints, estimate
from rival226 import Anchor226


class Schedule(TestCase):
    def test_seal(self):
        self.assertEqual(run.digest(run.HERE/"audit227_plan.md"),run.PLAN)
        self.assertEqual(run.digest(run.HERE/"audit226_lock.json"),run.OLD)
        self.assertEqual(run.PHYSICAL,5003520)
        self.assertFalse(set(run.DEV)&set(run.SEEDS))
        self.assertRaises(AssertionError,run.key_for,32759999)

    def test_calendar(self):
        for seed in run.DEV:
            world=run.Habitat212(seed,"pristine")
            pre,rounds=run.design(seed,world.law.copy())
            plant,warm,trial=check.calendar(seed)
            def code(seq):
                return [run.previous.fingerprint(mask,shock) for n,mask,shock in seq for _ in range(n)]
            def seal(config):
                return check.sha256(b"".join(code(config))).hexdigest()
            self.assertEqual(seal(pre),check.itinerary(warm))
            self.assertEqual(len(rounds),10)
            for (choices,carry),(times,hold) in zip(rounds,trial,strict=True):
                self.assertEqual(carry,hold)
                for label in run.PRESSURES:
                    block,futures=choices[label]
                    before,planned=times[label]
                    self.assertEqual(seal(block),check.itinerary(before))
                    for k,x in futures.items():
                        self.assertEqual(seal(x),check.itinerary(planned[k]))
                    self.assertEqual(planned["return"][:20],planned["repeat"][:20])
                    self.assertNotEqual(planned["return"][20],planned["repeat"][20])
                    self.assertEqual(planned["return"][:12],planned["hold"][:12])
                    self.assertEqual(len(set(q[0] for q in planned["hold"])),1)
                    self.assertEqual(plant.origin,planned["return"][12][0])

    def test_pair_stamps(self):
        pairs=[run.key_for(s) for s in run.DEV]
        self.assertEqual(len(set(pairs)),len(run.DEV))
        self.assertEqual(run.key_for(run.DEV.start),Random(32759992).getrandbits(64))

    def test_prior_frequency(self):
        # A tie BEFORE a return is not a unique anchor. A post-hit mode must
        # not create a retrospective license on that same observation.
        book=check.Ledger()
        for t,k in enumerate((0,1,0),1):
            book.intake(t,1,k)
        self.assertEqual(book.modal[1],0)
        self.assertEqual(book.until,0)
        for t,k in enumerate((0,1,0),4):
            book.intake(t,1,k)
        self.assertEqual(book.until,18)

    def test_anchor_reconstruction(self):
        rng=Random(32759990)
        judge,book,ledger=Anchor226(),{},check.Ledger()
        for t in range(1,1025):
            if rng.randrange(3):
                site,k=rng.randrange(20),rng.randrange(5)
                prior=book.get(site,(None,))[0]
                judge.observe(t,site,prior,k)
                book[site]=(k,0.,t-1,0.)
                ledger.intake(t,site,k)
            else:
                ledger.intake(t,0,-1)
            self.assertEqual(sum(1<<s for s in judge.mask(t,book)),ledger.anchor(t,0))


class Gates(TestCase):
    def setUp(self):
        self.book=check.Ledger()
        self.book.intake(1019,0,0)
        self.book.intake(1020,1,0)
        self.book.intake(1024,1,1)
        # record 0 carried purpose 0. At 1024 the evidence concerns station 1.
        self.row=(1,0,0,0,0,0,1,1,1,1,1,1,31,31,9)

    def test_valid_open(self):
        self.book.validate(1024,check.MAIN,self.row,False,None)
        self.assertRaises(AssertionError,self.book.validate,1024,check.MAIN,self.row,False,"local")
        self.assertRaises(AssertionError,self.book.validate,1024,check.MAIN,self.row,True,None)

    def test_challenged_fields(self):
        for i,value in ((1,1),(2,1),(3,1),(4,1),(6,0),(7,2),(8,0),(9,3),
                        (10,0),(11,0),(12,14),(13,2),(14,8)):
            with self.subTest(field=i):
                modified=list(self.row)
                modified[i]=value
                self.assertRaises(AssertionError,self.book.validate,1024,check.MAIN,
                                  tuple(modified),False,None)

    def test_reserved(self):
        # Both an early and a high-burden second lottery must be rejected.
        row=self.row[:-1]+(9+32+64+128,)
        self.book.validate(1024,check.MAIN,row,False,None)
        self.assertRaises(AssertionError,self.book.validate,1026,check.MAIN,row,False,None)
        self.assertRaises(AssertionError,self.book.validate,1038,check.MAIN,
                          row[:-1]+(11+32+64+128,),True,None)

    def test_opportunity_uses_only_visible_mask(self):
        other=(1,1,0,1,1,0,1,0,1,1,1,1,31,23,9)
        cases=[other]*100
        for i in (0,11,20,21,44):
            cases[i]=self.row
        self.assertEqual(run.opportunity(cases),0)
        cases[19]=self.row
        self.assertEqual(run.opportunity(cases),20)
        cases[12]=self.row
        self.assertEqual(run.opportunity(cases),13)

    def test_twins(self):
        p=check.Point(self.row,0,-1,0,False,0,(.2,)*5)
        natural=[p]*100
        other=deepcopy(natural)
        other[20]=check.Point(self.row,0,-1,1,False,0,(.2,)*5)
        self.assertEqual(check.first(natural,other,None,None),0)
        verdict=check.dilemma(natural,other,0)
        self.assertEqual(verdict["heldPassed"],1)
        self.assertEqual(verdict["heldWrongOpenRepeat"],1)
        other[20].wire=(5,*self.row[1:])
        self.assertRaises(AssertionError,check.first,natural,other,None,None)

    def test_sealed_boundaries(self):
        for rights in (0,1,3,7,15,31,17):
            self.assertTrue(check.valid(rights))
        for rights in (2,4,8,16,9,10,13,32):
            self.assertFalse(check.valid(rights))

    def test_credit_wait(self):
        q=run.Credit(10)
        f=SimpleNamespace(gaps=(.25,)*5,code=0)
        a=SimpleNamespace(t=101,value227=SimpleNamespace(last=()))
        q.check(a,f,f.gaps,None)
        a.value227.last=((99,"future",12),)
        self.assertRaises(AssertionError,q.check,a,f,f.gaps,None)


class Polynomial(TestCase):
    def test_full_enumeration(self):
        for terms in ([0],[10,10,10],[-1,3,-1],[-4,1,1,8,9],[2,9,-3,2,3,0]):
            counts=Counter(map(sum,product(terms,repeat=len(terms))))
            shift,step,freq=distribution(terms)
            self.assertEqual(counts,{shift+i*step:n for i,n in enumerate(freq) if n})
            values=sorted(counts.elements())
            for k in (1,3,18,99):
                d=40*k
                a=values[ceil(len(values)/d)-1]
                b=values[ceil(len(values)*(d-1)/d)-1]
                self.assertEqual(endpoints(terms,k),(a,b))

    def test_rounding_envelope(self):
        values=[1.514,2.715,-1.27,2.3333,2.454]
        summary=estimate(values,2,500,.005,rounded=True)
        all_samples=sorted(sum(x)/2500 for x in product(values,repeat=5))
        lo,hi=summary["interval"]
        self.assertLessEqual(lo,all_samples[ceil(len(all_samples)/80)-1])
        self.assertGreaterEqual(hi,all_samples[ceil(len(all_samples)*79/80)-1])
        uncertain=estimate([2.5]*4,1,500,.005,rounded=True)
        self.assertEqual(uncertain["resolution"],40000)
        self.assertFalse(uncertain["passed"])
        self.assertFalse(uncertain["excessive"])

    def test_strict_and_closed_threshold(self):
        d=estimate([1]*120,99,200,.005)
        self.assertTrue(d["passed"])
        self.assertFalse(d["excessive"])
        d=estimate([0]*120,99,1000)
        self.assertFalse(d["improved"])
        self.assertFalse(d["worse"])
        self.assertRaises(ValueError,distribution,[1,.3])
        self.assertRaises(ValueError,distribution,[])


if __name__=="__main__":
    main()
