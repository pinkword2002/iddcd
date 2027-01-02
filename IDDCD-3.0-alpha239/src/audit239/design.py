"""Fixed constants and file checks. No learner is loaded by this module."""
import json
from hashlib import sha256
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
CACHE = BASE / ".runtime" / "reverse239"
DATA, REPORT = ROOT / "panel.jsonl.gz", ROOT / "report.json"
PLAN, LOCK = ROOT / "protocol.json", ROOT / "seal.json"
PARENTS = ("adaptive239", "adaptive227", "rule227", "adaptive226", "anchor", "witness",
           "noupdate227", "mute227", "partial")
LEAD = PARENTS[0]
DIRECT = ("anchor", "witness", "partial")
CHANGES = ("all", "once")
ELEVATIONS = ("relief", "persist")
FUTURES = ("stable", "relapse", "third")
CASES = tuple(q+"."+f for q in ELEVATIONS for f in FUTURES)
N, ROUNDS, WARM, WAIT, OPEN = 200, 10, 1024, 20, 100
CONT = ROUNDS * (WAIT+OPEN)
SEEDS = range(33950000,33950000+N)
DEV = range(33959000,33959020)
COIN = 33959991
EXTRA_CAP = ROUNDS * OPEN * len(FUTURES)
BASE_RUNS = (WARM + ROUNDS*WAIT + EXTRA_CAP)*len(PARENTS)+EXTRA_CAP
UPSTREAM = "55a3395749140860992d50d6d8e67224550a4b9b62c33752a79778cd715e3517"
FAMILY = dict(overall=8, condition=56, local=14, mutation=70, safety=340, signal=6)
LIMIT = dict(S=.01, C=.005, D=.005, L=25, Y=12)


def guard(test, *details):
    if not test:
        raise AssertionError(details)


def key(seed):
    region = SEEDS if seed in SEEDS else DEV
    guard(seed in region,"unexpected seed")
    rng = Random(COIN+int(region is DEV))
    for _ in range(1+seed-region.start):
        stream = rng.getrandbits(64)
    return stream


def seal(path):
    h = sha256()
    with path.open("rb") as f:
        for piece in iter(lambda:f.read(1<<20),b""):
            h.update(piece)
    return h.hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def store(path,obj):
    # Fail rather than replace any recorded results.
    payload = (json.dumps(obj,indent=2,sort_keys=True,allow_nan=False,ensure_ascii=False)+"\n").encode()
    if not path.exists():
        with path.open("xb") as f:
            f.write(payload)
    guard(payload==path.read_bytes() and read(path)==obj,"unstable saved output",path)


def config():
    files=read(BASE/"audit227_lock.json")["files"]
    guard(seal(BASE/"audit227_lock.json")==UPSTREAM and
          all(seal(BASE/p)==v for p,v in files.items()),"legacy source changed")
    additional = ("rival227.py", "mass227.py")
    ours = ("__init__.py","design.py","challenger.py","run.py","replay.py",
            "analysis.py","cross.py","tests.py","protocol.md","direct.py")
    paths=sorted({*files,*additional,"audit227_lock.json",*("audit239/"+x for x in ours)})
    return dict(arms=list(PARENTS), alterations=list(CHANGES), pressures=list(ELEVATIONS),
                futures=list(FUTURES), fixed=BASE_RUNS*N, extra=EXTRA_CAP*N,
                windows=[WARM,ROUNDS,WAIT,OPEN],main=list(SEEDS),dev=list(DEV),
                coin=COIN, families=FAMILY, limits=LIMIT, files={p:seal(BASE/p) for p in paths})


def checked():
    guard(read(PLAN)==config(),"study protocol drift")
    subject=read(LOCK)
    guard(subject["protocol"]==seal(PLAN) and "mind239.py" in subject["files"] and
          all(seal(BASE/p)==h for p,h in subject["files"].items()),"subject mismatch")
    return seal(LOCK)


def quick():
    """Verify recorded artifact links. Full reproduction is deliberately separate."""
    stamp=checked()
    report=read(REPORT)
    cross=read(ROOT/"cross.json")
    direct=read(ROOT/"direct.json")
    guard(cross["data"]==report["data"]==direct["data"]==seal(DATA) and
          cross["report"]==seal(REPORT) and report["seal"]==stamp and report["protocol"]==seal(PLAN),
          "stale study output")
    guard(report["worlds"]==cross["worlds"]==N and
          N*BASE_RUNS<=report["steps"]==cross["steps"]<=N*(BASE_RUNS+EXTRA_CAP) and
          cross["confirmed"]==sum(FAMILY.values()) and
          {k:len(v) for k,v in report["tests"].items()}==FAMILY and
          report["supported"]==all(report["gates"].values()),"incomplete results")
    guard(direct["seed"]==SEEDS.start and direct["normal"]=={k:WARM+CONT for k in PARENTS}
          and direct["altered"]["steps"]==WARM+CONT and direct["matched_public_receipts_and_choices"],
          "incomplete direct check")
    return dict(report=seal(REPORT),worlds=N,steps=report["steps"],supported=report["supported"])
