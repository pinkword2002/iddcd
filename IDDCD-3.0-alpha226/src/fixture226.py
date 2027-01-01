"""Regenerate the portable development episode."""
from argparse import ArgumentParser
from data219 import HERE,jsonline,atomic,digest
from calendar226 import episodes
from prev212 import Habitat212
from scenarios221 import SITE


def make(seed,stream):
    schedule=episodes(seed,Habitat212(seed,"pristine").law.copy())
    out=[]
    for segment in schedule:
        row=[segment.count,[segment.law[s][0] for s in SITE],
             sorted(SITE[s] for s in segment.shock.blocked),segment.shock.pressure]
        out.append(row)
    return dict(seed=seed,case="SL",stream=stream,segments=out)


def build(write=False):
    file=HERE/"example_world226.json"
    data=make(32600201,32600208)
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
