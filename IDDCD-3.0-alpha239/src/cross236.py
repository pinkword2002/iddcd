"""Post-study cross-check. Never imported by the subject or the frozen experiment.

Run without arguments on the research-only package. Add --tapes to check the
raw pairs against the source histories, using no dialogue236 or mass227 code.
"""
from argparse import ArgumentParser
from base64 import b64decode
from bisect import bisect_right
from collections import Counter
from functools import lru_cache
from pathlib import Path
from random import Random
from struct import Struct
import json
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from data219 import load_rows, digest
from exact227 import paired
from words234 import simple

IDS = range(33960000, 33960128)
SCENES = ("pair", "cycle", "split", "relay")
SOURCES = ("patrol", "desk")
PANELS = [s+"."+r for s in SOURCES for r in ("normal", "flip")]
ARMS = ("guided", "typed", "lexical", "rotated", "fixed", "small", "large", "receipt")
START, SWITCH, END = 1024, 1632, 2240
LEN = END-START
WIRE = Struct("<HBI")
ARCHIVE = ROOT/"dialogue236.jsonl.gz"
COMPACT = ROOT/"dialogue236_worlds.jsonl.gz"
LOCK = ROOT/"dialogue236_lock.json"
AUDIT = ROOT/"dialogue236_audit.json"


def confirm(ok, *info):
    if not ok:
        raise ValueError(info)


def obj(name):
    return json.loads((ROOT/name).read_bytes())


def units(item):
    x = item["metrics"]["S"]
    k = round(x*LEN)
    confirm(0 <= k <= LEN and x == k/LEN, "non-count S", x)
    return k


def contrasts(rows, summary):
    """Recover integer inputs and check the ranks via coefficient recurrence."""
    families = {"contact": {}, "models": {}}
    for p in PANELS:
        table = [r["panels"][p] for r in rows]
        def delta(a, b):
            return [units(r[a])-units(r[b]) for r in table]
        for a in ARMS:
            if a != "typed":
                families["contact"][p+"."+a] = delta(a,"quiet")
        for a,b in [("guided","fixed"), ("large","small"), ("large","receipt")]:
            families["models"][p+"."+a+"-"+b] = delta(a,b)
    for s in SOURCES:
        a,b = (families["models"][s+"."+q+".guided-fixed"] for q in ("flip","normal"))
        families["models"][s+".flip_effect"] = [x-y for x,y in zip(a,b,strict=True)]
    result = {}
    for name, tests in families.items():
        size = {"contact":28, "models":14}[name]
        confirm(len(tests) == size and set(tests) == set(summary[name]), "missing", name)
        tally = Counter()
        for key, series in tests.items():
            old = summary[name][key]
            independent = paired(series,LEN,size)
            confirm(old["world_sums"] == series and old["denominator"] == LEN and
                    old["proof"]["order"] == independent["order"] and
                    all(old[k] == independent[k] for k in
                        ("family","n","interval","mean","passed","worse")), "rank",key)
            tally["better" if old["passed"] else "worse" if old["worse"] else "unresolved"] += 1
        result[name] = dict(tally)
    return result


def entries(body, length):
    block = b64decode(body,validate=True)
    confirm(len(block) == length*WIRE.size, "invalid tape")
    return list(WIRE.iter_unpack(block))


def language():
    """Independently join historic readouts by the stored prompt key."""
    src = {x["text"]: x["gold"] for x in obj("language234/source.json")}
    blind = [x["text"] for x in obj("language234/blind.json")]
    guided = (ROOT/"language234/guided.txt").read_text().strip()
    confirm(guided == "".join(src[t] for t in blind) and len(guided)==120,"wrong guided order")
    ack = obj("language234/history/questions.json")
    gates = {}
    for mode, group in (("small","0.5b"),("large","1.5b")):
        rows = (ROOT/f"language234/history/new-{group}.jsonl").read_text().splitlines()
        tab = {x["key"]:(x["raw"]=="完整", x["inp"]+x["out"])
               for x in map(json.loads,rows[1:]) if x["lane"]=="P"}
        gates[mode] = [tab[z["key"]] for z in ack]
    return (guided, [simple(t) for t in blind], [x["label"] for x in ack], gates)


def index_receipts(start, ticks, tape):
    """Rebuild B's observed roles from the sites visited before each move."""
    position = start[0]
    books = [[] for _ in range(20)]
    for t, ((word,flags,_), tick) in enumerate(zip(tape,ticks,strict=True)):
        button = word & 7
        if flags & 32:
            confirm(tick[1][position] == button and position not in tick[3],"B receipt")
            books[position].append((t+1,tick[2][position]))
        if 1 <= button <= 3:
            position = tick[0][position][button-1]
    return books


