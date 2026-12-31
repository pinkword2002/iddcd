"""Paired, descriptive harm transitions. Count actual severe ticks, including ties."""
from argparse import ArgumentParser
from base64 import b64decode
from itertools import groupby
from pathlib import Path
from zlib import decompress
import json

from data219 import HERE, digest, load_rows, save_json

CASES = ("cycle", "relay")
FIRST = 32330000
LENGTH = 2240
N = 40
TOTAL = len(CASES)*LENGTH
METHODS = ("blank", "filtered", "legacy", "sample", "tight", "placebo")


def check(ok, tag):
    if not ok:
        raise ValueError(tag)


def same(record):
    raw = decompress(b64decode(record["actions"], validate=True))
    check(len(raw) == 3*LENGTH, "wrong length")
    ticks = sum((x >> 4) & 1 for x in raw[2::3])
    post = record["post"]
    check(post["n"] == LENGTH and ticks/LENGTH == post["S"], "wrong endpoint")
    return ticks, bytes(x & 7 for x in raw[::3])


def inspect(k, rows):
    check(tuple(r["case"] for r in rows) == CASES, "imbalanced pair")
    check(all(r["steps"] == LENGTH and r["seed"] == k for r in rows), "wrong horizon")
    packet = rows[0]["packets"]
    check(packet == rows[1]["packets"] and set(packet) == set(METHODS), "different packet")
    counts = {m:len(packet[m]["rules"]) for m in METHODS}
    check(not counts["blank"] and counts["filtered"] == counts["sample"] <= counts["legacy"]
          and counts["tight"] == counts["placebo"] <= counts["filtered"], "unmatched counts")
    scores = {}
    for m in METHODS:
        scores[m] = [same(r["arms"][m]) for r in rows]
        for r in rows:
            before = r["arms"][m]["cut"]
            check(before["imported"] == counts[m] and not before["live"], "imported decisions")
    equiv = {m:packet[m] == packet["filtered"] for m in METHODS}
    ticks = {m:[v[0] for v in data] for m,data in scores.items()}
    matches = {m:[v[1] == scores["filtered"][j][1] for j,v in enumerate(data)]
               for m,data in scores.items()}
    check(all((not equiv[m]) or (all(matches[m]) and ticks[m] == ticks["filtered"])
              for m in METHODS), "equal input mismatch")
    return dict(recipient=k, donor=k-FIRST+32310000, rules=counts, severe=ticks,
                same_packet=equiv, same_commands=matches)


def harms(x, y, level):
    """Rows are the reference, columns are the filtered policy."""
    check(len(x) == len(y) and len(x) > 0, "length mismatch")
    old = [a*100 > level*TOTAL for a in x]
    new = [b*100 > level*TOTAL for b in y]
    categories = [(int(a)*2 + int(b)) for a,b in zip(old,new,strict=True)]
    return dict(neither=categories.count(0), introduced=categories.count(1),
                removed=categories.count(2), persisted=categories.count(3),
                reduced_but_persisted=sum(v==3 and a>b for v,a,b in zip(categories,x,y,strict=True)))


def terms(x):
    plus = sum(max(0,v) for v in x)
    minus = sum(min(0,v) for v in x)
    check(plus+minus == sum(x), "broken sums")
    return dict(loss_steps=plus, saved_steps=-minus, net_steps=plus+minus,
                average_pp=(plus+minus)*100/(len(x)*TOTAL),
                better=sum(a<0 for a in x), tied=x.count(0), worse=sum(a>0 for a in x))


def diagnose(panel, baseline):
    def effect(m, item):
        return sum(item["severe"][m])-sum(item["severe"]["blank"])
    x = [effect(baseline,t) for t in panel]
    y = [effect("filtered",t) for t in panel]
    delta = [v-u for u,v in zip(x,y,strict=True)]
    def opposite(t):
        inputs=t["severe"]
        a,b = (v-u for u,v in zip(inputs[baseline], inputs["filtered"], strict=True))
        return a*b < 0
    return dict(reference_minus_blank=terms(x), filtered_minus_blank=terms(y),
                filtered_minus_reference=terms(delta),
                opposite_by_case=sum(map(opposite,panel)), identical_input=sum(r["same_packet"][baseline] for r in panel),
                identical_action_pairs=sum(all(r["same_commands"][baseline]) for r in panel),
                any_harm=harms(x,y,0), above_one_pp=harms(x,y,1))


def run(root):
    data = root/"runs223.jsonl.gz"
    target = root/"results223.json"
    stats = json.loads(target.read_bytes())
    check(digest(data)==stats["archive"], "wrong archive")
    rows = (r for r in load_rows(data) if r["group"]=="transfer")
    panel = [inspect(k,list(items)) for k,items in groupby(rows, key=lambda v:v["seed"])]
    check([r["recipient"] for r in panel] == list(range(FIRST,FIRST+N)), "wrong recipients")
    reports = {}
    for m in ("legacy", "sample", "blank"):
        detail = diagnose(panel,m)
        base = stats["transfer"][m]
        d = detail["filtered_minus_reference"]
        check((d["better"],d["tied"],d["worse"]) == (base["lower"],base["equal"],base["higher"])
              and d["net_steps"]/(N*TOTAL)==base["mean"], "comparison changed")
        check(detail["identical_input"] == stats["packets"][m]["same_as_filtered"] and
              sum(sum(r["same_commands"][m]) for r in panel)==stats["transfer_changes"][m]["same_commands"],
              "packet history changed")
        if m!="blank":
            reports[m]=detail
    return dict(archive=digest(data), stats=digest(target), script=digest(Path(__file__)),
                plan=digest(HERE/"risk_plan223.md"), steps_per_pair=TOTAL, cases=list(CASES),
                pairs=N, comparisons=reports, rows=panel)


if __name__=="__main__":
    parser = ArgumentParser()
    parser.add_argument("--root",type=Path,default=HERE)
    parser.add_argument("--save",type=Path)
    args = parser.parse_args()
    report = run(args.root)
    if args.save:
        save_json(args.save,report)
    else:
        check(report==json.loads((args.root/"risk223.json").read_bytes()), "risk transitions changed")
    print(json.dumps(report["comparisons"],indent=2))
