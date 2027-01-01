"""Public API and irreversible-boundary tests, using only the portable runtime."""
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch
import json

from example225 import run
from kernel225 import Kernel225,Live225,study_id
from kernel224 import Kernel224
from mind225 import Individual225
from network222 import VERSION
from joint225 import FORMAT
from state215 import encode_state
from world221 import World221


def packet():
    return {"format":VERSION,"rules":[[0,[[[0,1,1]]]]]}


class Public(TestCase):
    def test_journal_must_match_actor_epoch_mode_site_and_release(self):
        common=dict(epoch=1,actor="A",scene="wide48",seed=32500061,mode="adaptive225")
        with TemporaryDirectory() as path:
            with Kernel225(path,**common) as k:
                k.run_until(7)
                first=k.issue()
                self.assertRaises(RuntimeError,Kernel225,path,**common)
                result=k.execute()
            for patchset in (dict(seed=1),dict(mode="adaptive224"),dict(mode="native225"),
                             dict(scene="stable"),dict(epoch=2),dict(actor="other")):
                self.assertRaises(ValueError,Kernel225,path,**(common|patchset))
            with Kernel225(path,**common) as k:
                self.assertEqual(k.issue(),first)
                self.assertEqual(k.execute(),result)
                self.assertEqual(k.step(),k.event(8))
                self.assertEqual(k.status()["study"],study_id())
        with TemporaryDirectory() as path:
            with Kernel224(path,mode="adaptive224") as old:
                old.run_until(3)
            self.assertRaises(ValueError,Kernel225,path,mode="adaptive224")

    def test_rules_cannot_give_themselves_authority(self):
        a=Individual225(teacher_steps=0)
        before=encode_state(a)
        rule=packet()
        for bad in (rule|dict(vote=True),rule|dict(rules=rule["rules"]*2),
                    rule|dict(rules=[[True,[[[0,1,1]]]]]),rule|dict(rules=[[1,[[[-1,1,1]]]]]),
                    rule|dict(rules=[[1,[[[0,1,1]]],"code"]]),rule|dict(format="225")):
            self.assertRaises(ValueError,a.start224,bad)
            self.assertEqual(encode_state(a),before)
        a.start224(rule)
        rule["rules"].clear()
        self.assertEqual(a.report222()["imported"],1)
        self.assertEqual(a.report222()["live"],0)
        self.assertFalse(a.report224()["slot_allow"])
        self.assertRaises(RuntimeError,a.start224,packet())
        self.assertRaises(RuntimeError,Individual225().start224,packet())
        b=Individual225(teacher_steps=0)
        b.start224(dict(format=VERSION,rules=[]))
        self.assertRaises(RuntimeError,b.start224,packet())

    def test_all_permission_import_paths_are_one_shot(self):
        old={"format":VERSION,"rules":[]}
        new={"format":FORMAT,"rules":[],"links":[]}
        for before in ("import222","start224","start225"):
            a=Individual225(teacher_steps=0)
            getattr(a,before)(new if before=="start225" else old)
            for call,arg in ((a.import222,old),(a.start224,old),(a.start225,new)):
                self.assertRaises(RuntimeError,call,arg)
            a.enter()
            self.assertRaises(RuntimeError,a.start225,new)

    def test_joint_packet_has_no_source_authority(self):
        data={"format":FORMAT,"rules":[[0,[[[0,1,1]]]],[1,[[[0,1,1]]]]],"links":[[0,1]]}
        a=Individual225(teacher_steps=0)
        original=encode_state(a)
        for links in ([[0,0]],[[0,2]],[[1,0]],[[False,1]],[[0,1],[0,1]],"run",[{}],None):
            self.assertRaises(ValueError,a.start225,data|dict(links=links))
        for rule in ("votes","teacher","rights","rank","credit","G"):
            self.assertRaises(ValueError,a.start225,data|{rule:1})
        for t in (-1,True,2.1,"12"):
            self.assertRaises(RuntimeError,a.start225,data,observe=t)
        self.assertEqual(original,encode_state(a))
        self.assertRaises(ValueError,Individual225(mode="native225",teacher_steps=0).start225,data)
        a.start225(data,observe=768)
        data["rules"].clear()
        data["links"].clear()
        g=a.network222
        self.assertEqual(g.links,{tuple(g.nodes)})
        self.assertEqual(g.escrow,768)
        self.assertTrue(all(not p.live and not p.samples and not p.parents for p in g.nodes.values()))
        self.assertEqual(g.permits(0),())
        self.assertFalse(g.warning()["flag"])
        self.assertIsNone(g.warning()["risk"])

    def test_external_receipt_after_restart(self):
        env=World221(32500062,"wide48")
        start=dict(observe=asdict(env.public),gaps=env.gaps)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"episode"
            with Live225(Path(tmp)/"default",start) as live:
                self.assertEqual(live.status()["mode"],"shadow")
            with Live225(path,start,mode="adaptive225") as live:
                q=live.request()
                self.assertEqual(q["status"],"new")
                self.assertEqual(len(q["intent"]["six"]),6)
                self.assertIn("credit225",q["intent"])
                task=deepcopy(q["intent"])
                q["intent"]["action"]=-10
                self.assertEqual(live.request()["intent"],task)
            record=asdict(env.step(task["action"],task["tokens"]))
            receipt=json.loads(json.dumps(dict(key=task["key"],receipt=record)))
            with Live225(path,start,mode="adaptive225") as live:
                pending=live.request()
                self.assertEqual(pending,{"status":"reconcile","intent":task})
                self.assertRaises(ValueError,live.confirm,receipt|dict(key="other"))
                before=live.confirm(receipt)
                self.assertEqual(before,live.confirm(receipt))
                broken=deepcopy(receipt)
                broken["receipt"]["action"]=-1
                self.assertRaises(ValueError,live.confirm,broken)
                self.assertEqual(live.status()["settled"],1)
            with Live225(path,start,mode="adaptive225",rebuild=True) as live:
                self.assertEqual(live.event(1),before)
                self.assertEqual(live.status()["replayed"],1)

    def test_bad_export_target_or_packet(self):
        with TemporaryDirectory() as tmp:
            buf=Path(tmp)/"prior.json"
            buf.write_text('{"format": "a", "format": "b"}')
            self.assertRaises(ValueError,run,["--import",str(buf)])
            buf.write_text("null")
            self.assertRaises(ValueError,run,["--import",str(buf)])
            buf.write_text(" "*65537)
            self.assertRaises(ValueError,run,["--import",str(buf)])
            with patch("example225.simulate",return_value=({},packet())):
                self.assertRaises(FileExistsError,run,["--export",str(buf)])
            self.assertEqual(buf.stat().st_size,65537)


if __name__=="__main__":
    main()
