"""Supplementary evaluator tests. No validation-world outcomes used."""
from base64 import b64encode
from collections import Counter
from copy import deepcopy
from random import Random
from unittest import TestCase, main

import bench226 as bench
import calendar226 as c
from check_duration226 import Reconstruction
from duration226 import TAGS
from duration226_stats import times, predictions
import play226
from recovery226 import Duration226
import school226 as sc


class Trials(TestCase):
    def test_two_calendars_match_all_families(self):
        for seed in range(32600500,32600504):
            w,line,signature = c.world(seed)
            root,ticks,alternative,base = c.numeric(seed)
            self.assertEqual(signature,alternative)
            self.assertEqual(len(line),len(ticks))
            self.assertEqual(c.N,len(ticks))
            self.assertEqual(base,tuple(w.law[s][0] for s in c.SITES212))
            for half in range(2):
                group = c.factors(seed)[6*half:6*half+6]
                self.assertCountEqual([x[0] for x in group],c.FAMILIES)
                short = c.PHASE[seed%4][half]=="S"
                self.assertCountEqual([x[1] for x in group],(c.SHORT if short else c.LONG)*2)
            for i,(family,width,_) in enumerate(c.factors(seed)):
                start = c.CUT+c.BLOCK*i+c.OUTAGE
                def altered(k):
                    return sum(a!=b for a,b in zip(ticks[start+k][2],base))
                self.assertEqual(altered(0),4 if family=="local" else 16)
                if family=="relapse":
                    self.assertEqual((altered(width),altered(width+9),altered(width+40)),(0,16,0))
                if family=="stagger":
                    self.assertEqual((altered(width),altered(width+27)),(8,0))
                if family=="partial":
                    self.assertEqual(altered(c.POST-1),8)
                if family=="extended":
                    self.assertEqual((altered(164),altered(165)),(16,0))

    def test_true_first_return_hidden_by_relapse(self):
        history = [(None,None,[k]) for k in [0,1,0,1,1,1,1,0]+[0]*146]
        entry = (2,2,2,0,0,1,0,0,0,0,0,*([.5]*15))
        hits = [(1,0,None,0),(2,0,0,1),(7,0,1,1),(8,0,1,0)]
        target = times([entry],hits,history)[0,2]
        self.assertEqual(target,(1,6,5))
        losses,terms = predictions(entry,target)
        self.assertEqual(terms[0],(1,.5,0,1))
        self.assertEqual(losses["half"],.25)
        self.assertEqual(times([entry],hits[:-1],history)[0,2],(1,145,5))
        self.assertRaises(AssertionError,times,[entry,entry],hits,history)

    def test_144_boundary(self):
        entry = (2,2,2,0,0,1,0,0,0,0,0,*([.5]*15))
        for t in (143,144,145):
            stream = [(0,0,[1])]*(1+t)+[(0,0,[0])]*20
            self.assertEqual(times([entry],[(2+t,0,1,0)],stream)[0,2],(t,t,0))

    def test_random_personal_evidence_against_independent_scorer(self):
        rng = Random(32600513)
        actual,rebuild = Duration226(), Reconstruction()
        records = {}
        kinds = Counter()
        first = False
        for t in range(1,2801):
            if t>1:
                old = list(records)
                rng.shuffle(old)
                screened = tuple(old[:5])
                high = t%4==1
                decision, evidence = actual.release(records,screened,high,"adaptive226")
                plan = dict(before=sum(1<<k for k in screened),high=high,
                            released=sum(1<<k for k in decision))
                result = rebuild.permissions(t-1,plan)
                by_site = {s:(kind,n,m,v) for _,s,kind,n,m,v in result}
                self.assertEqual(set(by_site),{row[0] for row in evidence})
                for s,value,tag,n,m in evidence:
                    kind,x,y,p = by_site[s]
                    kinds[tag] += 1
                    self.assertEqual((TAGS[kind],x,y),(tag,n,m))
                    self.assertAlmostEqual(value,p,places=11)
                if decision and not first:
                    first = True
                    plan["released"] ^= 1<<decision[0]
                    self.assertRaises(AssertionError,deepcopy(rebuild).permissions,t-1,plan)
            hit = None
            if rng.random()<.66:
                place = rng.randrange(12)
                old = records.get(place,(None,))[0]
                new = (place%4+int(40<=t%92<67)+int(rng.random()<.019))%4
                actual.observe(t,place,old,new)
                hit = t,place,old,new
                records[place] = new,None,t-1,None
            else:
                actual.advance(t)
            rebuild.at(t,hit)
        self.assertTrue(first)
        self.assertTrue(set(TAGS)<=set(kinds))
        self.assertEqual({k:rebuild.counts[k] for k in actual.tally},actual.tally)
        self.assertGreater(actual.tally["tested"],0)
        self.assertGreater(actual.tally["reversal"],0)

    def test_sampling_units_and_teachers(self):
        seen = set()
        for lab,n in ((bench,304),(sc,128)):
            ids = {x[0] for x in lab.specs()}
            self.assertFalse(ids & seen)
            seen.update(ids)
            self.assertEqual(len(ids),n)
        for seed in range(32600500,32600516):
            self.assertCountEqual(sc.order(seed),sc.CANDIDATES)
        self.assertEqual(len(sc.ARMS),13)
        self.assertEqual(sc.TOTAL,26692)
        self.assertEqual(sum(x["logical"] for x in bench.size().values()),35998720)
        self.assertEqual(sum(x["executed"] for x in bench.size().values()),26692608)

    def test_replay_refuses_changes(self):
        frame = play226.WIRE.pack(4101,1,0,100,140,150,3,13)
        z = b64encode(frame*192).decode("ascii")
        rows = [dict(count=1,planned=12,archive="development"),
                dict(seed=0,block=1,items=[[3]],first=[0]*3,
                     series=[z]*4,totals=[[12,48,192] for _ in range(4)])]
        play226.verify(rows)
        for k,v in (("totals",[[12,48,191]]*4),("first",[0,1,2]),("series",[z,z,z,z[:-4]])):
            self.assertRaises(ValueError,play226.verify,[rows[0],dict(rows[1],**{k:v})])


if __name__=="__main__":
    main()
