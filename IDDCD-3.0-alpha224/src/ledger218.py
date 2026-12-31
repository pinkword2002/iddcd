"""Observer-only replay. Save lossless per-step lanes for the independent audit.

The original trials are unchanged. The observer only reads a controller while
its command is pending and the environment has already produced the receipt.
"""
from argparse import ArgumentParser
from base64 import b64encode, b64decode
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch
import zlib

import bench218 as study
from bench216 import check
from prev212 import SITES212

INDEX={s:i for i,s in enumerate(SITES212)}
HERE=Path(__file__).resolve().parent
BUILDER=study.make
COST=study.check_cost


class Ledger:
    def __init__(self):
        self.agent=None
        self.batches={}

    def start(self,mode,stream):
        check(mode not in self.batches,"duplicate ledger")
        self.reads=0
        self.lanes=self.batches[mode]=[bytearray() for _ in range(4)]
        self.agent=BUILDER(mode,stream)
        return self.agent

    def observe(self,o,d,rates,cmd,tokens,r):
        loss,high=COST(o,d,rates,cmd,tokens,r)
        a=self.agent
        reads=a.queries215-self.reads
        self.reads=a.queries215
        v=a._view["offer"] if isinstance(a,study.Individual217) else None
        signal=0 if v is None else 1+int(v["kind"]=="cross")+2*int(v["chosen"])
        check(0<=reads<=7 and 0<=tokens<=256 and a.t==len(self.lanes[0]),"lane overflow")
        self.lanes[0].append(cmd)
        self.lanes[1].append(tokens & 255)
        self.lanes[2].append(high|(reads<<1)|(signal<<4)|((tokens>>8)<<7))
        self.lanes[3].append(INDEX[r.site]|(int(any(r.intake))<<5)|
                             (int(a.last["kind"]=="trial")<<6)|(int(o.ready)<<7))
        return loss,high

    def export(self,row,steps):
        result={}
        for mode,lanes in self.batches.items():
            d=row["arms"][mode]
            check(all(len(lane)==steps for lane in lanes) and
                  sha256(lanes[0]).hexdigest()==d["actions"] and
                  sha256(bytes((k>>4)&7 for k in lanes[2])).hexdigest()==d["signals"],
                  "decision ledger mismatch")
            raw=b"".join(lanes)
            result[mode]=b64encode(zlib.compress(raw,6)).decode("ascii")
        return dict(seed=row["seed"],scene=row["scene"],stream=row["stream"],arms=result)


def unpack(payload,steps):
    decoder=zlib.decompressobj()
    raw=decoder.decompress(b64decode(payload,validate=True),steps*4+1)
    check(decoder.eof and not decoder.unused_data and len(raw)==steps*4,"corrupt timeline")
    return tuple(raw[i*steps:(i+1)*steps] for i in range(4))


def replay(job):
    log=Ledger()
    with ExitStack() as stack:
        stack.enter_context(patch.object(study,"make",log.start))
        stack.enter_context(patch.object(study,"check_cost",log.observe))
        row=study.run(job)
    return row,log.export(row,10000 if job[-1] else 1024)


def main():
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=3)
    p.add_argument("--long",action="store_true")
    p.add_argument("--out",type=Path,required=True,help="a separate replay directory")
    opt=p.parse_args()
    if opt.out.resolve()==HERE:
        p.error("replay to a different folder so that the original study cannot be overwritten")
    opt.out.mkdir(exist_ok=True,parents=True)
    name="longrun218" if opt.long else "main218"
    jobs=study.jobs(opt.long)
    rows=[]
    ledger=opt.out/("ledger_"+name+".jsonl")
    with ProcessPoolExecutor(max_workers=opt.jobs) as pool, ledger.open("w") as f:
        for k,(row,record) in enumerate(pool.map(replay,jobs),1):
            rows.append(row)
            f.write(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n")
            if k%5==0:
                f.flush()
                print("recorded",name,k,len(jobs),flush=True)
    result=study.summarize(rows,opt.long)
    study.save(opt.out,name,rows,result)
    # All trajectory data must also agree with non-instrumented trials when present.
    for ext in (".jsonl",".json"):
        reference=HERE/(name+ext)
        if reference.exists():
            check(reference.read_bytes()==(opt.out/reference.name).read_bytes(),
                  "instrumentation changed the experiment",name)
    print("recorded",name,result["actions"])


if __name__=="__main__":
    main()
