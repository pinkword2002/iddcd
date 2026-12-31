"""Public API and irreversible-boundary tests, using only the portable runtime."""
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch
import json

from example224 import run
from kernel224 import Kernel224,Live224,study_id
from kernel223 import Kernel223
from mind224 import Individual224
from network222 import VERSION
from state215 import encode_state
from world221 import World221


def packet():
    return {"format":VERSION,"rules":[[0,[[[0,1,1]]]]]}


class Public(TestCase):
    def test_journal_must_match_actor_epoch_mode_site_and_release(self):
        common=dict(epoch=1,actor="A",scene="wide48",seed=32400061,mode="adaptive224")
        with TemporaryDirectory() as path:
            with Kernel224(path,**common) as k:
                k.run_until(7)
                first=k.issue()
                self.assertRaises(RuntimeError,Kernel224,path,**common)
                result=k.execute()
            for patchset in (dict(seed=1),dict(mode="adaptive223"),dict(mode="native224"),
                             dict(scene="stable"),dict(epoch=2),dict(actor="other")):
                self.assertRaises(ValueError,Kernel224,path,**(common|patchset))
            with Kernel224(path,**common) as k:
                self.assertEqual(k.issue(),first)
                self.assertEqual(k.execute(),result)
                self.assertEqual(k.step(),k.event(8))
                self.assertEqual(k.status()["study"],study_id())
        with TemporaryDirectory() as path:
            with Kernel223(path,mode="adaptive223") as old:
                old.run_until(3)
            self.assertRaises(ValueError,Kernel224,path,mode="adaptive223")

    def test_rules_cannot_give_themselves_authority(self):
        a=Individual224(teacher_steps=0)
        before=encode_state(a)
        rule=packet()
        for bad in (rule|dict(vote=True),rule|dict(rules=rule["rules"]*2),
                    rule|dict(rules=[[True,[[[0,1,1]]]]]),rule|dict(rules=[[1,[[[-1,1,1]]]]]),
                    rule|dict(rules=[[1,[[[0,1,1]]],"code"]]),rule|dict(format="224")):
            self.assertRaises(ValueError,a.start224,bad)
            self.assertEqual(encode_state(a),before)
        a.start224(rule)
        rule["rules"].clear()
        self.assertEqual(a.report222()["imported"],1)
        self.assertEqual(a.report222()["live"],0)
        self.assertFalse(a.report224()["slot_allow"])
        self.assertRaises(RuntimeError,a.start224,packet())
        self.assertRaises(RuntimeError,Individual224().start224,packet())
        b=Individual224(teacher_steps=0)
        b.start224(dict(format=VERSION,rules=[]))
        self.assertRaises(RuntimeError,b.start224,packet())

    def test_external_receipt_after_restart(self):
        env=World221(32400062,"wide48")
        start=dict(observe=asdict(env.public),gaps=env.gaps)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"episode"
            with Live224(Path(tmp)/"default",start) as live:
                self.assertEqual(live.status()["mode"],"shadow")
            with Live224(path,start,mode="adaptive224") as live:
                q=live.request()
                self.assertEqual(q["status"],"new")
                self.assertEqual(len(q["intent"]["six"]),6)
                self.assertIn("credit224",q["intent"])
                task=deepcopy(q["intent"])
                q["intent"]["action"]=-10
                self.assertEqual(live.request()["intent"],task)
            record=asdict(env.step(task["action"],task["tokens"]))
            receipt=json.loads(json.dumps(dict(key=task["key"],receipt=record)))
            with Live224(path,start,mode="adaptive224") as live:
                pending=live.request()
                self.assertEqual(pending,{"status":"reconcile","intent":task})
                self.assertRaises(ValueError,live.confirm,receipt|dict(key="other"))
                before=live.confirm(receipt)
                self.assertEqual(before,live.confirm(receipt))
                broken=deepcopy(receipt)
                broken["receipt"]["action"]=-1
                self.assertRaises(ValueError,live.confirm,broken)
                self.assertEqual(live.status()["settled"],1)
            with Live224(path,start,mode="adaptive224",rebuild=True) as live:
                self.assertEqual(live.event(1),before)
                self.assertEqual(live.status()["replayed"],1)

    def test_bad_export_target_or_packet(self):
        with TemporaryDirectory() as tmp:
            buf=Path(tmp)/"prior.json"
            buf.write_text("null")
            self.assertRaises(ValueError,run,["--import",str(buf)])
            buf.write_text(" "*65537)
            self.assertRaises(ValueError,run,["--import",str(buf)])
            with patch("example224.simulate",return_value=({},packet())):
                self.assertRaises(FileExistsError,run,["--export",str(buf)])
            self.assertEqual(buf.stat().st_size,65537)


if __name__=="__main__":
    main()
