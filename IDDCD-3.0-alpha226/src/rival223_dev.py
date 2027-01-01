"""Development only. Compare two thresholds for the cumulative predictive advantage."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
from statistics import fmean
from unittest.mock import patch
from random import Random
import bench222 as b
from data219 import HERE,save_json,digest,jsonline
from signals221 import cached
from rival223 import Rival223


def run():
    result=[]
    rng=Random("223/dev/selector")
    for seed in range(32380000,32380002):
        stream=rng.getrandbits(64)
        for case in ("pair","cycle","split","relay"):
            rows={}
            with cached():
                for mode in (b.OWN,b.NATIVE,.0,.75):
                    if isinstance(mode,str):
                        r=b.trial(seed,case,stream,2240,mode)
                        meter={}
                    else:
                        agent=Rival223(stream=stream)
                        agent.network222.prior=mode
                        with patch.object(b,"make",return_value=agent):
                            r=b.trial(seed,case,stream,2240,b.OWN)
                        meter=agent.meter223()
                    rows[str(mode)]=dict(S=r["post"]["S"],meter=meter)
            result.append(dict(k=seed,case=case,stream=stream,agents=rows))
            print(seed,case, [round(v["S"],4) for v in rows.values()], flush=True)
    return dict(means={m:fmean(r["agents"][m]["S"] for r in result) for m in rows},
                steps=len(result)*len(rows)*2240,rows=result,source=digest(HERE/"rival223.py"))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",type=Path)
    opt=p.parse_args()
    d=run()
    reference=json.loads((HERE/"rival223_dev.json").read_text())
    # Both arms explicitly set the threshold. Only its constructor default
    # changed between this pilot and the final benchmark.
    pilot=(HERE/"rival223.py").read_bytes().replace(b"prior = .0",b"prior = .75")
    if reference["source"]!=sha256(pilot).hexdigest() or dict(reference,source=d["source"])!=d:
        raise ValueError("pilot evidence changed")
    if opt.out:
        if opt.out.exists():
            raise ValueError("use an unused file")
        save_json(opt.out,d)
    print(jsonline(d["means"]))
