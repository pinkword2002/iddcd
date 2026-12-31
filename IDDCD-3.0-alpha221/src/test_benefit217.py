"""Independent timing and assignment checks. Uses only synthetic development worlds."""
from collections import Counter, deque
from dataclasses import replace
from math import fsum
from random import Random
from statistics import fmean
from unittest import TestCase
from unittest.mock import patch

from benefit217 import Benefit217, DECAY, HORIZON, effect
from mind217 import Individual217
from scenes217 import World217
from state215 import decode_state, encode_state


def forbidden(*args, **kwargs):
    raise AssertionError("the controller attempted to run a world")


def score(row, y):
    # Centered single residual form, algebraically equivalent to the two-arm form.
    p, a = row["p"], int(row["chosen"])
    baseline = (1-p)*row["m1"] + p*row["m0"]
    return (a-p)*(y-baseline)/(p*(1-p))


def discounted(data):
    """Reconstruct all sufficient statistics by summing past rows, not updating state."""
    terms = [[] for _ in range(6)]
    for age, (x, r) in enumerate(reversed(data)):
        bit = int(x["chosen"])
        values = [1, score(x,r), 1-bit, (1-bit)*r, bit, bit*r]
        for arr, value in zip(terms,values):
            arr.append(DECAY**age * value)
    return tuple(map(fsum, terms))


def step(a,w,**options):
    cmd = a.decide(w.public,w.gaps,**options)
    r = w.step(cmd, a.last["tokens"])
    a.receive(r)
    return cmd,r


def starting_state(kind, seed=2170462, scene="switch"):
    """Locate the first eligible tick, then reconstruct its untouched prefix."""
    a,w = Individual217(stream=seed+10),World217(seed,scene)
    for i in range(768):
        step(a,w)
        x = a.trace217["offer"]
        if x and x["kind"] == kind:
            break
    else:
        raise AssertionError("development world has no such opportunity")
    a,w = Individual217(stream=seed+10),World217(seed,scene)
    for _ in range(i):
        step(a,w)
    return encode_state((a,w))


