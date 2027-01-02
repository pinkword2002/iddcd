"""Offline audit entry points. Run with CPython 3.12 from the research directory."""
from argparse import ArgumentParser
from fractions import Fraction
from hashlib import sha256
from math import fsum, isfinite
from pathlib import Path
from subprocess import run
import json
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))


def need(ok,*what):
    if not ok:
        raise ValueError(what)


def obj(name):
    def reject(x):
        raise ValueError("nonfinite JSON value "+x)
    return json.loads((ROOT/name).read_bytes(),parse_constant=reject)


def sha(name):
    h=sha256()
    with (ROOT/name).open("rb") as f:
        for chunk in iter(lambda:f.read(1<<20),b""):
            h.update(chunk)
    return h.hexdigest()


def manifest(need_data):
    expected={}
    for line in (ROOT/"SHA256SUMS239").read_text().splitlines():
        h,k=line.split("  ",1)
        need(k not in expected and (ROOT/k).resolve().is_relative_to(ROOT),"manifest",k)
        expected[k]=h
    def names(k):
        v=(ROOT/(k+"239.in")).read_text().splitlines()
        need(v==sorted(set(v)),"non-canonical list",k)
        return set(v)
    from pack239 import INIT
    main,data=names("research"),names("data")
    # pack239 materializes two empty package markers for the zip importer.
    # The source notebook tree uses Python namespace packages instead.
    for name in INIT:
        p=ROOT/name
        need(not p.is_symlink() and (not p.exists() or p.read_bytes()==b""),"package marker",name)
    need(not main&data and set(expected)==(main|data|names("app")|{"research239.in","data239.in"})-{"SHA256SUMS239"}-INIT,
         "release has inconsistent contents")
    missing=[]
    for k,h in expected.items():
        p=ROOT/k
        if k in data and not need_data and not p.exists():
            missing.append(k)
            continue
        need(not p.is_symlink() and sha(k)==h,"missing or altered file",k)
    print("verified",len(expected)-len(missing),"files,",len(missing),"large archives not installed")
    return expected


def core():
    import bench239 as main
    import arrival239, dialogue236, fork239, teach231, transport239
    from audit239.design import checked
    from external237.plan import verify_lock
    from live234.run import check
    from kernel239 import study_id
    need(sys.flags.optimize==0,"do not disable checks with -O")
    need(study_id()==obj("core239.json")["identity"]==main.PROGRAM,"subject")
    d=dict(main=main.check(),transport=transport239.contract()[0],arrival=arrival239.check(),fork=fork239.check(),dialogue=dialogue236.contract(),
           training=teach231.contract(),live=check(),pressure=checked(),transfer=verify_lock())
    for name in ("human238/lock238.json","human238/echo_lock238.json"):
        for path,expected in obj(name)["files"].items():
            need(sha("human238/"+path)==expected,"human analysis",path)
    print("candidate",study_id(),"contracts",len(d),"+ two human analyses",flush=True)
    return d


