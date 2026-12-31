from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
import parallel221 as split
import signals221 as sig
import prev212
from data219 import digest


class ParallelTests(TestCase):
    def test_same_design_and_disjoint_partitions(self):
        jobs=split.workload(False)
        changed=split.workload(True)
        self.assertEqual(len(jobs),2144)
        self.assertEqual(set(jobs),set(changed))
        self.assertEqual(len(jobs),len(changed))
        self.assertEqual(sum(spec[3]*len(spec[4]) for _,_,spec in jobs),432_000_000)
        for n in (2,6,16):
            parts=[split.part(jobs,i,n) for i in range(n)]
            self.assertEqual(sum(map(len,parts)),len(jobs))
            self.assertEqual(set(item for a in parts for item in a),set(jobs))
        for i in range(32):
            b=changed[23*i:23*i+23]
            self.assertEqual(len({k[2][0] for k in b if k[0]=="sustained"}),1)
            self.assertEqual(len({k[2][0] for k in b if k[0]=="retention"}),4)

    def test_sensory_identity_and_validation(self):
        log=[]
        def op(x):
            log.append(x)
            return 875
        act=sig.reuse(op)
        a=tuple(range(8))
        b=tuple(range(8))
        self.assertIsNot(a,b)
        self.assertEqual([act(z) for z in (a,a,b,b)],[875]*4)
        self.assertEqual(len(log),2)
        array=[1]
        act(array)
        array[0]=2
        act(array)
        self.assertEqual(len(log),4)
        wave=prev212._wave212(0,357,False)
        panel=prev212._image212(1,23,True)
        orig=prev212.audio200,prev212.image200
        for _ in range(2):
            with sig.cached():
                self.assertEqual(prev212.audio200(wave),orig[0](wave))
                self.assertEqual(prev212.image200(panel),orig[1](panel))
                # Equal values, different type. The validation still runs.
                with self.assertRaises(ValueError):
                    prev212.audio200(tuple(map(float,wave)))
                with self.assertRaises(ValueError):
                    prev212.image200(tuple(tuple(map(float,r)) for r in panel))
            self.assertEqual((prev212.audio200,prev212.image200),orig)

    def test_no_overwrite_or_relabel(self):
        with TemporaryDirectory() as folder:
            spec=(32100008,"wide48",5,3600,("test",))
            payload=dict(seed=spec[0],case=spec[1],stream=spec[2],steps=3600,
                         arms={"test":{"actions":"unit fixture"}},build="fixture")
            p=split.path(Path(folder),"matrix",spec)
            success,h=split.publish(p,payload,"fixture",spec)
            self.assertTrue(success)
            before=digest(p)
            self.assertEqual(split.publish(p,payload,"fixture",spec),(False,h))
            with self.assertRaises(AssertionError):
                split.publish(p,dict(payload,stream=6),"fixture",spec)
            with self.assertRaises(AssertionError):
                split.publish(p,dict(payload,arms={"test":{"actions":"different"}}),"fixture",spec)
            self.assertEqual(before,digest(p))


if __name__=="__main__":
    main()
