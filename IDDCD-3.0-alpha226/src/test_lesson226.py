"""Validation of the shadow student with synthetic receipt sequences."""
from unittest import TestCase,main
from unittest.mock import patch

from distill226 import predict, prefix, detached, metrics, END
from lesson226 import Shadow,encode,learn,rotate


def stimuli(full=False):
    events={1:(3,0),2:(5,2),3:(3,1),7:(5,0),11:(3,0),12:(3,1)}
    events.update({t:(7,t//5%3) for t in range(20,1024,5)})
    if full:
        events.update({1025:(3,0),1026:(5,2),1031:(8,0),1035:(8,1),
                       END-1:(17,1),END:(17,4),END+1:(3,4)})
    return events


class ShadowTests(TestCase):
    def test_no_information_cases(self):
        x,y=learn([])
        self.assertEqual(x,y)
        self.assertEqual(x.predict(()),(.5,)*5)
        z=Shadow()
        self.assertRaises(ValueError,z.seal)
        self.assertRaises(ValueError,z.predict)
        z.tick(None)
        self.assertRaises(ValueError,z.teach,[0]*5)
        self.assertRaises(ValueError,encode,[0,0,0,.1,0])
        self.assertRaises(ValueError,encode,[2,1,1,1,1])
        self.assertEqual(encode([1,.9,.5,.03,0]),(15,14,8,0,0))

    def test_validation_gate_breaks_training_tie_by_column(self):
        def groups(reversal):
            def row(t,i,r=False):
                return t,(True,False,i,i,True,True),(15*(int(i)^int(r)),)*5
            return [row(i+1,i%2) for i in range(10)]+[row(i+648,i%2,reversal) for i in range(8)]
        student,mean=learn(groups(False))
        self.assertEqual(student.split,2)
        self.assertAlmostEqual(student.weights[1][0],6.5/8)
        self.assertEqual(learn(groups(True))[0],mean)
        self.assertIsNone(learn(groups(False)[:13])[0].split)

    def test_suggestions_do_not_move_across_blocks(self):
        points=[(t,(),(t,)*5) for t in (1,14,80,250,515,639,642,644,1024)]
        result,n=rotate(points)
        self.assertEqual(n,7)
        self.assertEqual(len(result),len(points))
        self.assertCountEqual([p for _,_,p in points],[p for _,_,p in result])
        for t,x,y in result:
            self.assertEqual((t-1)//128,(y[0]-1)//128)
            self.assertEqual(len(set(y)),1)
        self.assertEqual(result,rotate(points)[0])

    def test_receipt_clock_and_budget(self):
        z=Shadow()
        for t in range(1,9):
            z.tick((t%4,int(t>=5)))
            if t==5:
                self.assertTrue(z.wants())
                self.assertRaises(ValueError,z.teach,(15.,12,10,9,7))
                z.teach((15,12,10,9,7))
                self.assertRaises(ValueError,z.teach,(15,12,10,9,7))
            self.assertFalse(z.wants())

    def test_withdrawal_no_tutor_import_or_late_update(self):
        agent,data=prefix(stimuli())
        self.assertFalse(agent.scores or agent.sheet or agent.current)
        self.assertRaises(ValueError,agent.seal)
        self.assertRaises(ValueError,agent.teach,[0]*5)
        with patch.dict("sys.modules",{"hazard226":None}),patch("distill226.Empirical",
                side_effect=ValueError("would call tutor")):
            result=detached(agent,stimuli(True))
        self.assertGreaterEqual(len(result),1)
        self.assertEqual(result[-1]["t"],END)
        self.assertTrue(all("T" not in q and "truth" not in q for q in result))
        standard=predict([(t,s,r) for t,(s,r) in sorted(stimuli(True).items())])
        self.assertEqual(data,{k:v for k,v in standard.items() if k!="test"})
        self.assertEqual(result,[{k:v for k,v in r.items() if k!="T"} for r in standard["test"]])

    def test_centering_ignores_mean_shift(self):
        rows=[]
        for value in (.25,.5,.75):
            prob=[value]*5
            rows.append(dict(T=prob,N=[.5]*5,S=[value+.125]*5,M=[.5]*5,
                             A=prob,R=[0.]*5,truth=[1]*5))
        x=metrics(rows)
        self.assertLess(x["match"]["centered"],0.)
        self.assertEqual(x["center"]["S"],0.)
        self.assertGreater(x["fidelity"]["S"],0.)
        self.assertAlmostEqual(x["loss"]["S-half"],
                x["truth"]["S"]-(x["truth"]["N"]+x["truth"]["T"])/2)


if __name__=="__main__":
    main()
