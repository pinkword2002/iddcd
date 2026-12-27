"""离线回归和反例。全部使用标准库。"""
from __future__ import annotations
import csv
import io
import json
import random
import unittest
from copy import deepcopy
from dataclasses import replace
from itertools import product
from math import floor, isclose
from statistics import fmean

import analyze131 as a
import bench131 as b
import ident131 as h
import plan131 as p
import simulate131 as s
from drive131 import (Law, MIXED, SINGLE, NEEDS, REALIZATION, TRANSCENDENCE, generate)
from kernel131 import (CAP, PRICE, POLICIES, ROUTES, Frame, Kernel, Ledger, Receipt, Trace, Plan,
                       EMPTY, LOST, UNKNOWN)
from world131 import (World, Tape, checkpoint, resume, play, demo, HORIZON, SPAN)
from page131 import BASE, page
from reliability131 import audit_public

F = Frame(0,(0,1,2),(0,1,2,3,4),(0.,)*5,(1.,)*5,True)


def independent(seq,rates,weights):
    """直接按未受保护的超额扣损，相同补足权重可用于任意多成分。"""
    state=[0.]*len(rates)
    for x in seq:
        m=sum(state)
        if x<m:
            excess=(m-x)/m
            state=[v-v*(1-r)*excess for v,r in zip(state,rates)]
        else:
            state=[v+(x-m)*z for v,z in zip(state,weights)]
    return sum(state)


class Model(unittest.TestCase):
    def test_definitions(self):
        self.assertEqual(NEEDS,("生理","安全","认可","尊重","满足他人"))
        self.assertEqual(REALIZATION,"相互关联的需要通过彼此作用同时得到满足。")
        self.assertEqual(TRANSCENDENCE,"获得自身原本不具备的能力。")

    def test_gate(self):
        for d,x in product((0.,.125,.5,1.),repeat=2):
            g=generate([d],[x])[0]
            self.assertEqual(g>0,d>0 and x>0)
        self.assertGreater(sum(MIXED.advance((.1,.1),0)),0)
        for args in (([],[]),([0],[]),([float("nan")],[1]),([-1],[0])):
            self.assertRaises(ValueError,generate,*args)

    def test_mass(self):
        state=(0.,0.)
        for y in (4.,)*5+(0.,)*12:
            old=sum(state)
            state=MIXED.advance(state,y)
            self.assertLessEqual(sum(state),3+1.e-10)
            self.assertGreaterEqual(min(state),0.)
            self.assertLessEqual(sum(state)-old,.80000000001)
        self.assertRaises(ValueError,Law,.9,.2)
        self.assertRaises(ValueError,MIXED.advance,(2,2),0)

    def test_previous(self):
        for c,n,extra,want in ((.70,0,(),-.036),(.70,3,(),.019951599088),
                                (.75,3,(),.036455927088),(.75,3,(0.,.75),.036455927088*.72)):
            tail=(c,)+extra+(0.,)*n
            self.assertAlmostEqual(MIXED.level((.75,0,0,0)+tail)-
                                   MIXED.level((0,0,0,.75)+tail),want,12)

    def test_balanced(self):
        for key,length in zip(h.LABELS,(10,14,16)):
            left,right=h.histories(key)
            self.assertEqual(len(left),length)
            self.assertEqual(sorted(left),sorted(right))
        self.assertEqual(p.STEP_MS*24,p.REST_MS)

    def test_identify(self):
        for f,slow,w in product((.37,.58,.65),(.70,.86,.95),(.21,.5,.73)):
            law=Law(f,slow,w)
            fit=h.identify([.3*x for x in h.moments(law)],.26,True)
            self.assertEqual(fit["status"],"ok")
            for k,expected in (("fast",f),("slow",slow),("share",w)):
                self.assertAlmostEqual(fit[k],expected,10)

    def test_no_identification(self):
        self.assertEqual(h.recover([1,.5,.24])[1],"negative_variance")
        self.assertEqual(h.recover([1,.5,.25])[1],"collapsed")
        self.assertEqual(h.recover([1,.5,.6])[1],"outside")
        self.assertEqual(h.identify([0.]*5,.1)["status"],"no_anchor")
        self.assertEqual(h.from_curve([1.]*12,.5)["status"],"outside_rise_branch")

    def test_curve_multirate(self):
        rng=random.Random(987)
        cases=0
        for n in range(1,7):
            for _ in range(30):
                rates=[rng.uniform(.1,.96) for _ in range(n)]
                weights=[rng.random() for _ in rates]
                weights=[z/sum(weights) for z in weights]
                z=[.27*sum(w*r**k for w,r in zip(weights,rates)) for k in range(12)]
                actual=h.from_curve(z,.2376)
                if actual["status"]!="ok":
                    continue
                cases+=1
                for name,want in zip(h.LABELS,actual["allocation_contrasts"]):
                    first,last=[independent(seq,rates,weights) for seq in h.histories(name)]
                    self.assertAlmostEqual(.36*(first-last),want,12)
        self.assertGreater(cases,155)

    def test_competing_models(self):
        for t in range(16):
            seq=(.75,)+(0,)*t
            self.assertAlmostEqual(MIXED.level(seq),
                fmean(Law(v,v).level(seq) for v in (.58,.86)),12)
        self.assertLess(h.predict(model="population")[1],0)
        self.assertGreater(h.predict()[1],0)
        self.assertAlmostEqual(h.predict(model="recent")[-1],0.,12)
        for x,y in zip(h.predict(),h.predict(model="direct")):
            self.assertAlmostEqual(x,y,12)
        self.assertLess(h.predict(Law(.62,.78))[1],0)

    def test_readout_vs_act(self):
        pairs=b.bridge()
        for key,sign in zip(h.LABELS,h.DIRECTION):
            self.assertGreater(sign*pairs[key]["delta_readout"],0)
            self.assertEqual(pairs[key]["delta_action"],0)


