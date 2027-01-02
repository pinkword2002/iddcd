
"""Preflight tests use only reserved development worlds or synthetic examples."""
from base64 import b64decode, b64encode
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import product
from random import Random
from unittest.mock import patch
import unittest

from audit221 import Habitat212, NoWorld, fingerprint
from audit225_check import itinerary
from audit227_exact import estimate
from audit_check221 import charges
from data219 import load_rows
from mass227 import ranks
from rival226 import Anchor226
from rival227 import Witness227

from .analysis import numerator, price
from .challenger import Partial
from .cross import enumerate_gate, targets
from .design import (BASE, DATA, PLAN, LOCK, SEEDS, DEV, WARM, WAIT, OPEN, ROUNDS,
                     LEAD, PARENTS, BASE_RUNS, EXTRA_CAP, FUTURES, FAMILY, LIMIT,
                     UPSTREAM, checked, config, key, read, seal)
from .replay import Evidence, ORDER, Point, calendar, effect, horizon, reconstruct, reveal, wire
from .run import design


class Theory(unittest.TestCase):
    def test_construction(self):
        self.assertEqual((BASE_RUNS*len(SEEDS),EXTRA_CAP*len(SEEDS)),(8203200,600000))
        self.assertTrue(set(SEEDS).isdisjoint(DEV))
        self.assertEqual(len({key(x) for x in (*DEV,*SEEDS)}),len(DEV)+len(SEEDS))
        self.assertEqual(Counter(a for a,_ in targets()),FAMILY)
        self.assertEqual(len(set(targets())),494)
        self.assertEqual(LIMIT,dict(S=.01,C=.005,D=.005,L=25,Y=12))
        self.assertEqual(seal(BASE/"audit227_lock.json"),UPSTREAM)
        if PLAN.exists():
            self.assertEqual(read(PLAN),config())
        if LOCK.exists():
            self.assertEqual(checked(),seal(LOCK))

    def test_dates(self):
        def digest(seq):
            return sha256(b"".join(fingerprint(m,k)*n for n,m,k in seq)).hexdigest()
        for seed in DEV:
            w=Habitat212(seed,"pristine")
            warm,trial=design(seed,w.law)
            plant,T,P=calendar(seed)
            self.assertEqual(itinerary(T),digest(warm))
            self.assertEqual(len(T),WARM)
            self.assertEqual(len(P),ROUNDS)
            for a,b in zip(trial,P,strict=True):
                self.assertEqual(a[:2],b[:2])
                self.assertEqual(a[4],b[4])
                self.assertEqual(len(b[2]),WAIT)
                self.assertEqual(digest(a[2]),itinerary(b[2]))
                for f in FUTURES:
                    self.assertEqual(digest(a[3][f]),itinerary(b[3][f]))
                    self.assertEqual(len(b[3][f]),OPEN)
                for j,(s,r,u) in enumerate(zip(*b[3].values(),strict=True)):
                    self.assertEqual([x[1:] for x in (s,r)],[u[1:],u[1:]])
                    if j<b[4]:
                        self.assertEqual((r,u),(s,s))
                    else:
                        self.assertEqual(s[0],plant.origin)
                        self.assertEqual((s==r),(s==u))
                        if j==b[4]:
                            self.assertNotEqual(s,r)
                        self.assertEqual(sum(x!=y for x,y in zip(r[0],u[0],strict=True)),
                                         0 if r==s else 16)

    def test_signal_is_not_always_useful(self):
        helpful=price([8,0,0],[0,8,8])
        self.assertEqual([helpful[k]//16 for k in ("blind_min","table75","gate75","gate50",
                                                     "table100","label_min")],[4,2,2,4,0,0])
        harmful=price([0,8,8],[8,0,0])
        self.assertEqual(harmful["table75"],helpful["table75"])
        self.assertGreater(harmful["gate75"],harmful["gate50"])
        useless=price([0,8,0],[0,0,8])
        self.assertEqual(useless["table100"],useless["blind_min"])
        self.assertGreater(useless["table100"],useless["label_min"])
        dominated=price([1,1,1],[2,2,2])
        self.assertEqual(dominated["blind_min"],dominated["label_min"])
        self.assertLess(dominated["native"],dominated["gate75"])

    def test_all_edges(self):
        for v in product((0,1,100),repeat=6):
            a,b=v[:3],v[3:]
            table=price(a,b)
            self.assertEqual(table,dict(enumerate_gate(a,b)))
            quoted=numerator(dict(losses=dict(native=a,alt=b)),"alt")
            self.assertEqual(list(quoted.values()),[table["gate75"]-table[k]
                                                   for k in ("gate50","native","fallback")])

    def test_resampling_ranks(self):
        for values in ([4]*5,[2,1,4,-3,2],[-10,20,-5,8,0,0]):
            sums=sorted(sum(m) for m in product(values,repeat=len(values)))
            for k in (1,6,14,340):
                step=len(sums)
                h=40*k
                q=[sums[(step*i-1)//h] for i in (1,h-1)]
                self.assertEqual(estimate(values,k,500)["order"],q)
                self.assertEqual(ranks(values,k)["order"],q)
        z=estimate([1.,1.,1.],340,200,.005,rounded=True)
        self.assertFalse(z["passed"])
        self.assertFalse(z["excessive"])
        self.assertGreater(z["padding"],0)

    def test_run_metrics(self):
        series=[(.8,0.,0.,0.,0.),(.75,0.,0.,0.,0.),(0.,.75,0.,0.,0.),
                (0.,.74,0.,0.,0.),(0.,0.,.9,0.,0.)]
        self.assertEqual(horizon(series),dict(L=3,Y=2))
        self.assertEqual(horizon([series[3]]),dict(L=0,Y=0))


class Controller(unittest.TestCase):
    def test_light_policies_agree_with_paid_history(self):
        checks={"anchor":Anchor226(),"witness":Witness227(),"partial":Partial()}
        proof=Evidence()
        rng=Random(DEV.start)
        book={}
        for end in range(1,3001):
            s=rng.randrange(20)
            r=rng.randrange(-2,5)
            if r>=0:
                for judge in checks.values():
                    judge.observe(end,s,proof.role.get(s),r)
                book[s]=(r,None,end-1,None)
            proof.intake(end,s,r)
            lens=sum(1<<k for k in book if rng.random()<.08)
            for name,judge in checks.items():
                chosen=sum(1<<j for j in judge.mask(end,book))&~lens
                self.assertEqual(chosen,proof.direct(name,end,lens))
                self.assertFalse(r>=0 and chosen&(1<<s))

    def test_clear_partial_permutation(self):
        judge=Partial()
        for i in range(10):
            j=i%2
            judge.observe(i+1,j,None if i<2 else j,j)
        judge.observe(11,0,0,2)
        self.assertEqual(judge.recent,{0:(2,23)})
        judge.observe(12,1,1,2)
        self.assertEqual(judge.recent,{1:(2,24)})
        self.assertNotIn(0,judge.mask(12,{0:(2,None,11,None)}))
        self.assertNotIn(0,judge.mask(50,{0:(2,None,11,None)}))

    def test_direct_access_and_charges(self):
        world=Habitat212(DEV.start,"pristine")
        with patch.object(Habitat212,"__getattribute__",NoWorld.read):
            NoWorld.test(world)
            with self.assertRaises(AssertionError):
                NoWorld.call(getattr,world,"_rules")
        with self.assertRaises(AssertionError):
            charges(6,[6,6],Counter(),3)
        with self.assertRaises(AssertionError):
            charges(1<<17,[],Counter(),1)
        with self.assertRaises(AssertionError):
            charges(8193,[8193],Counter(),1)

    def test_intervention_and_prior(self):
        a=Point((4,1,0,0,"a"),0,(0.,),1,3000,(0.,))
        b=a._replace(wire=(4,0,0,0,"b"))
        c=a._replace(role=2)
        self.assertEqual(effect([a],[b],1,"once"),[1,0,0])
        self.assertEqual(reveal([a],[c],[((1,),)],[((2,),)]),1)
        with self.assertRaises(AssertionError):
            reveal([a],[b],[],[])
        with self.assertRaises(AssertionError):
            effect([a,a],[b,b],2,"once")

    def test_wire(self):
        raw=dict(log=b64encode(ORDER.pack(5,0,0,0,1)).decode(),labels=["r"])
        self.assertEqual(list(wire(raw,1,True)),[(5,0,0,0,"r")])
        for n,tag in ((1,False),(2,True)):
            with self.assertRaises(AssertionError):
                list(wire(raw,n,tag))
        with self.assertRaises(AssertionError):
            list(wire({**raw,"labels":["r","r"]},1,True))

    def test_mutations_when_an_archive_is_present(self):
        if not DATA.exists():
            self.skipTest("mutation checks run after the sealed archive is produced")
        row=next(load_rows(DATA))
        self.assertEqual(row["lock"],checked())
        arm=LEAD
        for mutation in ("latest","first","path","timing","price","other"):
            raw=deepcopy(row["history"][arm])
            item=raw["episodes"][0]
            native=item["branches"]["native"]
            block=native["paths"]["stable"]
            if mutation=="latest":
                x=bytearray(b64decode(block["log"]))
                x[7]=255
                block["log"]=b64encode(x).decode()
            if mutation=="first":
                native["first"]["stable/third"]+=1
            if mutation=="path":
                block["calendar"]="0"*64
            if mutation=="timing":
                item["trigger"]=item["common"]+1
            if mutation=="price":
                block["physical"]="1"*64
            if mutation=="other":
                block["six"][2]=OPEN+1
            with self.assertRaises(AssertionError):
                reconstruct(row["seed"],arm,raw)


if __name__=="__main__":
    unittest.main()