def validate_main(seals,expected):
    import bench239 as b
    import stats239 as s
    forms=obj("results239.json")
    exact=obj("paired239.json")
    summary=obj("checked239.json")
    fresh=obj("cold239.json")
    need(summary["seal"]==fresh["seal"]==forms["study"]==exact["study"]==seals["main"] and
         summary["archive"]==expected["trials239.jsonl.gz"] and exact["subject"]==b.PROGRAM and
         exact["results"]==sha("results239.json") and
         forms["cohort"]==exact["cohort"]==sha("worlds239.jsonl.gz"),"whole cohort links")
    size=b.size()
    need(forms["totals"]==size and set(fresh["groups"])==set(size) and
         summary["cases"]==sum(v["cases"] for v in size.values())==2016 and
         summary["steps"]==sum(v["executed"] for v in size.values())==64265216 and
         sum(v["worlds"] for v in size.values())==832,"whole cohort size")
    need(forms["families"]==s.FAMILIES=={k:len(v) for k,v in forms["tests"].items()} and
         exact["total"]==sum(s.FAMILIES.values()),"comparison family size")
    deck=s.groups()
    need(forms["groups"]=={g:s.overview(x) for g,x in deck.items()},"world summaries")
    checked=0
    wins={k:0 for k in forms["tests"]}
    for family,group,arm,metric,values,unit in s.jobs(deck):
        name=group+"."+arm+"."+metric
        row=forms["tests"][family][name]
        n=len(values)
        need(row["n"]==n,"pair count",name)
        if not n:
            need(not row["passed"],"empty test passed")
            continue
        checked+=1
        need(values==row["world_sums"] and unit==row["denominator"] and
             row["family"]==s.FAMILIES[family] and row["mean"]==fsum(values)/(n*unit) and
             all(map(isfinite,values)),"wrong matched sums",name)
        scale=row["resolution"]
        a,c=row["proof"]["order"]
        pad=Fraction(1,2*scale)+Fraction(1,10**12) if scale and any(values) else Fraction(0)
        den=n*(scale or unit)
        low,high=Fraction(a,den)-pad,Fraction(c,den)+pad
        risk=family=="risk"
        cap=Fraction(str(s.LIMITS[metric])) if risk else Fraction(0)
        passed=(high<=cap) if risk else (high<cap)
        need(row["interval"]==[float(low),float(high)] and row["passed"]==passed and
             row["improved"]==(high<0) and row["excess"]==(low>cap),"decision boundary",name)
        wins[family]+=passed
    need(checked==exact["number"] and forms["passed"]==wins and
         forms["core_gate"]==all(wins[k]==s.FAMILIES[k] for k in ("primary","risk")),"main gate")
    print("frozen implementation",wins,"gate",forms["core_gate"])
    fixed=obj("calibration_grid239.json")
    items=fixed["tests"]
    need(fixed["family"]==6 and fixed["resolution"]==100 and
         set(items)==set(forms["tests"]["calibration"]),"calibration coverage")
    for k,item in items.items():
        base=forms["tests"]["calibration"][k]
        need(base["n"]==item["n"],"calibration sample",k)
        if not base["n"]:
            continue
        need(item["ranks_agree"] and item["mean"]==base["mean"] and
             item["frozen"]["interval"]==base["interval"] and
             item["fixed"]["resolution"]==100 and
             item["fixed"]["passed"]==(item["fixed"]["interval"][1]<0),
             "calibration fixed resolution",k)
    print("written calibration resolution",sum(t["fixed"]["passed"] for t in items.values() if t["n"]),
          "of 6; verdict changes",fixed["pass_changed"])


def links(seals,ex):
    arrival=obj("arrival239.json")
    need(arrival["seal"]==seals["arrival"] and arrival["horizon"]==12 and
         arrival["worlds"]==sha("arrival239_worlds.jsonl.gz"),"arrival audit")
    f=obj("forks239.json")
    for name in ("main","long"):
        need(arrival["groups"][name]["arrivals"]==f["groups"][name]["arrivals"],"arrival labels",name)
    d=obj("dialogue236.json")
    dc=obj("dialogue236_cold.json")
    need(f["seal"]==seals["fork"] and f["archive"]==ex["forks239.jsonl.gz"] and
         f["worlds"]==sha("forks239_worlds.jsonl.gz"),"same-history records")
    need(d["seal"]==dc["seal"]==seals["dialogue"] and
         d["archive"]==dc["archive"]==ex["dialogue236.jsonl.gz"] and
         d["rows"]==sha("dialogue236_worlds.jsonl.gz") and d["worlds"]==128,"dialogue links")
    da=obj("dialogue236_audit.json")
    need(da["study"]==d["seal"] and da["rows"]==d["rows"] and da["archive"]==d["archive"]
         and da["summary"]==sha("dialogue236.json") and da["matched_prefix_pairs"]==2048
         and all(sum(da["checks"][family].values())==n for family,n in
                 (("contact",28),("models",14))),"dialogue audit")
    resumed=obj("resume236.json")
    need(resumed["seal"]==d["seal"] and resumed["archive"]==d["archive"] and
         set(resumed["checks"])=={"33960089","33960090","33960110","33960111"} and
         all(v["steps"]==43392 for v in resumed["checks"].values()), "resumed worlds")
    tr=obj("live234/trace.json")
    live=obj("live234/summary.json")
    need(live["seal"]==seals["live"] and live["detail"]==tr["runs"]==sha("live234/runs.json")
         and len(tr["events"])==sum(x["count"] for x in live["rounds"]),"live links")
    for batch in live["rounds"]:
        n=str(batch["batch"])
        need(sha("live234/round"+n+".txt")==batch["queries"] and
             sha("live234/response"+n+".txt")==batch["receipt"],"transcript",n)
    a=obj("external237/results.json")
    av=obj("external237/audit.json")
    need(a["archive"]==av["archive"]==ex["external237/actions.gz"] and
         a["audit"]==sha("external237/audit.json") and a["lock"]==av["lock"]==seals["transfer"] and
         a["n"]==64 and a["contrasts"]==180,"transfer")
    t=obj("transport239_results.json")
    tc=obj("transport239_checked.json")
    need(t["seal"]==tc["seal"]==seals["transport"] and tc["source_lock"]==seals["main"] and
         t["verified"]==sha("transport239_checked.json") and
         tc["archive"]==ex["transport239.jsonl.gz"] and
         t["pairs"]==tc["compact"]==sha("transport239_pairs.jsonl.gz") and
         t["family"]==len(t["tests"])==30 and tc["paths"]==1008 and
         tc["steps"]==tc["partial"]["receipts"]==3261440,"exploratory comparator")
    r=obj("audit239/report.json")
    x=obj("audit239/cross.json")
    y=obj("audit239/direct.json")
    need(x["data"]==r["data"]==y["data"]==ex["audit239/panel.jsonl.gz"] and
         x["report"]==sha("audit239/report.json") and r["seal"]==seals["pressure"] and
         x["worlds"]==r["worlds"]==200 and x["confirmed"]==sum(r["families"].values()) and
         r["supported"]==all(r["gates"].values()),"pressure")
    print("transfer",a["transfer"],"beyond fixed prior",a["beyond_prior"],
          "competitive",a["competitive"],"independent stress",r["supported"],flush=True)


