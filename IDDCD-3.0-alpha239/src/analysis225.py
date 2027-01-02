"""Statistical primitives for the three prospective Alpha 225 archives."""
from statistics import fmean
from data219 import HERE, digest, jsonline, save_json
from stats220 import paired,resamples
from stats223 import integer_pair
from check218 import require
from horizon224 import unpack
import json


def finalize(file,data,write):
    path=HERE/file
    if write:
        save_json(path,data)
    require(path.is_file() and jsonline(data)==jsonline(json.loads(path.read_bytes())),
            "results not identical",path)
    print(file,digest(path),flush=True)


def frac(x,n):
    return x/n if n else None


def average(rows):
    return {k:fmean(row[k] for row in rows) for k in rows[0]}


def rates(counts):
    return dict((k,frac(x,counts["total"])) for k,x in counts.items() if k!="total")


def count_of(x,n):
    q=x*n
    require(abs(q-round(q))<1e-8,"noninteger outcome")
    return round(q)


def movement(left,right,n):
    """Only actual command codes matter for the count of changed actions."""
    if left==right:
        return dict(paths=1,mask_paths=0,command_paths=0,cost_paths=0,flags_paths=0,
                    mask_steps=0,command_steps=0,cost_steps=0,flags_steps=0)
    m=c=k=f=0
    for (a,b,u),(d,e,v) in zip(unpack(left,n),unpack(right,n),strict=True):
        m+=u!=v
        c+=(a&7)!=(d&7)
        k+=(a>>3)!=(d>>3)
        f+=b!=e
    return dict(paths=1,mask_paths=int(bool(m)),command_paths=int(bool(c)),
                cost_paths=int(bool(k)),flags_paths=int(bool(f)),mask_steps=m,
                command_steps=c,cost_steps=k,flags_steps=f)


def inference(ids,changes,unit,draw,family,*,margin=0.,strict=True):
    """unit=None means real-valued data. Otherwise changes are integer counts."""
    require(len(ids)==len(set(ids))==len(changes)>0,"paired identifiers")
    if unit is None:
        out=paired(changes,draw,family,margin,strict=strict)
        unit=1
    else:
        out=integer_pair(changes,unit,draw,family,margin,strict)
    best=min(changes)
    worst=max(changes)
    out.update(family=family,n=len(ids),min=best/unit,max=worst/unit,
               best_seed=ids[changes.index(best)],worst_seed=ids[changes.index(worst)])
    return out


def table(rows,scale=100):
    for name,d in rows.items():
        if not d or "mean" not in d:
            print(name,"not identifiable")
            continue
        print(name,*(round(scale*x,6) for x in [d["mean"],*d["interval"]]),
              d["lower"],d["equal"],d["higher"],"pass" if d["passed"] else "-")
