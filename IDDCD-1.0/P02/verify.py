"""Tests for synthetic P2 rules and complete reproducibility check."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json,math,unittest,tempfile
from experiment import (CORE,REPEAT,EXTRA,ALL,MODELS,G,R,response,single,types,paired,
                        panel,holdout,branches,weights,effects,margin,save,output,csvwrite)
from analyze import evaluate,counts
BASE=Path(__file__).resolve().parent
DATA=BASE/'results'
class Check(unittest.TestCase):
    def test_layout(self):
        self.assertEqual([len(CORE),len(REPEAT),len(EXTRA),len(set(ALL))],[9,4,2,15])
        self.assertEqual(len(MODELS),6)
    def test_p1(self):
        for c,p in [('000',60),('AA0',45),('AB0',45),('A00',70),('0B0',40),('0BA',30)]:
            self.assertEqual(response(c),F(p,100))
    def test_history_longer(self):
        for code in map(''.join,product('0AB',repeat=6)):
            self.assertEqual(response(code,'ordered'),response(code,'shared'))
            self.assertEqual(response(code,'tagged'),response(code,'persistent'))
    def test_holdout(self):
        for model in MODELS:
            obs=panel(model)
            calib={k:obs[k] for k in CORE if k not in ('AB0','BA0')}
            self.assertEqual(len(calib),7)
            self.assertEqual(holdout(calib),{'AB0':F(45,100),'BA0':F(45,100)})
        self.assertIsNone(holdout(panel('tagged',g=0))['AB0'])
    def test_unbalanced_shared(self):
        y={k:single(k,F(2,7),F(1,4),F(1,10),F(2,3)) for k in ALL}
        for key,val in holdout(y).items():self.assertEqual(val,y[key])
        self.assertNotEqual(effects(y)['T'],0)
    def test_aliases(self):
        for c in CORE:self.assertEqual(response(c,'tagged'),response(c,'mixture'))
        for c in CORE+REPEAT:self.assertEqual(response(c,'tagged'),response(c,'fresh'))
        for c in ALL:self.assertEqual(response(c,'tagged'),response(c,'persistent'))
    def test_extra_trials(self):
        for k in EXTRA:
            self.assertEqual([response(k,m) for m in MODELS],
                [F(13,40)]*2+[F(2,5),F(7,15),F(19,50),F(2,5)])
    def test_ab0_mixture_types(self):
        self.assertEqual([single('AB0',*z) for z in types()],[F(9,10),F(2,5),F(1,5)])
    def test_paired_probabilities(self):
        for code,m in product(ALL,MODELS):
            z=paired(code,m)
            self.assertEqual(sum(w for w,_ in branches(code,m)),1)
            self.assertEqual(sum(z[k] for k in ('both','only_first','only_second','neither')),1)
            self.assertEqual(z['single'],response(code,m))
            self.assertTrue(all(x>=0 for x in z.values()))
    def test_two_choices(self):
        self.assertEqual(paired('ABB','persistent')['both'],F(73,400))
        self.assertEqual(paired('ABB','tagged')['both'],F(4,25))
        self.assertEqual(paired('ABB','persistent')['covariance'],F(9,400))
    def test_correlation_alias(self):
        p=F(2,5)
        self.assertEqual(p*p+F(3,32)*p*(1-p),paired("ABB","persistent")["both"])
    def test_grid_invariants(self):
        d=json.loads((DATA/'exact.json').read_text(encoding='utf8'))
        self.assertEqual(d['sweep']['n'],441)
        self.assertFalse(any(d['sweep']['exact_mismatches'].values()))
        self.assertEqual(d['sweep']['n_violations_in_mixture'],0)
    def test_affine_bound_exact_grid(self):
        # 625 unequal-source/unequal-release cases, including boundary values.
        for i,j,k,l in product(range(5),repeat=4):
            ga,gb,ra,rb=[F(v,4) for v in (i,j,k,l)]
            y={c:single(c,ga,gb,ra,rb) for c in CORE+REPEAT}
            e=effects(y,c=max(ga,gb))
            self.assertEqual(e['T'],(ga-gb)*(ra-rb)/5)
            self.assertEqual(e['H'],(ra-rb)**2/5)
            self.assertEqual(e['U'],2*(ga+gb)/5)
            self.assertLessEqual(e['Z'],0)
    def test_three_type_bound(self):
        e=effects(panel('mixture'))
        self.assertEqual((e['T'],e['H'],e['Z']),(F(1,20),F(1,30),-F(1,120)))
        self.assertEqual(effects(panel('tagged'))['Z'],F(1,40))
        self.assertEqual(effects(panel('tagged'),2)['Z'],0)
    def test_no_growth(self):
        for m in MODELS:self.assertEqual(effects(panel(m,g=0))['T'],0)
    def test_no_release(self):
        for m in MODELS:self.assertEqual(panel(m,r=0),panel('shared',r=0))
    def test_rescaling_bound(self):
        for c in (F(1,2),1,F(2)):
            self.assertEqual(sum(weights(c).values()),0)
            self.assertAlmostEqual(margin(100,c),2*margin(400,c))
    def test_inputs(self):
        for fn in (lambda:response('C'),lambda:panel('unknown'),lambda:output(3),
                   lambda:margin(0),lambda:margin(1,alpha=2),lambda:response('0',g=.4),
                   lambda:single('A',-1,0,0,0),lambda:response('A',r=.6)):
            with self.assertRaises(ValueError):fn()
    def test_synthetic_example(self):
        d=evaluate(DATA/'synthetic_counts.csv')
        self.assertEqual(d['contrasts']['Z'],.025)
        self.assertFalse(d['exceeds_bound'])
        self.assertAlmostEqual(d['conservative_margin'],.1770919880705176)
    def test_count_safety(self):
        with self.assertRaises(ValueError):counts(DATA/'blank_counts.csv')
        with self.assertRaises(ValueError):evaluate(DATA/'synthetic_counts.csv',c=0)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'in.csv'
            rows=[{'code':k,'n':10,'choice_yes':5} for k in CORE+REPEAT]
            csvwrite(p,rows)
            self.assertEqual(len(counts(p)[0]),13)
            for bad in (rows[:-1],rows+rows[:1],rows+[dict(code='AAA',n=1,choice_yes=1)],rows[:-1]+[dict(rows[-1],choice_yes=11)]):
                csvwrite(p,bad)
                with self.assertRaises(ValueError):counts(p)
    def test_regeneration(self):
        with tempfile.TemporaryDirectory() as td:
            save(td)
            files=lambda p:{file.name for file in Path(p).iterdir() if file.is_file()}
            self.assertEqual(files(td),files(DATA))
            for name in files(td):self.assertEqual((Path(td)/name).read_bytes(),(DATA/name).read_bytes(),name)
if __name__=='__main__':unittest.main(verbosity=2)