def commands(seq):
    for c in seq:
        print("running",c,flush=True)
        run([sys.executable,"-BES",*c.split()],cwd=ROOT,check=True)


def main():
    p=ArgumentParser()
    m=p.add_mutually_exclusive_group()
    for name,description in (
        ("core","frozen code and study inputs only"),
        ("tests","regression tests, induction, text, human analysis, live bridge"),
        ("quick","default: check recorded summaries and recompute paired means"),
        ("stats","recompute compact study intervals and cross-check integer ranks"),
        ("data","verify raw action tapes, physical outcomes and competing studies"),
        ("cold","repeat cold-start samples and compare with stored actions")):
        m.add_argument("--"+name,action="store_true",help=description)
    p.add_argument("--workers",type=int,default=1,choices=range(1,17))
    args=p.parse_args()
    seals=core()
    if args.core:
        return
    if args.tests:
        commands(("test239.py","synthetic239.py","arrival239.py test","review239/run.py","teach231.py check","language234/grade.py",
                  "language234/history.py","human238/test_people238.py","human238/test_echo238.py",
                  "human238/assay238.py --verify","human238/echo238.py --verify",
                  "live234/run.py replay","live234/trace.py","-m external237.run candidate"))
        return
    expected=manifest(args.data or args.cold)
    validate_main(seals,expected)
    links(seals,expected)
    more=" --workers "+str(args.workers)
    if args.data:
        commands(("check239.py"+more,"stats239.py compact","fork239.py read",
                  "arrival239.py link --source bundle","arrival239.py cross",
                  "transport239.py verify --source bundle"+more,"transport239.py score"+more,
                  "dialogue236.py verify","cross236.py --tapes","fault236.py","-m external237.verify","-m external237.stats",
                  "-m unittest audit239.tests","-m audit239.run --check",
                  "-m audit239.run --run","-m audit239.cross","-m audit239.direct"))
    if args.cold:
        commands(("bench239.py cold","dialogue236.py cold","resume236.py --workers "+str(min(4,args.workers)),
                  "-m external237.run sample","-m audit239.run --cold"))
    if args.stats:
        commands(("stats239.py score"+more,"stats239.py cross"+more,
                  "fork239.py score","arrival239.py cross","dialogue236.py score","cross236.py"))
        from calibration_grid239 import compare
        need(compare(obj("results239.json")["tests"]["calibration"])==obj("calibration_grid239.json"),
             "calibration fixed ranks changed")
    print("checks matched; a matching result can be a failed research criterion")


if __name__=="__main__":
    main()
