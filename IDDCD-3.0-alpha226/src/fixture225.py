"""Regenerate the two portable, disjoint development episodes."""
from argparse import ArgumentParser
from data219 import HERE,jsonline,atomic,digest
from calibrate221 import world
from scenarios221 import SITE


def make(seed,case,stream):
    w,schedule=world(seed,case,2240)
    out=[]
    for segment in schedule:
        row=[segment.count,[segment.law[s][0] for s in SITE],
             sorted(SITE[s] for s in segment.shock.blocked),segment.shock.pressure]
        out.append(row)
    return dict(seed=seed,case=case,stream=stream,segments=out)


def build(write=False):
    file=HERE/"example_world225.json"
    data=dict(donor=make(32500031,"pair",32500031),receiver=make(32500097,"cycle",9911))
    encoded=(jsonline(data)+"\n").encode("utf8")
    if write:
        atomic(file,lambda out:out.write(encoded))
    if file.read_bytes()!=encoded:
        raise ValueError("wrong portable episode")
    return digest(file)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--write",action="store_true")
    print(build(p.parse_args().write))
