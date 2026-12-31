"""Independent checks of the offline example and the trace-based auditors."""
from copy import deepcopy
from hashlib import sha256
from unittest import TestCase,main
import json

import bench224 as study
import check224
import integer224
import ledger224
import stats224
from calibrate221 import world
from data219 import jsonline
from example224 import fixture,simulate
from physical221 import decode,SHORT
from prev212 import SITES212
from signals221 import cached


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        f=fixture()
        cls.spec=("relation",f["seed"],f["case"],f["stream"],2240,("adaptive224",))
        # A real trajectory on a development seed. No study files required.
        with cached():
            trial=study.trial(*cls.spec[1:5],"adaptive224")
        cls.timeline=json.loads(jsonline(dict(zip(
            ("group","seed","case","stream","steps"),cls.spec[:5]),
            arms={"adaptive224":trial},packets=None)))

    def test_example_matches_measured_arm(self):
        f=fixture()
        env,calendar=world(f["seed"],f["case"],2240)
        self.assertEqual([[p.count,[p.law[s][0] for s in SITES212],
                           sorted(SITES212.index(s) for s in p.shock.blocked),
                           p.shock.pressure] for p in calendar],f["segments"])
        with cached():
            info,packet=simulate(graph=True)
        trail=self.timeline["arms"]["adaptive224"]
        h=sha256()
        for mark,event in SHORT.iter_unpack(decode(trail["actions"],2240)):
            h.update(bytes((mark&7,))+((mark>>3)&511).to_bytes(2,"little"))
        self.assertEqual(h.hexdigest(),info["action_digest"])
        self.assertEqual(packet,trail["packet224"]["joint"])
        self.assertEqual(len(packet["rules"]),2)
        self.assertEqual(json.loads(jsonline(info["summary"])),trail["summary"])
        self.assertEqual(info["after"]["S"],trail["post"]["S"])
        self.assertEqual(len(info["windows"]),len(trail["windows"]))
        for w,a,b in zip(info["windows"],trail["windows"],trail["value224"],strict=True):
            self.assertEqual(w["start"],a[0])
            self.assertEqual(list(w["evidence"]),b[6][3])
            self.assertEqual(list(w["short"]["score"]),a[6][1])
            self.assertEqual(list(w["long"]["score"]),b[7][1])
            self.assertEqual((w["short"]["end"],w["long"]["end"]),(a[0]+11,a[0]+47))

    def test_independent_ballots_and_damaged_bins(self):
        data=deepcopy(self.timeline)
        result=ledger224.replay(data)
        self.assertEqual(result["steps"],2240)
        trail=data["arms"]["adaptive224"]
        # The second window has a syntactically valid, but invented propensity.
        trail["windows"][1][4][0]+=.001
        self.assertRaises(AssertionError,ledger224.replay,data)

    def test_forged_export_rejected(self):
        data=deepcopy(self.timeline)
        data["arms"]["adaptive224"]["packet224"]["joint"]["rules"].pop()
        self.assertRaises(AssertionError,ledger224.replay,data)

    def test_all_endpoints_have_separate_specs(self):
        main=list(stats224.contrasts())
        other=list(integer224.endpoints())
        self.assertEqual(len(set(main)),76)
        self.assertEqual(main,[row[:-1] for row in other])
        for row in other:
            self.assertEqual(row[-1],stats224.FAMILIES[row[0]])

    def test_replay_scope(self):
        jobs=list(study.conditions())
        chosen=[r for r in jobs if check224.first(r)]
        self.assertEqual((len(chosen),sum(len(r[-1]) for r in chosen)),(10,120))
        self.assertEqual(sum(r[4]*len(r[-1]) for r in chosen),351920)
        counts=[(r[4],len(ledger224.targets(dict(group=r[0],case=r[2])))) for r in jobs]
        self.assertEqual(sum(n for t,n in counts),1176)
        self.assertEqual(sum(t*n for t,n in counts),2979840)


if __name__=="__main__":
    main()