def audit_world(raw, row, vocab, phases):
    from calibrate221 import calendar
    seed, case = raw["spec"][:2]
    start, ticks, *_ = calendar(seed,case,END)
    guided, lexical, ack, gates = vocab
    patrol = index_receipts(start,ticks,entries(raw["result"]["sender"],END))
    desk = [[(i+1,ticks[i][2][site]) for i in range(END)
             if (i-seed-site)%10 == 0 and site not in ticks[i][3]] for site in range(20)]
    confirm(row["observations"] == [sum(map(len,m)) for m in (patrol,desk)], "receipts",seed)
    @lru_cache(maxsize=None)
    def message(source, flip, t, site, version, role):
        # Last eligible observation obtained by a binary search, not a mutable ledger.
        book = (patrol if source=="patrol" else desk)[site]
        j = bisect_right(book,(t,5))
        rng = Random(f"IDDCD/236/speech/{seed}/{t}/{site}")
        u, v, w, conflict, phr, sent = [rng.random() for _ in range(6)]
        label = "N" if .55 <= u < .8 else "U" if u >= .8 else "Y"
        meaning = "U"
        if j and book[j-1][0] >= max(version,t-11):
            if conflict < .06:
                meaning = "C"
            else:
                answers = (book[j-1][1]==role, label=="N" or label=="U" and v<.5,
                           w < (.9 if flip and t>=SWITCH else .04))
                meaning = "Y" if sum(answers)%2 else "N"
        choices = [i for i,x in enumerate(guided) if x==meaning]
        prompts = [i for i,x in enumerate(ack) if x==label]
        return choices[int(len(choices)*sent)], prompts[int(len(prompts)*phr)]

    def check_tape(item):
        v = entries(item["actions"],LEN)
        confirm(sum(bool(f&16) for _,f,_ in v)==units(item),"S/flags",seed)
        return v
    paper = raw["result"]
    quiet = check_tape(paper["quiet"])
    for source in SOURCES:
        past = {}
        for condition in ("normal","flip"):
            p = source+"."+condition
            arms = paper["arms"][p]
            short = row["panels"][p]
            confirm(arms["guided"] == arms["typed"] and
                    paper["quiet"]["metrics"] == short["quiet"]["metrics"],"control",seed,p)
            for a in ARMS:
                d = arms[a]
                tape = check_tape(d)
                before = (tape[:SWITCH-START],[x for x in d["log"] if x[0]<SWITCH])
                if condition=="normal":
                    past[a] = before
                else:
                    confirm(past[a]==before,"effect precedes reversal",seed,p,a)
                diff = sum((u[0]&7)!=(v[0]&7) for u,v in zip(tape,quiet,strict=True))
                confirm(diff==short[a]["changed"] and short[a]["metrics"]==d["metrics"],
                        "command or metric",seed,p,a)
                tokens = agreed = 0
                for t,s,ver,k,mid,rid,heard in d["log"]:
                    confirm(message(source,condition=="flip",t,s,ver,k)==(mid,rid),
                            "speaker",seed,p,a,t)
                    code = guided[mid]
                    if a=="lexical":
                        code = lexical[mid]
                    elif a=="rotated":
                        code = guided[(mid+1)%120]
                    elif a=="receipt" and ack[rid]!="Y":
                        code = "U"
                    elif a in gates:
                        admit, cost = gates[a][rid]
                        tokens += cost
                        if not admit:
                            code = "U"
                    confirm(heard==code, "receiver",seed,p,a,t)
                    same = int(heard in ("Y","N") and (heard=="Y") == (ticks[t][2][s]==k))
                    agreed += same
                    if a=="guided":
                        q = phases[p]["before" if t<SWITCH else "after"]
                        q.update(asked=1, definite=int(heard in ("Y","N")), agrees=same)
                confirm(agreed==short[a]["correct"] and tokens==d["contact"].get("tokens",0),
                        "role agreement or token bill",seed,p,a)


def main():
    parser = ArgumentParser()
    parser.add_argument("--tapes",action="store_true")
    parser.add_argument("--record",action="store_true",help="write a new audit, never replace a file")
    args = parser.parse_args()
    if args.record and not args.tapes:
        parser.error("--record requires --tapes")
    rows = list(load_rows(COMPACT))
    report = obj("dialogue236.json")
    confirm(report["rows"]==digest(COMPACT) and report["seal"]==digest(LOCK)
            and len(rows)==len(IDS)==report["worlds"], "input links")
    for i,r in enumerate(rows):
        confirm((r["seed"],r["case"])==(IDS[i],SCENES[i%4])
                and set(r["panels"])==set(PANELS) and
                all(r["panels"][p]["quiet"]==r["panels"][PANELS[0]]["quiet"]
                    and r["panels"][p]["guided"]==r["panels"][p]["typed"] for p in PANELS),
                "unpaired or missing arm",i)
    result = dict(checks=contrasts(rows,report), study=report["seal"], rows=report["rows"],
                  archive=report["archive"], summary=digest(ROOT/"dialogue236.json"))
    if args.tapes:
        confirm(digest(ARCHIVE)==report["archive"], "tape identity")
        language_data = language()
        phases = {p:dict(before=Counter(),after=Counter()) for p in PANELS}
        for raw,r in zip(load_rows(ARCHIVE),rows,strict=True):
            confirm(raw["spec"][:2]==[r["seed"],r["case"]] and raw["seal"]==report["seal"],
                    "crossed worlds")
            audit_world(raw,r,language_data,phases)
        result.update(guided=phases,matched_prefix_pairs=len(IDS)*len(SOURCES)*len(ARMS))
        for panel, counts in phases.items():
            total = counts["before"] + counts["after"]
            g = report["panels"][panel]["guided"]
            confirm(total["asked"]==g["counts"]["asked"] and
                    total["definite"]==g["counts"]["yes"]+g["counts"]["no"] and
                    total["agrees"]==g["correct"],"event totals",panel)
    if args.record:
        with AUDIT.open("x",encoding="utf8") as f:
            json.dump(result,f,sort_keys=True,indent=2)
            f.write("\n")
    expected = obj(AUDIT)
    confirm(result==(expected if args.tapes else {k:expected[k] for k in result}), "audit drift")
    print("paired dialogue checks",result["checks"],"raw paired prefixes",result.get("matched_prefix_pairs","not checked"))


if __name__=="__main__":
    main()
