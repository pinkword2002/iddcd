"""Check every display field against actual intervention paths for a small sample."""
from base64 import b64decode
from copy import deepcopy
from itertools import islice
from statistics import fmean
from unittest import TestCase,main

from data219 import load_rows
from horizon224 import archive,unpack
from play224 import records,WIRE,TEMPLATE,TAG


class Viewer(TestCase):
    @classmethod
    def setUpClass(cls):
        rows=load_rows(archive(224))
        cls.paths=list(islice(rows,4))
        rows.close()

    def test_trajectory_labels_and_prices(self):
        display=records(self.paths,development=True)
        windows=iter(display["forks"])
        for row in self.paths:
            events={k:(ids,p,z) for k,ids,p,z,_ in row["path"]["events"]}
            for choice in row["forks"]:
                w=next(windows)
                self.assertEqual((w["w"],w["s"],w["step"]),(row["seed"],row["scene"],choice["at"]+1))
                self.assertEqual((w["ids"],w["p"],w["z"]),events[choice["at"]])
                for z,branch in choice["paths"].items():
                    i,means=w["b"][z]
                    self.assertEqual(means,branch["means"])
                    wire=list(WIRE.iter_unpack(b64decode(display["paths"][i],validate=True)))
                    log=unpack(branch["log"],192)
                    loss=[]
                    for record,raw in zip(wire,log,strict=True):
                        self.assertEqual(record[:2],raw[:2])
                        gaps=[x/65535 for x in record[2:-1]]
                        # The stored severity bit is exact even at the quantization boundary.
                        self.assertEqual(len(gaps),5)
                        self.assertTrue((max(gaps)>=.75-1/65535) if raw[1]&16 else
                                        (max(gaps)<=.75+1/65535))
                        if max(gaps)<1.-1/65535:
                            loss.append(.25*fmean(gaps)+.35*max(gaps)+.30*bool(raw[1]&16))
                        else:
                            loss.append(None)
                    for n,x in zip((12,48,192),means,strict=True):
                        self.assertLessEqual(abs(wire[n-1][-1]/65535-x),.5/65535)
                        if None not in loss[:n]:
                            self.assertLess(abs(fmean(loss[:n])-x),.5/65535)
        self.assertIsNone(next(windows,None))

    def test_missing_or_altered_path(self):
        for kind in ("missing","cost","date"):
            rows=deepcopy(self.paths[:1])
            trial=rows[0]["forks"][0]
            if kind=="missing":
                trial["paths"].popitem()
            elif kind=="cost":
                next(iter(trial["paths"].values()))["means"][0]+=.001
            else:
                trial["at"]+=1
            self.assertRaises(AssertionError,records,rows,True)

    def test_standalone_source(self):
        source=TEMPLATE.read_text()
        self.assertEqual(source.count(TAG),1)
        self.assertIn("default-src 'none'",source)
        for invalid in ("fetch(","XMLHttpRequest","localStorage","<script src=","https://"):
            self.assertNotIn(invalid,source)


if __name__=="__main__":
    main()