class TestBenefit217(TestCase):
    def test_effect_exact_two_assignments(self):
        self.assertEqual(HORIZON,12)
        for p in (.10,.14,.37,.5,.71,.90):
            for y0,y1,m0,m1 in ((.02,-.2,.1,-.1),(-.05,.08,-.1,-.3),(.1,.1,.11,.08)):
                yes = effect(True,p,y1,m1,m0)
                no = effect(False,p,y0,m1,m0)
                self.assertAlmostEqual(p*yes+(1-p)*no,y1-y0,places=13)
        for p in (0.,.099,.901,1.):
            with self.assertRaises(ValueError):
                effect(False,p,.1,0.,0.)

    def test_ledger_rejects_before_writing(self):
        b = Benefit217(2170461)
        def offer(t,**kwargs):
            return b.assign(t,("recall","example"),.4,.4,mode="adaptive217",**kwargs)
        before=encode_state(b)
        with self.assertRaises((ValueError, TypeError)):
            offer(1,intervention=3)
        self.assertEqual(before,encode_state(b), "invalid override consumed RNG")
        offer(1)
        before=encode_state(b)
        try:
            offer(2)
        except (ValueError,RuntimeError):
            self.assertEqual(before,encode_state(b))
        else:
            before=encode_state(b)
            with self.assertRaises((ValueError, RuntimeError)):
                b.receive(1,(.2,)*5)
            self.assertEqual(before,encode_state(b), "partial window mutation on invalid tick")

    def test_dense_windows_and_rejected_tick(self):
        b = Benefit217(2170462)
        rows, losses, finished = [],[],[]
        for n in range(1,3*HORIZON+1):
            row=b.assign(n,("recall",n%3),.3,.4,mode="adaptive217")
            rows.append(row)
            loss=(n%7)*.09
            losses.append(loss)
            end=b.receive(n,(loss,)*5)
            if n < HORIZON:
                self.assertIsNone(end)
                self.assertFalse(b.tables)
                continue
            start = n-HORIZON+1
            trial=rows[start-1]
            self.assertEqual((end["start"],end["stop"],end["count"]),(start,n,HORIZON))
            y=.3-fmean(losses[start-1:n])
            self.assertAlmostEqual(end["gamma"],score(trial,y),places=12)
            finished.append((trial,y))
            self.assertEqual(len(b.active),HORIZON-1)
            before=encode_state(b)
            with self.assertRaises((ValueError,RuntimeError)):
                b.receive(n,(.2,)*5)
            self.assertEqual(before,encode_state(b),"rejected tick changed latest credit")
        for k,stats in b.tables.items():
            valid=[(v,y) for v,y in finished if k==v["ctx"][:len(k)]]
            for got,want in zip(stats,discounted(valid),strict=True):
                self.assertAlmostEqual(got,want,places=12)
        self.assertEqual(b.complete,len(finished))
        self.assertEqual(b.offered,b.complete+len(b.active))

    def test_natural_online_ledger_without_branch_access(self):
        for seed,scene in ((2170462,"switch"),(2170464,"patch")):
            a=Individual217(stream=seed+10)
            w=World217(seed,scene)
            b=a.benefit
            stream=Random(0)
            stream.setstate(b.coins.getstate())
            starts={}
            labels=[]
            counts=Counter()
            overlap=0
            checks=deque(maxlen=32)
            reads=deque(maxlen=32)
            for n in range(1,769):
                before=dict(b.tables)
                initial=fmean(w.gaps)
                previous=a.queries215
                with patch.object(World217,"step",forbidden):
                    cmd=a.decide(w.public,w.gaps)
                    self.assertEqual(cmd,a.decide(w.public,w.gaps))
                trace=a.trace217
                x=trace["offer"]
                self.assertEqual(before,b.tables)
                checks.append(int(trace["started"]))
                reads.append(a.queries215-previous)
                self.assertLessEqual(sum(checks),4)
                self.assertLessEqual(sum(reads),10)
                self.assertEqual(reads[-1],int(bool(x and x["kind"]=="recall" and x["chosen"])))
                self.assertEqual(checks[-1],int(bool(x and x["kind"]=="cross" and x["chosen"])))
                if x:
                    self.assertNotIn(n,starts)
                    self.assertEqual(n,x["start"])
                    self.assertAlmostEqual(initial,x["initial"])
                    self.assertTrue(.1<=x["p"]<=.9)
                    self.assertEqual(x["chosen"],stream.random()<x["p"])
                    self.assertEqual((x["q"],x["m0"],x["m1"],x["mass"]),b.estimate(x["ctx"]))
                    self.assertGreaterEqual((x["p"]-x["p0"])*x["q"],-1.e-13)
                    starts[n]=x
                    counts[x["kind"],x["chosen"]]+=1
                    if trace["started"]:
                        self.assertIn(cmd,(1,2,3))
                        self.assertNotEqual(trace["origin"],trace["target"])
                self.assertEqual(stream.getstate(),b.coins.getstate())
                overlap=max(overlap,len(b.active))
                r=w.step(cmd,a.last["tokens"])
                labels.append(fmean(r.gaps))
                with patch.object(World217,"step",forbidden):
                    a.receive(r)
                due=starts.get(n-HORIZON+1)
                if due is None:
                    self.assertIsNone(b.last)
                    self.assertEqual(before,b.tables)
                else:
                    self.assertEqual({k:b.last[k] for k in due},due)
                    self.assertEqual(n,b.last["stop"])
                    y=due["initial"]-fmean(labels[-HORIZON:])
                    self.assertAlmostEqual(b.last["reward"],y,places=12)
                    self.assertAlmostEqual(b.last["gamma"],score(due,y),places=12)
            self.assertEqual(len(counts),4)
            self.assertGreater(overlap,1)
            self.assertLessEqual(overlap,HORIZON)
            self.assertEqual(len(starts),b.complete+len(b.active))
            self.assertEqual([v["start"] for v in b.active],[i for i in starts if i+HORIZON-1>w.t])

    def test_same_history_same_coin_and_twelve_real_receipts(self):
        for kind in ("cross","recall"):
            raw=starting_state(kind)
            paths={}
            for assignment in (None,False,True):
                a,w=decode_state(raw)
                self.assertEqual(raw,encode_state((a,w)))
                log=[]
                for j in range(HORIZON):
                    cmd,r=step(a,w,force217=assignment if j==0 else None)
                    if j==0:
                        offer=a.trace217["offer"]
                        stream=a.benefit.coins.getstate()
                    log.append((cmd,r))
                y=offer["initial"]-fmean(fmean(r.gaps) for _,r in log)
                self.assertAlmostEqual(a.benefit.last["reward"],y)
                self.assertEqual(a.benefit.last["start"],offer["start"])
                self.assertEqual(kind,offer["kind"])
                if assignment is not None:
                    self.assertIs(assignment,offer["chosen"])
                paths[assignment]=(offer,stream,log,encode_state((a,w)))
            natural=paths[None]
            self.assertEqual(natural,paths[natural[0]["chosen"]])
            for bit in (False,True):
                self.assertEqual(dict(natural[0],chosen=bit),paths[bit][0])
                self.assertEqual(natural[1],paths[bit][1])

    def test_empty_index_is_an_assigned_lookup(self):
        a,w=decode_state(starting_state("recall"))
        seen=[]
        def empty(site,serial):
            seen.append(serial)
            return ()
        n=w.t+1
        step(a,w,force217=True,lookup=empty)
        self.assertEqual(seen,[n])
        self.assertEqual(a.trace216["read"],1)
        self.assertFalse(a.refs)
        self.assertEqual(a.trace216["change"],0.)
        for _ in range(HORIZON-1):
            step(a,w)
        self.assertTrue(a.benefit.last["chosen"])
        self.assertEqual(a.benefit.last["start"],n)

    def test_rejected_intervention_is_state_neutral(self):
        a,w=Individual217(stream=2170460),World217(2170460,"clean")
        before=encode_state(a)
        for bit in (True,False,3):
            with self.assertRaises((ValueError,TypeError)):
                a.decide(w.public,w.gaps,force217=bit)
            self.assertEqual(before,encode_state(a),"ineligible branch changed history")

    def test_consumed_once_or_censored(self):
        a,w=decode_state(starting_state("cross"))
        n=w.t+1
        cmd=a.decide(w.public,w.gaps,force217=True)
        before=encode_state(a)
        self.assertEqual(cmd,a.decide(w.public,w.gaps))
        self.assertEqual(before,encode_state(a))
        r=w.step(cmd,a.last["tokens"])
        for action in (a.enter,a.freeze,lambda:a.receive(replace(r,serial=n+1))):
            with self.assertRaises((RuntimeError,ValueError)):
                action()
            self.assertEqual(before,encode_state(a))
        a.receive(r)
        midpoint=encode_state(a)
        with self.assertRaises(ValueError):
            a.receive(r)
        self.assertEqual(midpoint,encode_state(a))
        b=a.benefit
        self.assertGreater(len(b.active),0)
        before_random=b.coins.getstate()
        before_budget=tuple(b.cross_ticks)
        a.enter()
        self.assertFalse(a.benefit.active or a.benefit.tables)
        self.assertEqual(a.benefit.coins.getstate(),before_random)
        self.assertEqual(tuple(a.benefit.cross_ticks),before_budget)
        self.assertIsNone(a._commit217)
        a=decode_state(midpoint)
        b=a.benefit
        unfinished=len(b.active)
        known=dict(b.tables)
        a.freeze()
        self.assertEqual(unfinished,b.cancelled)
        self.assertIsNone(a._commit217)
        for _ in range(HORIZON+2):
            step(a,w)
        self.assertFalse(b.active)
        self.assertIsNone(b.last)
        self.assertEqual(known,b.tables)
        self.assertEqual(before_random,b.coins.getstate())

    def test_abandoned_crosscheck_keeps_its_original_assignment(self):
        a,w=decode_state(starting_state("cross"))
        start=w.t+1
        old=(a.checked217,a.cancelled217)
        command=a.decide(w.public,w.gaps,force217=True)
        x=a.trace217["offer"]
        self.assertIn(command,(1,2,3))
        # After the decision, the evaluator makes every alternative unavailable.
        # Feed the agent only the ordinary public receipts from this world.
        for s in w.rooms:
            if s!=w.site:
                w.cool[s]=w.t+HORIZON+1
        outcomes=[w.step(command,a.last["tokens"])]
        a.receive(outcomes[-1])
        for _ in range(HORIZON-1):
            outcomes.append(step(a,w)[1])
        self.assertEqual(a.checked217,old[0])
        self.assertGreater(a.cancelled217,old[1])
        label=a.benefit.last
        self.assertEqual((label["kind"],label["start"],label["chosen"]),("cross",start,True))
        y=x["initial"]-fmean(fmean(r.gaps) for r in outcomes)
        self.assertAlmostEqual(label["gamma"],score(x,y),places=12)

    def test_feedback_off_and_fixed_coin_controls(self):
        for mode in ("adaptive217","prior217","coin217"):
            b=Benefit217(2170467)
            probabilities=[]
            # Here the synthetic outcome is better after a request. Every
            # assignment completes before another assignment is offered.
            for n in range(1,24*HORIZON+1):
                if (n-1)%HORIZON==0:
                    x=b.assign(n,("recall","exercise"),.5,.35,mode=mode)
                    probabilities.append(x["p"])
                b.receive(n,((.31 if x["chosen"] else .59),)*5)
            self.assertGreater(b.complete,0)
            self.assertTrue(b.tables)
            if mode=="adaptive217":
                self.assertGreater(max(probabilities),.35)
            elif mode=="prior217":
                self.assertEqual(set(probabilities),{.35})
            else:
                self.assertEqual(set(probabilities),{.5})

    def test_bad_gap_cannot_invalidate_an_inflight_label(self):
        b=Benefit217(2170468)
        b.assign(1,("recall","example"),.4,.5,mode="adaptive217")
        before=encode_state(b)
        for invalid in ((.2,)*4,(.2,)*4+(float('nan'),),(.9,)*4+(-.1,),(.9,)*4+(True,)):
            with self.assertRaises((TypeError,ValueError)):
                b.receive(1,invalid)
            self.assertEqual(before,encode_state(b))
        b.receive(1,(.1,)*5)
        self.assertEqual(b.active[0]["count"],1)
