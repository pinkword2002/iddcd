"""Independent, policy-blind tests of the 219 evaluation protocol."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace
import json
from unittest import TestCase, skipUnless
from unittest.mock import patch

import audit219 as audit
from audit217 import denial
from mind218 import Individual218
from prev212 import Habitat212, SITES212


class Fixture218(Individual218):
    """Exercise all forecast checks without seeing an Alpha 219 controller."""
    @property
    def _choice219(self):
        v = self._choice218
        if v is None:
            return None
        return dict(start=v["start"],gain=v["net"],p=v["p"],
                    p_change=float(v["ordinary"]!=v["target"]),chosen=v["chosen"])


class Audit219(TestCase):
    def setUp(self):
        self.seed = 2195801
        self.world = Habitat212(self.seed,"pristine")

    def test_controlled_marginals(self):
        audit.check_sources()
        for seed in range(2195800,2195808):
            w = Habitat212(seed,"pristine")
            lines = [audit.calendar(seed,c,w.law) for c in audit.CASES]
            self.assertEqual([x.pressure for x in lines[0]],[x.pressure for x in lines[1]])
            self.assertEqual([len(x.blocked) for x in lines[0]],
                             [len(x.blocked) for x in lines[1]])
            for i,line in enumerate(lines):
                self.assertEqual(len(line),1584)
                self.assertFalse(any(x!=audit.Shock() for x in line[:192]+line[-192:]))
                roles = []
                for t in range(192,1392,48):
                    seq = line[t:t+48]
                    u = seq[0].pressure
                    roles.append(u)
                    self.assertEqual([x.pressure for x in seq],[u]*18+[None]*30)
                    self.assertEqual([len(x.blocked) for x in seq],[20]*6+[10]*24+[0]*18)
                    for s in SITES212:
                        self.assertEqual(sum(s in x.blocked for x in seq),18)
                        if w.law[s][0]==u:
                            self.assertEqual(sum(s in x.blocked for x in seq[6:18]),
                                             12 if i==0 else 0)
                self.assertEqual(Counter(roles),Counter({j:5 for j in range(5)}))

    def test_visible_history_and_exogenous_shocks(self):
        w,v = self.world,deepcopy(self.world)
        key = 4+w.law[w.site][1]
        old = w.public
        a = audit.settle(w,key,0,audit.Shock())[0]
        b = audit.settle(v,key,0,audit.Shock(audit.ALL))[0]
        self.assertTrue(old.ready)
        self.assertTrue(any(a.intake))
        self.assertFalse(any(b.intake))
        self.assertEqual(a.expense,b.expense)
        self.assertEqual(w.draw,v.draw)
        # No pressure pulse may alter future base-rate draws, even at t=127.
        for _ in range(260):
            audit.settle(w,0,13,audit.Shock(pressure=0))
            audit.settle(v,0,13,audit.Shock())
            self.assertEqual((w.draw,w.rates),(v.draw,v.rates))

    def test_selection_and_tied_priority(self):
        slots = [audit.block_slot(i) for i in range(audit.STEPS)]
        self.assertEqual(slots[192:240],[0]*12+[None]*36)
        self.assertEqual(slots[240:288],[None]*12+[1]*18+[None]*18)
        self.assertEqual(slots[1392:],[None]*192)
        self.assertEqual(audit.priorities([.5]*5),(0,4))
        self.assertEqual(audit.priorities([.1,.8,.8,.2,.2]),(1,0))

    def test_independent_forecasts_are_fixed_before_intervention(self):
        a = Fixture218(714,stream=audit.stream(self.seed))
        w = self.world
        book = audit.Ledger("adaptive219",self.seed)
        cal = audit.calendar(self.seed,"aligned",w.law)
        with audit.record_calls() as calls:
            for t,h in enumerate(cal[:-12]):
                pre = audit.clone(a,w,book) if book.miss is not None else None
                x = book.tick(a,w,h,calls)
                if not x.offer:
                    continue
                other = audit.clone(*pre)
                row,path = audit.probes(pre,self.seed,"aligned",cal[t:t+12],calls,x)
                self.assertEqual([x]+[book.tick(a,w,y,calls) for y in cal[t+1:t+12]],path)
                self.assertEqual(row["G"],[x-y for x,y in
                                 zip(row["skip"]["D"],row["launch"]["D"],strict=True)])
                for arm in ("skip","launch"):
                    self.assertEqual(row[arm]["cmd"][6]*2,
                                     "".join(v[0] for v in row[arm]["tail"]))
                forged = replace(x,offer=(.05,)+x.offer[1:])
                with self.assertRaisesRegex(AssertionError,"nonidentical offer"):
                    audit.probes(other,self.seed,"aligned",cal[t:t+12],calls,forged)
                return
        self.fail("no assignment after synthetic outages")

    def test_full_sham_path_and_replay(self):
        def fixture(arm,s):
            return Fixture218(714,stream=audit.stream(s))
        with patch.object(audit,"make",fixture):
            row,batch = audit.trial(self.seed,"aligned","adaptive219")
        # The sham forecast can never affect the actual choice stream.
        truth,_ = audit.trial(self.seed,"aligned","adaptive218")
        self.assertEqual((row["cmd"],row["D"],row["Q"]),
                         (truth["cmd"],truth["D"],truth["Q"]))
        self.assertGreater(len(batch),0)
        self.assertEqual(len(batch),len({audit.block_slot(x["tick"]-1) for x in batch}))

    def test_foreknowledge_guard(self):
        a = Fixture218(714,stream=audit.stream(self.seed))
        v = self.world
        o,d = v.public,v.gaps
        with patch.object(Habitat212,"__getattribute__",denial):
            cmd = a.decide(o,d)
        r = v.step(cmd,a.last["tokens"])
        with patch.object(Habitat212,"__getattribute__",denial):
            a.receive(r)
        self.assertEqual(a.t,1)

    def test_strict_losses_and_regret(self):
        sample = dict(p=.25,p_change=.25,gain=.01,seed=1,tick=2,case="aligned",chosen=True,
                      launch=dict(cmd="123456123456",U=.8,hit=7,T=2),
                      skip=dict(cmd="111111111111",U=.75,hit=7,T=5),
                      G=[.02,-.02,.04])
        nominal = dict(sample, G=[-.01,-.01,.04])
        result = audit.describe([sample,nominal])
        self.assertEqual((result["earlier_loss"],result["strong"],result["conflict"]),(0,1,1))
        self.assertAlmostEqual(result["mean_bound"],.02*.04/.06)
        self.assertAlmostEqual(result["mean_worst"],.04*.75)
        self.assertAlmostEqual(result["brier"],.75**2)
        for x,y in [(1.,-2.),(-2.,1.),(.03,-.02),(-.6,.7)]:
            bound = audit.gain_floor(x,y)
            p = max(x,y)/(abs(x)+abs(y))
            self.assertAlmostEqual(max((1-p)*max(x,y),-p*min(x,y)),bound)
            for j in range(101):
                q = j/100
                self.assertGreaterEqual(max((1-q)*max(x,y),-q*min(x,y))+1e-15,bound)
        self.assertEqual(audit.gain_floor(.3,.2),0.)
        self.assertEqual(audit.describe([]),{"n":0})

    def test_paired_sampling_unit(self):
        seeds = tuple(range(2195800,2195804))
        sample = [dict(seed=s,case=c,arm=m,D=.5 if m=="adaptive219" else .6,
                       S=0.,Q=.1,L=13) for s in seeds for c in audit.CASES for m in audit.ARMS]
        with patch.object(audit,"SEEDS",seeds),patch.object(audit,"REPS",2000):
            result = audit.paired(sample)
            self.assertEqual(len(result),24)
            for x in result:
                self.assertEqual(x["lo"],x["hi"])
                self.assertEqual(x["passed"],x["measure"]!="Q")
            with self.assertRaisesRegex(AssertionError,"incomplete"):
                audit.paired(sample[:-1])

    @skipUnless((audit.HERE/"audit219.json").is_file(),"independent archive not yet generated")
    def test_saved_archive(self):
        data = json.loads((audit.HERE/"audit219.json").read_text(encoding="utf-8"))
        self.assertEqual(data["plan"],audit.PLAN)
        audit.validate(data["trajectories"],data["forks"])
        self.assertEqual(data["results"]["main_steps"],1622016)
        self.assertEqual(data["results"]["probe_steps"],48*len(data["forks"]))
        self.assertEqual(audit.describe(data["forks"]),data["results"]["probes"]["all"]["all"])
        self.assertEqual(len(data["results"]["estimates"]),24)
