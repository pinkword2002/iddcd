from unittest import TestCase,main
from timing221 import probability,assignment,score,COLS,H


class EqualCost(TestCase):
    def test_unchanged_and_shifted(self):
        for offset in (0.,.1,.8,-2.):
            ms=[dict(score=z,p=probability(z,offset)) for z in (-.2,.1,.2,.65)]
            assigned=assignment(ms)
            self.assertEqual(assigned["P"],assigned["F"])
            self.assertAlmostEqual(sum(assigned["F"]),sum(assigned["U"]))

    def test_opposite_rank_preserves_mass(self):
        items=assignment([dict(p=.2,score=.5),dict(p=.8,score=.1)])
        self.assertGreater(items["F"][0],items["F"][1])
        self.assertAlmostEqual(sum(items["F"]),1.)
        self.assertEqual(items["U"],[.5,.5])

    def test_marginal_scores_and_single_pair(self):
        def event(p,gap):
            control=[[.1]*len(COLS) for _ in H]
            treated=[[.1+gap]*len(COLS) for _ in H]
            return dict(pair=[treated,control],meta=dict(p=p,score=0.,chosen=True))
        a,b=event(.25,.05),event(.75,-.03)
        self.assertEqual(score([a])["net"]["12_D"]["P-U"],0.)
        q=score([a,b])
        self.assertAlmostEqual(q["net"]["12_D"]["P-U"],-.02)
        self.assertEqual(q["net"]["32_S"]["F-U"],0.)
        self.assertAlmostEqual(q["net"]["12_expense"]["P-F"],-.02)


if __name__=="__main__":
    main()
