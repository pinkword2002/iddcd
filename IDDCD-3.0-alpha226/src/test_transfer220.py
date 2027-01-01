"""Long-run transfer audit, including negative controls and gate directions."""
from collections import Counter
from copy import deepcopy
import json
from unittest import TestCase, skipUnless
from unittest.mock import patch

import transfer220 as t


class LongTransfer(TestCase):
    seed=2221914

    def test_protocol_and_streams(self):
        meta=t.check_lock()
        self.assertEqual((meta["first"],meta["last"],meta["steps"]),(2221000,2221063,10000))
        self.assertEqual(len(set(k for k,_ in t.jobs())),64)
        self.assertEqual(len(set(q for _,q in t.jobs())),64)
        self.assertFalse(set(t.SEEDS).intersection(t.audit.SEEDS))
        self.assertEqual(t.jobs(),t.jobs())
        with patch.object(t,"PLAN","altered"):
            with self.assertRaisesRegex(AssertionError,"prerecord"):
                t.check_lock()
        with self.assertRaisesRegex(AssertionError,"unallocated"):
            t.simulate((2221064,345))

    def test_exposure_is_matched(self):
        w=t.Habitat212(self.seed,"pristine")
        phases=list(t.phases(self.seed))
        self.assertEqual(len(phases),60)
        for j in range(3):
            part=phases[20*j:20*(j+1)]
            self.assertEqual(len({(u,v) for i,u,v,tail in part}),20)
            self.assertEqual(Counter(q[3] for q in part),{24:10,56:10})
            self.assertEqual(part[0][0],200+3200*j)
        root,clocks,windows,signs=t.numeric_calendar(self.seed)
        self.assertEqual(root[1],w.gaps)
        self.assertEqual(windows,[(i+24,u) for i,u,v,tail in phases])
        for c in t.CASES:
            ticks=clocks[c]
            self.assertEqual(signs[c],t.intervention_hash(t.interventions(w,self.seed,c)))
            original=ticks[0][2]
            for start,u in windows:
                changed=[sum(a!=b for a,b in zip(row[2],original)) for row in ticks[start:start+96]]
                self.assertEqual(sum(changed),384)
                expected={"wide":[8]*48+[0]*48,"district":[4]*96,
                          "pulses":([8]*12+[0]*12)*4}[c]
                self.assertEqual(changed,expected)
                self.assertEqual(len(ticks[start-1][3]),8)
                self.assertEqual(ticks[start+96][2],original)
                self.assertEqual(Counter(ticks[start][2]),Counter(original))
        for x,y,z in zip(*clocks.values(),strict=True):
            self.assertEqual(x[:2]+x[3:],y[:2]+y[3:])
            self.assertEqual(x[:2]+x[3:],z[:2]+z[3:])

    def test_first_witness_and_mask_duration(self):
        obs=t.Evidence("confirm")
        for j in range(3):
            obs.success(j+1,j,0)
        obs.success(8,0,1)
        obs.before(20,[1,1,0],0)
        obs.success(20,1,1)
        self.assertEqual(obs.triggers,[[20,8]])
        obs.before(21,[1,1,0],4)
        self.assertEqual(obs.first_valid["witnesses"],[0,1])
        self.assertEqual(obs.first_valid["site"],2)
        obs.before(32,[1,1,1],4)
        obs.before(33,[1,1,1],0)
        self.assertEqual((obs.entries,obs.valid,obs.omitted),(2,1,2))
        with self.assertRaisesRegex(AssertionError,"mask"):
            obs.before(34,[1,1,1],4)

    def test_repeated_success_replaces_a_source(self):
        obs=t.Evidence("confirm")
        for j in range(4):
            obs.success(j+1,j,0)
        obs.success(6,0,1)
        obs.success(7,0,1)
        obs.success(9,1,1)
        obs.success(10,1,0)
        obs.success(11,2,1)
        self.assertEqual(obs.triggers,[])
        obs.success(24,3,1)
        self.assertEqual(obs.triggers,[])

    def test_continuity_cost_and_no_supply(self):
        def line(role=None,g=.2,hit=None):
            gaps=tuple(g if i==role else .2 for i in range(5))
            return ((0,gaps),sum(gaps)/5,int(max(gaps)>=.75),0,0,0,0,
                    int(hit is not None),0,tuple(float(hit==i) for i in range(5)))
        rows=[line()]*10000
        rows[200:203]=[line(0,1.),line(0,.75),line(1,.8)]
        windows=[(q+24,u) for q,u,_,_ in t.phases(self.seed)]
        for (begin,j),lag in zip(windows,[0,31,32]):
            rows[begin+lag]=line(hit=j)
        v=t.score(rows,windows)
        self.assertEqual((v["S"],v["Y"],v["L"],v["C"]),(3/10000,2,3,1/10000))
        self.assertEqual((v["S3"],v["trend"]),(0.,-3/3200))
        self.assertEqual((v["no_service"],v["T"]),(58,(31+58*32)/60))

    def test_estimand_signs_and_noninferiority(self):
        samples=[]
        for i in range(4):
            scenes={}
            for c in t.CASES:
                roster=scenes[c]={}
                for m in t.ARMS:
                    z=dict.fromkeys((*t.COST,*t.SECOND,"S1","warnings","masked_ticks",
                                    "masked_records","correct_masked","unmasked_stale",
                                    "no_service","changes"),0.)
                    z.update(D=.25,S=.25)
                    if c=="wide" and m=="confirm":
                        z.update(D=.2+i/1000,S=.20)
                    if m=="confirm" and c=="district":
                        z.update(Y=12)
                    if m=="local" and c=="pulses":
                        z.update(D=.23)
                    roster[m]=dict(metrics=z,example=None)
            samples.append(scenes)
        result=t.estimate(samples,2500)
        self.assertEqual(result["family"],[56,18])
        base=result["comparisons"]["adaptive220"]
        self.assertTrue(base["transfers"])
        self.assertTrue(base["relative"]["district"]["D"]["worse"])
        self.assertFalse(base["primary"]["district"]["D"]["worse"])
        self.assertFalse(result["comparisons"]["local"]["transfers"])
        self.assertLess(t.reweight(samples,result,2500),1.e-9)
        bad=deepcopy(result)
        bad["comparisons"]["local"]["primary"]["pulses"]["L"]["mean"]+=1.
        with self.assertRaisesRegex(AssertionError,"alternate"):
            t.reweight(samples,bad,2500)

    def test_one_region_through_all_three_epochs(self):
        w=t.Habitat212(self.seed,"pristine")
        source=t.interventions(w,self.seed,"district")
        record=t.path(self.seed,122,"confirm",source)
        root,clocks,windows,_=t.numeric_calendar(self.seed)
        values,_=t.evaluate(record,"confirm",root,clocks["district"],windows)
        self.assertEqual(values["warnings"],len(record["triggers"]))
        row=deepcopy(record)
        row["masks"][120]^=1
        with self.assertRaisesRegex(AssertionError,"mask"):
            t.evaluate(row,"confirm",root,clocks["district"],windows)
        row=deepcopy(record)
        row["actions"][10]^=8
        with self.assertRaises(AssertionError):
            t.evaluate(row,"confirm",root,clocks["district"],windows)

    @skipUnless((t.HERE/t.REPORT).is_file() and (t.HERE/t.RAW).is_file(),
                "full transfer archive required")
    def test_saved_cohort(self):
        output=json.loads((t.HERE/t.REPORT).read_bytes())
        self.assertEqual(output["config"],t.check_lock())
        self.assertEqual(output["archive"],t.digest(t.HERE/t.RAW))
        self.assertEqual((output["seeds"],output["worlds"],output["actions"]),(64,576,5760000))
        self.assertEqual(output["family"],[56,18])
        for c in t.CASES:
            z=output["metrics"][c]["adaptive220"]["counts"]
            self.assertEqual((z["warnings"],z["masked_ticks"]),(0,0))
            self.assertEqual(z["without_warning"],64)

