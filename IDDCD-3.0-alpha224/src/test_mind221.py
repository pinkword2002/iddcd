"""Alpha 221 evidence, operation boundaries, causal and antagonistic cases."""
from base64 import b64encode
from collections import Counter
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch
import zlib

from audit217 import ARCS
from belief221 import Field221,TTL,copy_link,proximity,survival
from bench221 import trajectory
from kernel221 import Individual221
from mind220 import Individual220
from observer221 import predict
from physical221 import reconstruct,replay,decode
from prev212 import SITES212,LABELS179
from scenarios221 import CASES,MIXED,FACTOR,advance,enter,setup,signature
from state215 import encode_state
from transfer220 import interventions,intervention_hash
from world221 import World221

A,B,C,D,E,F=SITES212[:6]


def book():
    return {s:(j,.48,2,1) for s,j in zip((A,B,C,D,E,F),(1,0,0,1,1,2))}


def episode(alerted=True):
    f=Field221()
    if alerted:
        f.misses={B:(5,0),D:(7,1)}
    store=book()
    f.observe(8,A,0,1,store,"adaptive221")
    return f,store


class Evidence(TestCase):
    def test_proximity_is_local(self):
        self.assertEqual(proximity({},A,A),1.)
        self.assertEqual(proximity({},A,B),0.)
        self.assertEqual(proximity({A:(None,B)},A,B),.68)
        self.assertEqual(proximity({A:(B,),B:(A,)},A,B),1.)
        self.assertEqual(proximity({A:(C,),B:(C,)},A,B),.42)
        self.assertEqual(proximity({A:(None,),B:(None,)},A,B),0.)

    def test_agreement_proxy_has_limits(self):
        f,_=episode()
        for far,close,wanted in ((100,0,.06),(0,100,.78)):
            f.buckets=[(100,far),(100,close)]
            self.assertEqual(f.dependence(),wanted)
        self.assertAlmostEqual(copy_link(.5,1.,1,(.2,))[0],.6)
        self.assertAlmostEqual(copy_link(.5,1.,0,(.2,))[0],.1)
        self.assertEqual(copy_link(.7,0.,1,(.2,)),(.2,))

    def test_duplicate_receipt_is_rejected_and_repeat_is_one_source(self):
        f,store=episode(False)
        snap=encode_state(f)
        with self.assertRaises(ValueError):
            f.observe(8,A,0,1,store,"adaptive221")
        self.assertEqual(encode_state(f),snap)
        for t in (16,25,34):
            f.observe(t,A,1,1,store,"adaptive221")
        ep=f.occasion
        self.assertEqual(len(ep.signals),1)
        self.assertEqual((f.repeated,ep.repeats,ep.followups),(3,3,3))
        self.assertEqual(f.buckets,[(0.,0.),(0.,0.)])
        self.assertFalse(f.eligible(34,"adaptive221"))
        store[B]=(1,.4,34,1)
        f.observe(35,B,0,1,store,"adaptive221")
        self.assertTrue(ep.corroborated())
        self.assertTrue(f.eligible(35,"adaptive221"))
        self.assertFalse(f.eligible(35,"context221"))
        self.assertEqual(f.separate,1)
        self.assertEqual(f.confirmed,1)
        store[B]=(0,.4,43,1)
        f.observe(44,B,1,0,store,"adaptive221")
        self.assertFalse(ep.corroborated())

    def test_cause_not_evidence(self):
        f=Field221()
        d=(.2,)*5
        for k,s in enumerate((A,B),1):
            r=SimpleNamespace(gaps=(.23,)*5,expense=(0.,)*5,intake=(0.,)*5,
                             action=5,site=s)
            f.step(k,d,r,1,book(),True,"adaptive221")
        self.assertTrue(f.cue(3,0,1))
        self.assertIsNone(f.occasion)
        self.assertEqual(f.observed,0)

    def test_survival_and_posterior(self):
        f,store=episode()
        ep=f.occasion
        self.assertAlmostEqual(sum(ep.ahead(8)),1.)
        self.assertAlmostEqual(survival(32,32),.5)
        self.assertLess(sum(ep.ahead(30)),sum(ep.ahead(9)))
        with self.assertRaises(ValueError):
            ep.ahead(7)
        with self.assertRaises(ValueError):
            ep.add(11,F,2)
        with self.assertRaises(ValueError):
            ep.add(8,A,1)
        mass=[]
        for t,j in ((17,1),(26,1),(35,0),(44,0)):
            live=sum(ep.ahead(t))
            match=(ep.signals[A][1]==j)
            given_live=.982 if match else .018
            given_done=.024 if j else .976
            expected=live*given_live/(live*given_live+(1.-live)*given_done)
            store[A]=(j,.45,t-1,1)
            f.observe(t,A,1 if t<=35 else 0,j,store,"adaptive221")
            mass.append(sum(ep.active))
            self.assertAlmostEqual(mass[-1],expected,places=12)
            self.assertAlmostEqual(sum(ep.active)+sum(ep.done),1.)
            self.assertAlmostEqual(sum(ep.duration()),1.)
            self.assertAlmostEqual(sum(ep.spread()),1.)
        self.assertLess(mass[2],mass[1])
        self.assertEqual(ep.members[A],(0.,)*4)
        self.assertFalse(f.eligible(ep.begin+TTL,"adaptive221"))
        f.finish("adaptive221")
        self.assertIsNone(f.occasion)
        self.assertAlmostEqual(sum(f.fits[1]),1.)
        self.assertNotEqual(f.prior(True,"adaptive221"),f.prior(True,"nolearn221"))

    def test_displacement_and_empty_priors(self):
        f,store=episode()
        p=f.prior(True,"adaptive221")
        store[D]=(2,.45,14,1)
        f.observe(15,D,1,2,store,"adaptive221")
        self.assertEqual(f.occasion.pair,(1,2))
        self.assertEqual((f.outside,f.displaced),(1,1))
        self.assertEqual(p,f.prior(True,"adaptive221"))
        store[E]=(2,.48,18,1)
        f.observe(19,E,1,2,store,"nolearn221")
        f.finish("nolearn221")
        self.assertEqual(p,f.prior(True,"adaptive221"))

    def test_bounded_stream(self):
        a=Individual221()
        f,store=episode()
        a.field221=f
        a.wm.service=store
        ep=f.occasion
        for t in (8,9,20,84,123,124):
            a.t=t
            for arm in ("adaptive221","independent221","fixedscope221","fixedtime221","nolearn221"):
                a.arm=arm
                lens=a.planning_view()
                predictions=predict(f,arm,t,2,store)
                self.assertEqual(set(lens),set(predictions))
                for s,(actual,_,p,_,_) in lens.items():
                    self.assertEqual(actual,store[s][0])
                    self.assertAlmostEqual(p,predictions[s])
                    self.assertTrue(0.<=p<=1.)
        self.assertEqual(a.planning_view(),{})
        self.assertEqual(store,book())

    def test_one_role_view_is_revocable_on_exception(self):
        a=Individual221()
        a.field221,a.wm.service=episode()
        a.t=9
        real=a.wm.service
        def fail(self_,*args):
            self.assertIsNot(self_.wm.service,real)
            self.assertEqual(self_.wm.service[F],real[F])
            raise LookupError("fault in navigation")
        with patch.object(Individual220,"_navigate",fail):
            with self.assertRaises(LookupError):
                a._navigate(None,None)
        self.assertIs(a.wm.service,real)
        self.assertEqual(real,book())
        self.assertEqual(len(a._report221["source"]["receipts"]),1)
        self.assertNotIn(F,a._lens221)
        report=a.trace221
        report["source"]["begin"]=100
        self.assertEqual(a.trace221["source"]["begin"],8)
        a.arm="nochange221"
        self.assertFalse(a.planning_view())