class Runtime(unittest.TestCase):
    def test_intervention_and_delay(self):
        # 屏蔽所有未来事件。相同观测、不同真实配方不能提前改变动作。
        x,y=Tape(15,"changed",16),Tape(15,"changed",16)
        x.books=((0,)*9,)*2
        y.books=((1,)*9,)*2
        x.rows=y.rows=[replace(row,demand=(0.,)*5,cues=(1.,)*5,lost=False,delay=1)
                        for row in x.rows]
        def branch(t):
            obj=Kernel()
            obj.u.deficit=[.95,.91,0.,0.,0.]
            return list(play(obj,World(t),3))
        left,right=branch(x),branch(y)
        self.assertEqual(left[:2],right[:2])
        self.assertEqual([left[2]["goal"],right[2]["goal"]],[1,0])

    def test_delayed_binding(self):
        agent=Kernel()
        motor,_=agent.step(F)
        ticket=motor.ticket
        code=agent.active.code
        agent.step(replace(F,tick=1,legend=(3,0,1,2,4)))
        original=agent.snapshot()
        pair=(Receipt(ticket,0),Receipt(ticket,1))
        self.assertRaises(ValueError,agent.step,replace(F,tick=2,receipts=pair))
        self.assertEqual(agent.snapshot(),original)
        msg=(Receipt(ticket,0),)*2
        _,state=agent.step(replace(F,tick=2,receipts=msg))
        self.assertEqual(len(state["events"]),1)
        self.assertEqual(agent.u.book[code].output,3)
        self.assertEqual(agent.u.deficit[3],0)
        self.assertGreater(agent.u.deficit[0],0)
        agent.step(replace(F,tick=3,receipts=msg))
        self.assertEqual(agent.ignored,3)
        agent.audit()

    def test_stale(self):
        x=Trace()
        for t,v in ((3,1),(2,0),(5,LOST),(3,EMPTY)):
            x.observe(t,v)
        self.assertEqual(x.output,1)
        self.assertEqual(x.streak,1)

    def test_retention_across_blanks(self):
        agent=Kernel()
        agent.u.deficit=[0.]*5
        idle=replace(F,cues=(0.,)*5)
        agent.u.book[0]=Trace(2,1,0,1)
        for i in range(40):
            motor,_=agent.step(replace(idle,tick=i))
            self.assertIsNone(motor)
        self.assertEqual(agent.u.known(2),0)
        self.assertEqual(agent.ledger.spent,0)
        self.assertEqual(agent.u.goal,EMPTY)

    def test_routes(self):
        agent=Kernel(seed=131)
        world=World(Tape(61,"changed",HORIZON))
        list(play(agent,world,HORIZON))
        self.assertTrue(all(agent.routes[k] for k in ROUTES))
        self.assertTrue(agent.u.switches>0)
        self.assertLessEqual(len(agent.c.workspace),2)
        agent.audit()

    def test_real_bypass(self):
        agent=Kernel(mode="manual")
        def fail(*args):
            raise AssertionError("P must be bypassed")
        agent.p.motor=agent.p.outcome=fail
        list(play(agent,World(Tape(19,"stress",160)),160))
        self.assertEqual({k for k,v in agent.routes.items() if v},{"I3","O2"})

    def test_conservation(self):
        for mode in POLICIES:
            agent=Kernel(mode=mode)
            for row in play(agent,World(Tape(1,"stress",128)),128):
                agent.audit()
                led=agent.ledger
                self.assertEqual(led.free+led.spent+led.reserved,CAP+led.restored)
                self.assertTrue(len(agent.pending)<=6)
                self.assertLessEqual(row["deficit"],1)
        ledger=Ledger(free=1)
        self.assertRaises(ValueError,ledger.start)
        self.assertRaises(ValueError,ledger.finish)

    def test_checkpoints(self):
        for t in (1,2,3,38,127,256,317):
            _,obj=demo(t,52,"stress")
            _,final=demo(17,0,saved=json.loads(json.dumps(obj)))
            self.assertEqual(final,demo(t+17,52,"stress")[1])
        corrupt=deepcopy(obj)
        corrupt["agent"]["ledger"]["spent"]+=PRICE
        self.assertRaises(ValueError,resume,corrupt,1)

    def test_no_learning(self):
        info,obj=demo(240,18,mode="no_memory")
        self.assertTrue(info["window"]["observed"]>0)
        self.assertTrue(all(z["output"]==UNKNOWN for z in obj["agent"]["u"]["book"]))

    def test_anticipate_is_not_prepayment(self):
        # 上一配方指向生理，尚未返回。只有先前证据足够时才应改选。
        def opportunity(mode, streak):
            agent=Kernel(mode=mode)
            agent.u.deficit=[.95,.80,0.,0.,0.]
            agent.pending[4]=Plan(4,0,0,True,list(range(5)))
            agent.u.book[0]=Trace(0,streak,3,3)
            _,r=agent.step(F)
            self.assertEqual(agent.u.deficit,[.95,.80,0.,0.,0.])
            self.assertEqual(len(agent.pending),1)
            return r["goal"]
        self.assertEqual(opportunity("full",2),0)
        self.assertEqual(opportunity("anticipate",1),0)
        self.assertEqual(opportunity("anticipate",2),1)

    def test_equal_opportunities(self):
        out=b.fixed_opportunities(2)
        for conditions in out["comparison"].values():
            for k in ("fixed_greedy","fixed_anticipate"):
                self.assertEqual(conditions[k]["motors"],conditions["full"]["motors"])

    def test_prefix(self):
        agent,world=Kernel(),World(Tape(2,"changed",132))
        list(play(agent,world,120))
        snap=checkpoint(agent,world)
        a1,w1=resume(snap,12)
        a2,w2=resume(snap,12)
        w2.tape.rows[131]=replace(w2.tape.rows[131],demand=(0.,)*5)
        self.assertEqual(list(play(a1,w1,11)),list(play(a2,w2,11)))
        self.assertEqual(a1.snapshot(),a2.snapshot())

    def test_invalid_frame(self):
        agent=Kernel()
        for frame in (replace(F,tick=-1),replace(F,tick=1),replace(F,layout=(2,2,1)),
                      replace(F,cues=(1,2,3)),replace(F,receipts=(Receipt(-2,2),))):
            self.assertRaises(ValueError,agent.step,frame)
        self.assertEqual(agent.clock,0)


