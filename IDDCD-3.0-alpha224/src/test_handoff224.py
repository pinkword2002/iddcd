"""Expiry reconstruction and balanced-sample controls."""
from random import Random
from unittest import TestCase
from handoff224 import Book, specs, SCENES
from rival222 import Teacher222


class Handoff224(TestCase):
    def test_clock_reconstruction(self):
        # Keep an independently updated public receipt book.
        observed=Book()
        rule=Teacher222()
        book={}
        rng=Random(224)
        for t in range(1,4001):
            if rng.random()<.35:
                s=rng.randrange(20)
                y=rng.randrange(5)
                old=book.get(s,(None,))[0]
                observed.observe(t,s,y)
                rule.observe(t,s,old,y)
                book[s]=(y,None,t-1)
            self.assertEqual(observed.targets(t),sum(1<<s for s in rule.mask(t,book)))

    def test_same_receipt_cannot_be_an_old_record(self):
        b=Book()
        b.observe(1,2,1)
        b.observe(2,3,1)
        b.observe(3,3,0)
        self.assertEqual(b.targets(3),1<<2)
        self.assertEqual(b.targets(26),1<<2)
        self.assertEqual(b.targets(27),0)

    def test_release_on_confirming_a_pre_alarm_receipt(self):
        b=Book()
        for s in range(3):
            b.observe(s+1,s,0)
        b.observe(5,0,1)
        b.observe(7,1,0)
        self.assertEqual(b.targets(12),1<<2)
        self.assertEqual(b.targets(13),0)

    def test_no_overlap_and_balanced_strata(self):
        entries=list(specs())
        self.assertEqual(len(entries),96)
        self.assertEqual(len({i for i,s,r in entries}),96)
        self.assertEqual(len({r for i,s,r in entries}),96)
        self.assertEqual([s for i,s,r in entries],list(SCENES)*24)
