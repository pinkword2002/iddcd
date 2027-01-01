"""Check payout direction and denominators with examples unrelated to the formal trials."""
from unittest import TestCase,main

from analysis225 import movement, count_of
from check225 import episodes,score,replay,check_windows
from forecast_stats225 import marginal,prob_dist,choice,credit_check
from transfer_stats225 import alert,detection
from horizon224 import pack
from observer225 import reweight,eligible
from calibrate221 import calendar


class Audit(TestCase):
    def test_count_logic_and_action_identity(self):
        a=pack([(2,0,1),(3,0,1)])
        q=movement(a,pack([(2,0,0),(3+8,0,1)]),2)
        self.assertEqual((q["mask_steps"],q["command_steps"],q["cost_steps"]),(1,0,1))
        self.assertEqual(movement(a,a,2)["command_paths"],0)
        self.assertRaises(AssertionError,count_of,.511,10)

    def test_role_streaks_are_not_episode_lengths(self):
        gaps=[(.75,0.,0.,0.,0.),(.85,0.,0.,0.,0.),(0.,1.,0.,0.,0.),(0.,0.,0.,0.,0.)]
        result=score(gaps)
        self.assertEqual((result["S"],result["C"],result["L"],result["Y"]),(.75,.25,3,2))
        self.assertAlmostEqual(result["D"],.13)

    def test_first_and_final_episodes_do_not_disappear(self):
        flags=[True]*4+[False]*2+[True]*55+[False]+[True]*3
        r=episodes([(1,16*int(x),0) for x in flags])
        self.assertEqual((r["onsets"],r["censored"],r["full48"]),(3,1,2))
        self.assertEqual((r["recovered12"],r["recovered48"],r["length48"]),(1,1,52))

    def test_reject_fake_receipts_and_unpaid_retrieval(self):
        root,ticks,*_=calendar(32500001,"cycle",2240)
        replay([(0,0,0)],root,ticks)
        for bad in [(0,32,0),(0,3,0),(0,4,0),(7,0,0),(0,0,1<<20)]:
            self.assertRaises(AssertionError,replay,[bad],root,ticks)

    def test_cannot_learn_a_return_before_maturity(self):
        exposure=dict(windows192=1,pending192=0,complete=1,peak192=1,cells192=2,
                      projected=1,reduced192=1,errors192=[0.,0.,0.])
        item=dict(info=exposure,windows=[[1025,[1],0.,[0.],[[0.]*5],[0,1],8/232]])
        path=[(0,0,0)]*1216
        self.assertEqual(check_windows(path,item,1024)["slots"],1)
        item["windows"][0][5]=(0,1)
        self.assertEqual(check_windows(path,item,1024)["slots"],1)
        self.assertRaises(AssertionError,check_windows,path[:-1],item,1024)
        item["windows"][0][-1]=0.
        self.assertRaises(AssertionError,check_windows,path,item,1024)

    def test_conditioning_does_not_observe_imaginary_actions(self):
        p=(.25,.75)
        pi=prob_dist(p)
        # Only the first permission matters. The partner has zero marginal value.
        cost=dict(zip(pi,[.4,.4,.1,.1]))
        self.assertAlmostEqual(marginal(cost,p,0),.3)
        self.assertAlmostEqual(marginal(cost,p,1),0.)
        trials={}
        for z,y in cost.items():
            m=int(z[0])
            eq=[m,m+2]
            raw=[(.3-y)/(q if bit=="1" else q-1) for q,bit in zip(p,z)]
            trials[z]=dict(final=dict(match=eq,raw=raw,
                credit=reweight({"p":p,"match":eq},.3,y)),actions=str(m))
        x=credit_check(p,pi,trials,cost,.3)
        self.assertLess(x[1]["mseMerged"],x[1]["mseRaw"])
        trials["01"]["actions"]="changed"
        self.assertRaises(AssertionError,credit_check,p,pi,trials,cost,.3)

    def test_ranking_costs_and_tie(self):
        c={"10":.25,"01":.5}
        self.assertEqual(choice([1,0],c),.25)
        self.assertEqual(choice([0,1],c),.5)
        self.assertEqual(choice([.5,.5],c),.375)

    def test_coverage_and_warning_ties(self):
        r=alert([[5,False,.8,2.99],[5,True,.45,3.]])
        self.assertTrue(r["flag"])
        self.assertEqual(r["coverage"],1)
        rows=[dict(risk=.45,flag=True,harm=bool(i),open_blank=False,joint_blank=False)
              for i in (0,1)]
        rows.append(dict(rows[1],risk=None,flag=False))
        metrics=detection(rows)
        self.assertEqual(metrics["rated"]["auc"],.5)
        self.assertAlmostEqual(metrics["coverage"],2/3)
        self.assertEqual(metrics["all"]["warning"]["fn"],1)
        self.assertIsNone(detection([])["rated"]["auc"])
        self.assertRaises(AssertionError,alert,[[5,True,.45,3.],[5,True,.3,8.]])

    def test_independent_feature_predicates(self):
        from types import SimpleNamespace
        clauses=SimpleNamespace(clauses=(((1,4,1),(0,3,0)),((0,1,1),)))
        self.assertTrue(eligible(clauses,(4,4)))
        self.assertTrue(eligible(clauses,(0,6)))
        self.assertFalse(eligible(clauses,(4,5)))


if __name__=="__main__":
    main()
