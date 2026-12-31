"""Build an offline display of the actual permissions on the fixed example, no external services."""
from argparse import ArgumentParser
from pathlib import Path

from example223 import simulate
from data219 import HERE,jsonline,digest


def build():
    records=[]
    nodes={}
    def capture(frame):
        for i,meta in frame["info"].items():
            if nodes.setdefault(i,meta)!=meta:
                raise RuntimeError("reassigned node or changed ancestry")
        d=frame["new"]
        if frame["t"]!=len(records)+1 or (records and frame["old"]!=records[-1][7]):
            raise RuntimeError("missing history")
        records.append([frame["cmd"],frame["tokens"],frame["site"],frame["route"],frame["guard"],
            frame["window"],frame["suspended"],d,frame["six"],frame["credit"],frame["pair"],
            [[uid,mask] for uid,mask,_ in frame["rights"]],frame["grant"],frame["prob"],frame["z"],
            frame["intake"]])
        if frame["t"]==1:
            initial.extend(frame["old"])
    initial=[]
    result,_=simulate(observe=capture)
    if result["action_digest"]!="c4c63f6573e4fdc42935bd9ca251b92209efae2ade95695a6d7b80a68222d9de":
        raise RuntimeError("unexpected example")
    for r in records:
        for pos in (7,8,9,13,15):
            if r[pos] is not None:
                r[pos]=[round(x,6) if type(x) is float else x for x in r[pos]]
    return dict(data=records,nodes=nodes,first=initial,result=result)


def render():
    template=(HERE/"player223.template.html").read_text()
    value=jsonline(build()).replace("<",r"\u003c")
    return template.replace("{{TRACES}}",value)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE.parent/"IDDCD-3.0-Alpha-223-replay.html")
    p.add_argument("--check",action="store_true")
    opt=p.parse_args()
    page=render()
    if opt.check:
        if opt.out.read_text()!=page:
            raise RuntimeError("playback mismatch")
    else:
        opt.out.write_text(page)
    print(opt.out,digest(opt.out))
