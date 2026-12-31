"""Unit and blind integration tests of future authorization coupling."""
from copy import deepcopy
import json
from unittest import TestCase,skipUnless
from unittest.mock import patch

import couple219 as study
from test_audit219 import Fixture218


def hypothetical():
    def arm():
        return {"A":dict(cmd="1"*11,D=.20,draws=1),
                "B":dict(cmd="2"*11,D=.40,draws=1),"first":1}
    return dict(p=.5,p_change=.2,gain=.0,skip=arm(),launch=arm(),tick=10,chosen=True)


class AuthorizationStudy(TestCase):
    def test_marginals_do_not_determine_coupling(self):
        e = hypothetical()
        aa,ab,bb,ba = study.comparisons(e)
        self.assertEqual([x["C"] for x in (aa,ab,bb,ba)],[0,1,0,1])
        self.assertEqual(aa["G"]+bb["G"],ab["G"]+ba["G"])
        self.assertEqual(aa["mse"]+bb["mse"],0.)
        self.assertGreater(ab["mse"]+ba["mse"],0.)
        self.assertAlmostEqual(ab["brier"]-aa["brier"],.6)
        e["skip"]["first"] = 5
        self.assertEqual(study.score(e,"A","A")["C"],0)

    def test_salted_draws(self):
        study.check_sources()
        def draws(seed=2195801,scene="burst",t=33,tag="A"):
            r = study.coins(seed,scene,t,tag)
            return [r.random() for _ in range(4)]
        self.assertEqual(draws(),draws())
        for alternative in (draws(scene="outage"),draws(t=32),draws(tag="B"),draws(seed=2195802)):
            self.assertNotEqual(draws(),alternative)

    def test_ratio_of_sums_and_seed_blocks(self):
        seeds = tuple(range(2195800,2195804))
        records = {s:[study.comparisons(hypothetical())]*(s-seeds[0]+1) for s in seeds}
        e = hypothetical()
        e["launch"]["B"] = e["launch"]["A"]
        records[seeds[0]] = [study.comparisons(e)]
        with patch.object(study,"SEEDS",seeds),patch.object(study,"REPS",1000):
            output = study.cluster(records)
            self.assertAlmostEqual(output["C"]["delta"],.9)
            self.assertAlmostEqual(output["G"]["delta"],-.18)
            self.assertLessEqual(output["C"]["lo"],.9)
            self.assertGreaterEqual(output["C"]["hi"],.9)
            del records[seeds[0]]
            with self.assertRaisesRegex(AssertionError,"missing seed"):
                study.cluster(records)

    def test_no_unauthorized_draw(self):
        e = hypothetical()
        r = dict(seed=2195800,scene="test",cmd="1"*32,invitations=[10],pairs=[e])
        with patch.object(study,"SEEDS",(2195800,)),patch.object(study,"STEPS",32),\
             patch.object(study,"SCENES",("test",)):
            study.validate([r])
            corrupt = deepcopy(r)
            corrupt["pairs"][0]["launch"]["A"]["draws"] = 0
            with self.assertRaisesRegex(AssertionError,"without coin"):
                study.validate([corrupt])

    def test_all_original_clocks_and_first_steps(self):
        def fixture(seed,scene):
            return Fixture218(714,stream=seed+40),study.World217(seed,scene),study.Book(seed+40)
        with patch.object(study,"fresh",fixture),patch.object(study,"SEEDS",(2195805,)),\
             patch.object(study,"STEPS",160):
            rows = [study.trial(2195805,c) for c in study.SCENES]
            study.validate(rows)
            self.assertGreater(sum(len(r["pairs"]) for r in rows),0)
            for r in rows:
                self.assertEqual(len(r["cmd"]),160)

    @skipUnless((study.HERE/"couple219.json").is_file(),"archive not generated yet")
    def test_saved_records(self):
        result = json.loads((study.HERE/"couple219.json").read_text(encoding="utf-8"))
        self.assertEqual(result["plan"],study.PLAN)
        study.validate(result["trajectories"])
        stats = result["results"]
        self.assertEqual(stats["n"],sum(len(r["pairs"]) for r in result["trajectories"]))
        self.assertAlmostEqual(stats["symmetric_common"]["G"],stats["symmetric_cross"]["G"])
        self.assertLess(stats["max_identity_error"],1.e-14)
