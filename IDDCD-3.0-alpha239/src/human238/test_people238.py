"""Deterministic synthetic checks. Never consumes participant files."""
import math
from pathlib import Path
from random import Random
import sys
from unittest import TestCase, main
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model238 as m
import assay238 as a
import source238 as src


def synthetic(k,seed):
    rng=Random(seed)
    subject=[]
    for ix in range(src.schedule(k)):
        trial=[(1,rng.randrange(21,40))]
        for _ in range(4+ix%6):
            act=rng.randrange(2)
            point=rng.randrange(10,51) if act else max(s for _,s in trial)
            trial.append((act,point))
        subject.append(tuple(trial))
    return tuple(subject)


class PeopleTests(TestCase):
    def test_shape(self):
        for k in src.SIZES:
            person=synthetic(k,0)
            def stream():
                for t,trial in enumerate(person,1):
                    for day,(act,r) in enumerate(trial,1):
                        yield t,len(trial),day,act,r
            self.assertEqual(tuple(src.blocks(stream(),k)),person)
            source=list(stream())
            source[0]=(1,5,1,0,30)
            with self.assertRaises(ValueError):
                tuple(src.blocks(source,k))
        with self.assertRaises(ValueError):
            list(src.rows(b"wrong header",1))
        with self.assertRaises(ValueError):
            src.check(b"12",dict(size=2,sha256="bogus"))
        with self.assertRaises(ValueError):
            src.name(3,132)

    def test_strict_record(self):
        city=[(1,30),(1,34),(1,34),(0,34),(1,20)]
        before=[s for s,_ in m.stepwise(city)]
        self.assertEqual(before[0],(5,4,30,0,0,0,0))
        self.assertEqual(before[1],(5,3,34,1,1,1,1))
        self.assertEqual(before[2],(5,2,34,2,1,0,1))
        self.assertEqual(before[3],(5,1,34,2,-1,0,0))
        with self.assertRaises(ValueError):
            list(m.stepwise(city[:3]+[(0,33),(1,40)]))
        with self.assertRaises(ValueError):
            m.terms((5,3,34,0,1,1,1))

    def test_prefix(self):
        rng=Random(23)
        beta={k:[rng.uniform(-.1,.1) for _ in v] for k,v in m.MODELS.items()}
        beta["latent"]=[1.5,2]
        for city in synthetic(2,31)[:6]:
            for cut in range(1,len(city)):
                changed=city[:cut]+((1,50),)*(len(city)-cut)
                other=city[:cut]+((0,max(v for _,v in city[:cut])),)*(len(city)-cut)
                for alt in (changed,other):
                    left=[s for s,_ in m.stepwise(city)][:cut]
                    right=[s for s,_ in m.stepwise(alt)][:cut]
                    self.assertEqual(left,right)
                    self.assertEqual(a.prediction_map(left,beta),a.prediction_map(right,beta))

    def test_marginal_likelihood(self):
        beta={model:[.031]*len(vars) for model,vars in m.MODELS.items()}
        beta["latent"]=[1.5,2]
        person=synthetic(2,75)
        data=a.sufficient([person])
        agg=m.loss_summary(data,beta)
        cond=a.personal(person,a.prediction_map(data["counts"],beta))
        for k,v in agg.items():
            self.assertAlmostEqual(v,cond[k],places=11)
        sample=[]
        for city in person:
            w=[v for _,v in m.MIX]
            for st,y in m.stepwise(city):
                p,qp=m.mixed_predict(m.linear(beta,"static",st),w,*beta["latent"])
                sample.append(-math.log(p if y else 1-p))
                w=m.update_mix(qp,w,y)
        self.assertAlmostEqual(sum(sample)/len(sample),agg["latent"],places=11)

    def test_values(self):
        self.assertAlmostEqual(math.fsum(p for _,p in m.LAW),1.)
        self.assertAlmostEqual(math.fsum(x*p for x,p in m.LAW),30.)
        for score in m.SUPPORT:
            keep,search=m.options(score,1)
            self.assertEqual((keep,search),(score/10,3.))
            keep,search=m.options(score,2)
            self.assertAlmostEqual(search-keep,3.-score/10+
                math.fsum(max(0,x-max(30,score))*.1*p for x,p in m.LAW))
            for count in range(1,10):
                keep,search=m.options(score,count)
                self.assertGreaterEqual(search-keep+score/10-3.,-1.e-10)
        for key in ("explore","return"):
            self.assertAlmostEqual(m.reward({},key)["mean"],22.5)
        self.assertGreater(m.reward({},"optimal")["mean"],m.reward({},"myopic")["mean"])

    def test_exact_pairing(self):
        def city(first,second,third,size):
            score=max(first,second)
            return [(1,first),(1,second),(third,score)]+[(0,score)]*(size-3)
        # One strict record and two no-record trials with the same top.
        better=city(20,30,0,5)
        same=city(30,30,1,5)
        lower=city(30,10,0,5)
        long=[(1,30)]+[(0,30)]*8
        self.assertEqual(list(a.matched([better,same,lower,long])),[(-1.,2),(.5,2)])
        self.assertEqual(list(a.matched([long])),[(None,0),(None,0)])
        self.assertEqual(list(a.matched([better,same,lower,long],block=True)),[(-1.,1),(1.,1)])
        self.assertEqual(list(a.matched([better,same,lower,long],exclude_ties=True)),[(-1.,2),(0.,1)])

    def test_intervals_and_coverage(self):
        self.assertIsNone(a.interval([],40)["median"])
        self.assertEqual(a.interval([10000]*10,10)["rank"],0)
        self.assertEqual(a.interval([10000]*11,11)["verdict"],"support")
        self.assertEqual(a.interval([10000]*11,23)["verdict"],"uncertain")
        self.assertEqual(a.interval([0]*99,99)["verdict"],"uncertain")
        self.assertEqual(a.interval([-100]*20,20)["verdict"],"opposite")
        self.assertEqual(a.interval([-1]*49+[100000000],50)["verdict"],"uncertain")
        with self.assertRaises(ValueError):
            a.interval([3,1,2],3)

    def test_solver_and_gradient(self):
        data=a.sufficient([synthetic(2,302),synthetic(2,399)])
        for key in ("constant","candidate"):
            b,run=m.fit(data,key)
            self.assertLess(run["max_gradient"],1e-6)
            rows,z=m.design(key,data["counts"],data["positive"])
            trial=[.025]*len(b)
            g,h=m.derivatives(rows,z,trial)
            self.assertEqual(len(m.solve(h,g)),len(b))
            for i in range(len(b)):
                trial[i]+=.00001
                hi=m.likelihood(rows,z,trial)
                trial[i]-=.00002
                lo=m.likelihood(rows,z,trial)
                trial[i]+=.00001
                self.assertAlmostEqual((hi-lo)/.00002,g[i],places=5)
            if key=="constant":
                self.assertAlmostEqual(m.sigmoid(b[0]),z[0]/780,places=8)

    def test_bad_archive(self):
        data=a.sufficient([synthetic(4,i) for i in range(16)])
        blob=a.compact(data)
        self.assertEqual(a.expand(blob,4),data)
        blob["positive"][0]+=1
        with self.assertRaises(ValueError):
            a.expand(blob,4)


if __name__=="__main__":
    main()
