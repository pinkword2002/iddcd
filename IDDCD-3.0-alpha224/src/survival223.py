"""After the duration trial, trace whether an entire imported lineage disappeared."""
from argparse import ArgumentParser
from pathlib import Path
from unittest.mock import patch
import json

import duration223 as d
import audit_rights223 as rights
from data219 import HERE,load_rows,save_json,digest


class Survey(rights.Audit):
    def __init__(self,stream):
        super().__init__(stream)
        self.snapshots=[]
        self.extinct=None
        self.last_opening=None

    def finish(self,t,gaps):
        super().finish(t,gaps)
        if self.grant and self.grant.start==t:
            self.last_opening=t
        if t<1024:
            return
        foreign=[p for p in self.nodes.values() if p.source]
        if not foreign and self.extinct is None:
            self.extinct=t
        if self.extinct is not None and foreign:
            raise ValueError("external lineage reappeared without a parent")
        if t==1024 or t%d.BLOCK==0:
            self.snapshots.append(dict(t=t,external=len(foreign),live=sum(p.live for p in foreign),
                                       personal=len(self.nodes)-len(foreign)))


def study(root):
    panel=json.loads((root/d.OUTPUT).read_bytes())
    archive=root/d.DATA
    result=[]
    d.require(panel["lock"]==d.check() and panel["archive"]==digest(archive),"wrong source")
    for spec,entry in zip(d.specs(),load_rows(archive),strict=True):
        d.b.matches(entry,spec,panel["lock"])
        _,k,case,s,n,_=spec
        graph=Survey(s)
        arm=entry["arms"][d.b.OWN]
        with patch.object(rights,"Audit",return_value=graph),patch.object(rights,"calendar",d.calendar):
            rights.replay(k,case,n,s,arm)
        d.require([q["t"] for q in graph.snapshots]==[1024,2240,4480,6720,8960,11200],"bad boundaries")
        d.require(graph.last_opening==(arm["windows"][-1][0] if arm["windows"] else None),"clock")
        result.append(dict(seed=k,extinct_at=graph.extinct,last_window=graph.last_opening,
                           snapshots=graph.snapshots))
    return dict(source=digest(Path(__file__)),archive=digest(archive),rows=result)


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--root",type=Path,default=HERE)
    cli.add_argument("--write",action="store_true")
    options=cli.parse_args()
    report=study(options.root)
    file=options.root/"survival223.json"
    if options.write:
        save_json(file,report)
    else:
        d.require(json.loads(file.read_bytes())==report,"lineage persistence changed")
    print([(r["seed"],r["last_window"],r["extinct_at"]) for r in report["rows"]])