class Controlled(TestCase):
    def test_old_calendars_equal(self):
        k=32100040
        for here,before in (("wide48","wide"),("near96","district"),("pulses","pulses")):
            w,plan=setup(k,here,10_000)
            self.assertEqual(signature(plan),intervention_hash(interventions(w,k,before)))

    def test_schedules(self):
        k=32100041
        for s in CASES+MIXED:
            w,parts=setup(k,s,3600)
            initial,ticks,starts,tag=reconstruct(k,s,3600)
            self.assertEqual(tag,signature(parts))
            self.assertEqual(initial[1],w.gaps)
            self.assertEqual(list(starts.values()).count(1),4)
            self.assertEqual(len(ticks),3600)
            if s in FACTOR:
                a=int(s[-2:])
                count={"single":2,"near":4,"split":4,"wide":8}[s[:-2]]
                self.assertEqual(sum(b.count*sum(w.law[site]!=r for site,r in b.law.items())
                                        for b in parts),a*20*count)
        for s in MIXED:
            w,parts=setup(k,s,100000)
            self.assertEqual(len([p for p in parts if p.opening]),620)
            self.assertEqual(sum(p.count for p in parts),100000)
            if s=="unmarked":
                self.assertFalse(any(p.shock.blocked for p in parts))

    def test_nochange_and_ledger_never_foresee(self):
        k=32100042
        w=World221(k,"wide48")
        a=Individual220(stream=23)
        b=Individual221(mode="nochange221",stream=23)
        for _ in range(1300):
            c=a.decide(w.public,w.gaps)
            self.assertEqual(b.decide(w.public,w.gaps),c)
            self.assertEqual(a.last,b.last)
            r=w.step(c,a.last["tokens"])
            a.receive(r)
            b.receive(r)
            self.assertEqual(a.wm.service,b.wm.service)
        self.assertGreater(b.field221.changes,0)
        self.assertEqual(b.counts221["started"],0)

    def test_six_positions_and_six_routes(self):
        self.assertEqual(tuple(LABELS179),("生理","安全","认可","尊重","满足他人"))
        w=World221(32100043,"pulses")
        a=Individual221(stream=87)
        used=Counter()
        visited=Counter()
        for n in range(1,1201):
            o=w.public
            cmd=a.decide(o,w.gaps)
            v=a.perspectives()
            sx=v["six"]
            self.assertEqual(len(sx),6)
            self.assertIsNone(sx[1])
            self.assertIsNone(sx[5])
            self.assertIs(sx[2],o.present)
            self.assertIs(sx[3],not o.present and not o.trace)
            said=a.last.get("attributed")
            if said is None:
                self.assertIsNone(sx[4])
            else:
                self.assertEqual(sx[4]>.5,bool(said))
            used[sx[2],sx[3]]+=1
            visited[a.last["route"]]+=1
            self.assertEqual(v["route"],ARCS[a.last["route"]])
            self.assertEqual(len(set(v["objective"]["sources"])),len(v["objective"]["sources"]))
            if a._report221["source"]:
                self.assertTrue(all(record[0]<n for _,record in a._report221["source"]["receipts"]))
            a.receive(w.step(cmd,a.last["tokens"]))
        self.assertEqual(set(used),{(True,False),(False,True),(False,False)})
        self.assertEqual(set(visited),set(ARCS))

    def test_action_only_reconstruction_and_forgery(self):
        k=32100044
        x=trajectory(k,"near48",124,3600,"adaptive221")
        initial,ticks,starts,_=reconstruct(k,"near48",3600)
        raw=replay("adaptive221",x,initial,ticks,starts)
        self.assertEqual(len(raw),3*3600)
        corrupted=bytes((raw[0]|7,))+raw[1:]
        x["actions"]=b64encode(zlib.compress(corrupted)).decode()
        with self.assertRaises(AssertionError):
            replay("adaptive221",x,initial,ticks,starts)
        with self.assertRaises(AssertionError):
            decode(b64encode(zlib.compress(raw)+b"x"),3600)
        x["actions"]=b64encode(zlib.compress(raw)).decode()
        x["Y"]+=1
        with self.assertRaises(AssertionError):
            replay("adaptive221",x,initial,ticks,starts)

    def test_kernel_calendar_receipts_match(self):
        k=32100045
        for s in ("wide48","near96","pulses","stable"):
            w,parts=setup(k,s,10000)
            companion=World221(k,s)
            a=Individual221(stream=8)
            for b in parts:
                if w.t>=500:
                    break
                enter(w,b)
                for _ in range(b.count):
                    self.assertEqual(w.public,companion.public)
                    command=a.decide(w.public,w.gaps)
                    r=advance(w,command,a.last["tokens"],b)
                    self.assertEqual(r,companion.step(command,a.last["tokens"]))
                    a.receive(r)

if __name__=="__main__":
    main()

