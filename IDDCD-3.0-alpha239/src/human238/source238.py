"""Reconstruct the five anonymous choice cohorts from a pinned public deposit.

The fetch command is optional and explicit. No network access in audit,
raw, or aggregate-replay paths. Exact MATLAB-5 schema for one deposit only.
"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha1, sha256
from pathlib import Path
from struct import pack, unpack_from
from zlib import decompressobj
import json

BASE = Path(__file__).resolve().parent
MANIFEST = BASE / "sources238.json"
COMMIT = "15f94bc129fa92a83c1e543495d32d7be603af4f"
REPO = "mingyus/explore-exploit"
SIZES = {1:49, 2:143, 3:131, 4:16, 5:108}
PREFIXES = ("lab","mturk","nohistory_mturk","noconfirm_lab","noconfirm_mturk")


def require(ok, label):
    if not ok:
        raise ValueError(label)


def name(k,i):
    require(k in SIZES and 1 <= i <= SIZES[k],"participant range")
    task = "lab" if k in (1,4) else "Mturk"
    return f"data/Exp{k} ({task})/{PREFIXES[k-1]}{i}.mat"


def schedule(k):
    return (180 if k in (1,4) else 60)


def expected(k):
    return (1350 if k in (1,4) else 450, 7 if k in (2,3) else 6)


def items():
    m = json.loads(MANIFEST.read_bytes())
    require(m["repo"] == REPO and m["commit"] == COMMIT, "source")
    files = m["files"]
    require(len(files)==sum(SIZES.values()), "all five samples")
    for k,n in SIZES.items():
        for i in range(1,n+1):
            f = name(k,i)
            yield k,f,files[f]


def check(data,meta):
    n = len(data)
    require(0 < n == meta["size"] <= 65536, "unexpected source length")
    require(sha256(data).hexdigest()==meta["sha256"], "source digest")
    require(sha1(f"blob {n}\0".encode()+data).hexdigest()==meta["blob"],"Git blob")


def rows(data,k):
    """Only read trial, duration, day, action, reward. Omit RT and extra fields."""
    n,m = expected(k)
    require(data.startswith(b"MATLAB 5.0 MAT-file") and data[124:128]==b"\0\x01IM",
            "MATLAB5/LE")
    tag,size = unpack_from("<II",data,128)
    require(tag==15 and size==len(data)-136,"one compressed matrix")
    z = decompressobj()
    buf = z.decompress(data[136:], n*m*8+64)
    head = pack("<10I",14,48+n*m*8,6,8,6,0,5,8,n,m)
    head += pack("<I4sII",1+(4<<16),b"data",9,n*m*8)
    require(z.eof and not z.unused_data and not z.unconsumed_tail and
            len(buf)==len(head)+8*n*m and buf.startswith(head),"matrix schema")
    cols = [unpack_from(f"<{n}d",buf,len(head)+8*n*j) for j in (0,1,2,4,5)]
    for trial,total,day,action,r in zip(*cols,strict=True):
        require(1 <= trial <= schedule(k) and 5 <= total <= 10 and 1<=day<=total
                and all(x.is_integer() for x in (trial,total,day)), "trial index")
        score = round(r*10)
        require(action in (0,1) and 10<=score<=50 and abs(r*10-score)<1e-9,
                "choice or score")
        yield int(trial),int(total),int(day),int(action),score


def blocks(stream,k):
    it = iter(stream)
    counts = Counter()
    for i in range(1,schedule(k)+1):
        trial = []
        best = 0
        while not trial or len(trial)<limit:
            t,n,d,a,r = next(it)
            if not trial:
                limit=n
            require((t,n,d)==(i,limit,1+len(trial)),"nonconsecutive data")
            require(a==1 or (trial and r==best), "inconsistent return to best")
            best = max(best,r)
            trial.append((a,r))
        counts[len(trial)]+=1
        yield tuple(trial)
    require(next(it,None) is None,"trailing choices")
    require(counts=={d:schedule(k)//6 for d in range(5,11)}, "horizon allocation")


def people(root, keep_repeat=False):
    seen = {}
    duplicate = 0
    for k,f,meta in items():
        data = (root/f).read_bytes()
        check(data,meta)
        trials = tuple(blocks(rows(data,k),k))
        minimal=bytes(x for trial in trials for pair in ((0,len(trial)),*trial) for x in pair)
        fingerprint=sha256(minimal).digest()
        both=(f==name(5,54))
        if both:
            require(seen.get(fingerprint)==(name(5,52),meta["sha256"]), "expected E5 duplicate")
            duplicate+=1
        else:
            require(fingerprint not in seen, "unexpected duplicate history")
            seen[fingerprint]=(f,meta["sha256"])
        if keep_repeat or not both:
            yield k,trials
    require(duplicate==1 and len(seen)==446,"deduplication")


def audit(root):
    sessions = Counter()
    trials = Counter()
    actions = Counter()
    for k,u in people(root):
        sessions[k]+=1
        trials[k]+=len(u)
        actions[k]+=sum(len(r)-1 for r in u)
    require(sessions=={**SIZES,5:107}, "missing subjects")
    return {f"E{k}":[n,trials[k],actions[k]] for k,n in sessions.items()}


def download(root):
    """Retrieve only the pinned public files, no tokens, no overwrites."""
    from urllib.parse import quote
    from urllib.request import urlopen
    for _,f,meta in items():
        path = root/f
        if path.exists():
            check(path.read_bytes(),meta)
            continue
        url=f"https://raw.githubusercontent.com/{REPO}/{COMMIT}/"+quote(f)
        with urlopen(url,timeout=30) as stream:
            data=stream.read(65537)
        check(data,meta)
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as out:
            out.write(data)
    return audit(root)


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["fetch","audit"])
    cli.add_argument("root",type=Path)
    a=cli.parse_args()
    print((download if a.action=="fetch" else audit)(a.root))
