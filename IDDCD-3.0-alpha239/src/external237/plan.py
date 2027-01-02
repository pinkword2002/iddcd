"""Fixed public configuration. No controller imports."""
from hashlib import sha256
from pathlib import Path
from random import Random
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".runtime" / "external237"
DATA = HERE / "Bikeshare.csv"
SOURCE_SHA = "ac6950ae6f11efcc69c29d6bb13e8881c001e27d36434660d59444a1414f712c"
CUT = 1024
FIRST = 33970000
N = 64
DEV = 33979000
# Daily ordinals 1…365. First hour inclusive, end hour exclusive.
SLICES = {"weather": (45*24,141*24), "earlier": (141*24,253*24), "later": (253*24,365*24)}
TASKS = ("pair","third")
ARMS = ("retain","reset","graph","clock","fixed","shift","adaptive227","rule227","witness","anchor","plain")
LIMITS = dict(S=.010,C=.005,D=.005,L=25,Y=12,miss=.010)
LOCK = HERE / "frozen.json"
ARCHIVE = HERE / "actions.gz"
SUMMARY = HERE / "results.json"
AUDIT = HERE / "audit.json"


def slot(sid):
    return ("earlier","later")[Random(f"IDDCD/237/window/{sid}").getrandbits(1)]


def bounds(task,sid,dev=False):
    return (0,45*24) if dev else SLICES[task if task=="weather" else slot(sid)]


def draw(seed, task):
    # A fresh receiver map and RNG. Both counterfactual target arms start identically.
    sid = seed if task=="weather" else seed+100
    return sid,Random(f"IDDCD/237/{sid}/stream").getrandbits(64)


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(",",":"),allow_nan=False).encode("utf8")


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def save(p,x):
    p.write_text(json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf8")


def verify_lock():
    for f,h in json.loads(LOCK.read_bytes())["files"].items():
        if digest(ROOT/f)!=h:
            raise ValueError(f"file changed after freeze: {f}")
    return digest(LOCK)
