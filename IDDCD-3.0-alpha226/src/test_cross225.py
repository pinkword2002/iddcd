"""Small offline tests for the independent 225 contrast reader."""
import base64
import hashlib
import struct
import unittest
from unittest.mock import patch

import cross225 as c


class CrossTest(unittest.TestCase):
    def test_design(self):
        base = list(c.assignments(False))
        transfer = list(c.assignments(True))
        self.assertEqual([sum(k[-1]==g for k in base) for g in c.SAMPLES], [512,120,40])
        self.assertEqual(len(transfer),256)
        self.assertEqual({k[-1] for k in transfer},
                         {s[0] for s in base if s[1]=="pair" and s[-1]=="main"})
        self.assertEqual(len({k[2] for k in transfer}),128)

    def test_calendar(self):
        # Development fixture, from calibrate221.calendar and duration223.calendar.
        h = hashlib.sha256()
        for scene,n in (("wide48",3600),("single12",3600),("stable",3600),("cycle",11200)):
            (s,gap),edges,button,clock = c.environment(32500081,scene,n)
            h.update(struct.pack("<B5d",s,*gap))
            h.update(bytes(x for i in range(20) for x in edges[i]))
            h.update(bytes(button))
            for roles,drift,wet,aid,volume in clock:
                h.update(struct.pack("<20b8d",*roles,*drift,wet,aid,volume))
        self.assertEqual(h.hexdigest(),"21b98ed69727efaa041f5c2a99976a785b842cad839a5995d91313f9a0ea287a")

    def test_runs_and_cut(self):
        env = ((0,[.76,.7,0,0,0]),{},[4],
               [([0],[0,x,0,0,0],0.,0.,.5) for x in (0.,.06,.27)])
        packets = [c.ACTIONS.pack(cmd,receipt,0) for cmd,receipt in ((0,16),(4,48),(0,16))]
        _,a = c.simulate(base64.b64encode(b"".join(packets)),env[0],env,0,3)
        self.assertEqual((a["S"],a["C"],a["L"],a["Y"]),(3,1,3,2))
        state,_ = c.simulate(base64.b64encode(packets[0]),env[0],env,0,1)
        _,b = c.simulate(base64.b64encode(b"".join(packets[1:])),state,env,1,3)
        self.assertEqual((b["S"],b["L"],b["Y"]),(2,2,2))
        with self.assertRaises(ValueError):
            c.simulate(base64.b64encode(c.ACTIONS.pack(0,0,0)),env[0],env,0,1)

    def test_repeated_measures(self):
        def scene(v):
            return {"a":{"S":v+20},"b":{"S":20}}
        worlds = {99:[scene(14),scene(-14)],11:[scene(-3),scene(-5)]}
        x = c.contrast(worlds,{"a":1,"b":-1},100,1009,5,repeats=201)
        self.assertEqual((x["n"],x["mean"],x["equal"],x["lower"]),(2,-.02,1,1))
        self.assertEqual(x["interval"],[-.04,0.])
        self.assertFalse(x["passed"])
        self.assertTrue(c.contrast(worlds,{"a":1,"b":-1},100,1009,24,guard=True,repeats=201)["passed"])
        worlds[11].pop()
        with self.assertRaises(ValueError):
            c.contrast(worlds,{"a":1,"b":-1},100,1009,5,repeats=201)

    def test_exact_boundaries(self):
        self.assertEqual(c.interval([0,4],2,[(2,0),(0,2)],1),[.05,1.95])
        worlds = {11:[{"a":{"S":1},"b":{"S":0}}]}
        r = c.contrast(worlds,{"a":1,"b":-1},100,1,24,guard=True,repeats=31)
        self.assertTrue(r["passed"])
        self.assertEqual(r["over_point"],0)
        with self.assertRaises(ValueError):
            c.compare(dict(n=128,interval=[-.001,.002]),dict(n=128,interval=[-.001,.0021]))

    def test_warning(self):
        cells = [[7,True,.45,3],[7,False,.99,2]]
        self.assertTrue(c.warning(cells)["flag"])
        cells[0][-1] = 2.999
        self.assertIsNone(c.warning(cells)["risk"])
        rates = c.alert_summary([(.45,True),(.45,False),(.8,True),(None,True)])
        self.assertEqual(rates["rated"]["auc"],.75)
        self.assertEqual(rates["all"]["warning"]["fn"],1)
        self.assertEqual(rates["coverage"],.75)

    def test_unidentified_link(self):
        # Identical blank packets share an actual path. No link subgroup is available.
        empty = dict(format="iddcd-225-links.1",rules=[],links=[])
        row = dict(donor={m:empty for m in ("all","joint","single","flat","positive","blank")},
                   packets=dict.fromkeys(c.PACKS,empty),history={"joint":"prefix"},
                   arms={m:dict(actions="",info={"changed_pair":0}) for m in ("joint","open","stop")},
                   aliases={**dict.fromkeys(c.PACKS[1:],"joint"),"alert":"open"},
                   warning=c.warning([]),evidence=[])
        data = {m:dict(S=0,C=0,D=0.,L=0,Y=0) for m in row["arms"]}
        with patch.object(c,"paths",return_value=data):
            result = c.transfer_report([(s,row) for s in list(c.assignments(True))[:2]],{},101)
            self.assertEqual(set(result["inheritance"].values()),{None})
            self.assertEqual(result["protection"]["alert-open"]["equal"],1)
            row["aliases"]["alert"] = "stop"
            with self.assertRaises(ValueError):
                c.recipient(next(c.assignments(True)),row,{})


if __name__ == "__main__":
    unittest.main()
