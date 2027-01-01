"""Optional offline execution cache. Reuse only immutable, simulator-generated signals.

Keep the entire original input and its pure validated result alive. Object identity is
required even on equal values. No table can answer a different observation, supply
a simulator label, bypass a decision or share a model's private state.
"""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from time import process_time_ns
from unittest.mock import patch
import json
import platform

import prev212 as source
from bench221 import frozen,simulate,STUDY
from check218 import require
from data219 import HERE,digest,save_json,jsonline


def reuse(op):
    memory={}
    def lookup(x):
        key=id(x)
        prior=memory.get(key)
        if prior is not None and prior[0] is x:
            return prior[1]
        result=op(x)
        # Both decoders validate each sample. Never store a mutable sample.
        if len(memory)<1536 and type(x) is tuple and all(type(v) is int or
            (type(v) is tuple and all(type(c) is int for c in v)) for v in x):
            memory[key]=(x,result)
        return result
    return lookup


image=reuse(source.image200)
audio=reuse(source.audio200)


@contextmanager
def cached():
    with patch.object(source,"image200",image),patch.object(source,"audio200",audio):
        yield


def fingerprint():
    return dict(official=frozen(),cache=digest(HERE/"signals221.py"),
          python=platform.python_version(),implementation=platform.python_implementation())


def domain():
    h=sha256()
    n=0
    for bit in range(2):
        for hard in (False,True):
            for i in range(384):
                for seq,original,mem in ((source._image212,source.image200,image),
                                         (source._wave212,source.audio200,audio)):
                    x=seq(bit,i,hard)
                    value=original(x)
                    require(value==mem(x)==mem(x),"unexpected sensory response")
                    h.update(jsonline(value).encode())
                    n+=1
    return dict(inputs=n,sha256=h.hexdigest())


def probe(name,spec):
    # Two runs per execution method. Compare full, unrounded records.
    measurements=[]
    expected=None
    for active in (False, True, True, False):
        begin=process_time_ns()
        if active:
            with cached():
                data=simulate(spec)
        else:
            data=simulate(spec)
        duration=process_time_ns()-begin
        body=jsonline(data).encode()
        if expected is None:
            expected=body
        require(body==expected,"different decision or ledger",name,active)
        measurements.append(duration)
    a,b,c,d=measurements
    return dict(name=name,case=spec[1],seed=spec[0],stream=spec[2],steps=spec[3],
          arms=spec[4],record=sha256(expected).hexdigest(),cpu_ns=measurements,
          saving=1.-(b+c)/(a+d))


def validate():
    trials=[]
    area=domain()
    for i,(name,scene) in enumerate((("matrix","wide48"),("retention","patch"),
                                      ("sustained","renewal"))):
        spec=(32100069+i,scene,2170120+i,3600,STUDY[name][-1])
        row=probe(name,spec)
        print(name,len(row["arms"]),round(row["saving"],4),flush=True)
        trials.append(row)
    times=[sum(r["cpu_ns"][i] for r in trials) for i in range(4)]
    result=dict(inputs=fingerprint(),domain=area,trials=trials,
          total=sum(r["steps"]*4*len(r["arms"]) for r in trials),
          speed_saving=1.-(times[1]+times[2])/(times[0]+times[3]))
    return result


def check(folder=HERE):
    data=json.loads((folder/"signals221.json").read_bytes())
    require(data["inputs"]==fingerprint() and data["domain"]["inputs"]==3072 and
        data["total"]==576000 and data["speed_saving"]>0 and
        [r["name"] for r in data["trials"]]==list(STUDY) and
        all(tuple(r["arms"])==STUDY[r["name"]][-1] and r["steps"]==3600
              for r in data["trials"]),"unexpected or unverified runtime")
    return data


if __name__=="__main__":
    from argparse import ArgumentParser
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    if args.check:
        saved=check(args.out)
        test=validate()
        compare=lambda d: (d["inputs"],d["domain"],[a["record"] for a in d["trials"]])
        require(compare(saved)==compare(test),"different sensory equivalence")
    else:
        result=validate()
        require(not (args.out/"signals221.json").exists(),"use --check or a fresh directory")
        save_json(args.out/"signals221.json",result)
        print(result["total"],result["speed_saving"])