class Experiment(unittest.TestCase):
    def test_balance(self):
        for role,count in zip(p.ROLES,(96,68,96,96)):
            schedule=p.plan(role,42)
            self.assertEqual(schedule,p.plan(role,42))
            self.assertNotEqual(schedule,p.plan(role,43))
            self.assertEqual(len(schedule),count)
            if role=="measure":
                for key,hint,level in product(p.PROBES,("on","off"),("25","75")):
                    cell=[r for r in schedule if r["probe"]==key and r["hint"]==hint
                          and r["series"].startswith(level)]
                    self.assertEqual(len(set((r["sign"],r["icon"]) for r in cell)),4)
            else:
                for block in range(1,p.BLOCKS[role]+1):
                    subs=[r for r in schedule if r["block"]==str(block)]
                    for r in subs:
                        self.assertEqual(len([v for v in subs if v["series"]==r["series"]
                            and v["probe"]==r["probe"] and v["sign"]!=r["sign"]
                            and v["card"]==r["card"] and v["icon"]==r["icon"]]),1)

    def test_plan_and_inputs(self):
        rows=list(s.synth("measure",1,1))
        f=io.StringIO()
        p.write_csv(f,rows)
        f.seek(0)
        self.assertEqual(rows,list(p.read_csv(f)))
        self.assertRaises(ValueError,p.group_records,rows+rows[:1])
        self.assertRaises(ValueError,p.group_records,rows[:-1])
        self.assertRaises(ValueError,p.group_records,rows+list(s.synth("calibrate",1,1)))
        for k,v in (("sign","0"),("source","candidate"),("pid","-1"),("index","0")):
            modified=deepcopy(rows)
            modified[0][k]=v
            self.assertRaises(ValueError,p.group_records,modified)

    def test_outcome_filters(self):
        sample=next(s.synth("allocation",7,1))
        self.assertIsNotNone(p.readout(sample))
        for k,v in (("rt_ms","90"),("rt_ms","7010"),("hidden","1"),("jitter_ms","51")):
            self.assertIsNone(p.readout(dict(sample,**{k:v})))
        self.assertRaises(ValueError,p.readout,dict(sample,value="101"))
        self.assertRaises(ValueError,p.readout,dict(sample,value="NaN"))

    def test_no_dropping(self):
        records=list(s.synth("allocation",1,2,missing=1.))
        result=a.analyze(records)
        self.assertEqual(result["allocation"]["qc"]["complete"],0)
        self.assertFalse(result["allocation"]["joint_direction"])
        self.assertFalse(result["checks"]["direct_sequence_compatible"])
        bounds=result["allocation"]["allocation"]["late4"]["signed_missing_bounds"]
        self.assertEqual(bounds,[[-1.,1.],[-2.,2.]])

    def test_bias_cancels(self):
        cells={}
        for k,c,o,r in a.WEIGHTS:
            cells[k,c,o,r]=.4+.16*(o=="spaced")+.09*r+.03*(c=="live")
        for group in a._contrasts(cells):
            for v in group:
                self.assertAlmostEqual(v,0,14)

    def test_gate_logic(self):
        crit=a.critical(100,.95)
        self.assertAlmostEqual(crit,1.66039,4)
        ok=[(.02,.001)]*3
        zero=[(0.,.001)]*3
        self.assertTrue(a.decision(ok,ok,zero,2.5,crit)[-1])
        self.assertFalse(a.decision(ok,zero,ok,2.5,crit)[-1])
        self.assertFalse(a.decision(ok,ok,[(0.,.01)]*3,2.5,crit)[-1])

    def test_end_to_end_positive(self):
        # 无噪声操控的程序阳性对照。用跨人平衡舍入，不是实验结果。
        def fixture():
            yield from s.synth("measure",1,96)
            for role,start in (("calibrate",500),("allocation",1000)):
                for pid in range(start,start+120):
                    for row in p.plan(role,pid):
                        active=row["card"]=="live"
                        mag=s.latent(row["series"],"two",True)*active
                        y=.5+int(row["sign"])*(-.12+.36*mag)
                        v=floor(y*100+(pid-start+.5)/120)
                        row.update(value=str(v),rt_ms="850",hidden="0",jitter_ms="0",source="synthetic")
                        yield row
        result=a.analyze(fixture(),draws=128)
        self.assertTrue(result["allocation"]["joint_direction"])
        self.assertTrue(result["calibrate"]["curve_ready"])
        self.assertTrue(result["calibrate"]["two_rate_ready"])
        self.assertTrue(result["checks"]["direct_sequence_compatible"])
        self.assertTrue(result["checks"]["conditional_two_rate_compatible"])
        self.assertFalse(result["checks"]["candidate_source"])

    def test_shared_artifact(self):
        x=s.power_point(1,960,.12,draws=128,cases=s.CASES)
        self.assertEqual(x["two"],x["direct"])
        self.assertGreater(x["shared_artifact"]["unadjusted"],.80)
        self.assertEqual(x["shared_artifact"]["joint"],0)
        self.assertEqual(x["population"]["joint"],0)

    def test_no_private_rows(self):
        data=audit_public(json.loads((BASE/"reliability.json").read_text(encoding="utf-8")))
        self.assertEqual(sum(x["n"] for x in data["tables"].values()),129)
        self.assertNotIn("nsub",str(data))

    def test_page(self):
        stored=(BASE/"task131.html").read_text(encoding="utf-8")
        self.assertEqual(stored,page())
        self.assertIn('"source":"rehearsal"',stored)
        self.assertNotIn("fetch(",stored)
        self.assertIn('"source":"candidate"',page("measure",810,True))
        self.assertRaises(ValueError,page,None,810,True)


def run_tests():
    import sys
    suite=unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    report=unittest.TextTestRunner(verbosity=1).run(suite)
    if not report.wasSuccessful():
        raise ValueError("verification failed")
    return report.testsRun


if __name__=="__main__":
    run_tests()
