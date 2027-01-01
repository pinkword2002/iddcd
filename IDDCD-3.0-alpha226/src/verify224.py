"""One-command checks. All default checks use CPython 3.12 and its standard library."""
from argparse import ArgumentParser
from collections import Counter
import re
import sys
import subprocess

import bench224 as b
from check218 import require
from data219 import HERE,load_rows,jsonline,digest
from kernel224 import study_id
from verify222 import files_ok,read
from verify223 import core as previous

INDEX=HERE/"indexes224.sha256"


def run(*args):
    print("checking",*args,flush=True)
    subprocess.run([sys.executable,"-BES",*args],cwd=HERE,check=True)


def core():
    import horizon224 as h
    import birth224
    import handoff224
    import horizon224_tail as tail
    import horizon224_growth as growth
    import audit224 as audit
    import audit224_sync as alignment
    import priority224 as ranking
    import prospect224 as forecast
    import rival224_study as competitor
    previous()
    main=b.verify_lock()
    require(main=="d61237cb40584169e8df1cf0502eac884e45f3e4b013f9c95b99807d10729da4","main contract")
    require(forecast.check()=="88d91c08c4bbbf66e253937d7529b637781cc629d7a75c948002cbccc88376df",
            "transfer forecast")
    require(ranking.check()=="108bef8f99094314292b940cd7f9ebff7ea690ebf3ed7c9b7729f5ae6962ad3f",
            "priority contract")
    require(handoff224.check()=="db11b3e4ad848cedccbfe71d03374aab530ef3b8814451751b77ac47cc8f00aa",
            "matched-history contract")
    require(birth224.check()=="be14aef1a253948c259194abae51ac3f4b3256e762bfecd00f7c811a03841770",
            "birth prediction contract")
    for version in (223,224):
        h.check(version)
    alignment.stamp()
    audit.stamp()
    competitor.verify_lock()
    tail.lock()
    growth.lock()
    require((HERE/"runtime224.mmd").read_text().strip() in (HERE/"model224.md").read_text(),
            "outdated diagram")
    trials=b.size()
    require([sum(v[key] for v in trials.values()) for key in ("rows","runs","steps")]==
            [696,8648,21529600],"study sizes")
    print("224 contracts and installed policy",study_id(),flush=True)


def previous_interventions():
    import horizon224 as h
    import horizon224_tail as tail
    import horizon224_growth as growth
    import audit224 as audit
    import rival224_study as competitor
    for version in (223,224):
        report=read(f"horizon224_v{version}.json")
        require(report["archive"]==digest(h.archive(version)) and report["lock"]==h.check(version)
            and report["seeds"]==48 and report["scenes"]==2 and report["factual_steps"]==215040
            and report["branch_steps"]==192*report["paths"],"intervention study",version)
    delay=read("horizon224_tail.json")
    require(delay["archive"]==report["archive"] and delay["worlds"]==48 and
           delay["lock"]==tail.lock(),"disjoint extrapolation")
    g=read("horizon224_growth.json")
    require(g["archive"]==digest(HERE/"horizon224_growth.jsonl.gz") and g["lock"]==growth.lock() and
            g["worlds"]==48 and g["scenes"]==96 and g["counts"]["executed"]==182292,"child audit")
    a=read("audit224.json")
    q=read("audit224_scope.json")
    v=read("audit224_trace.json")
    require(a["candidate"]==v["controller"]==audit.stamp() and
            a["sha256"]==q["source"]==digest(HERE/"audit224.jsonl.gz") and
            q["lock"]==digest(HERE/"audit224_scope_lock.json") and
            v["script"]==digest(HERE/"audit224_trace.py") and
            v["scope"]==digest(HERE/"audit224_scope.json") and
            a["results"]["totals"]["steps"]==1130496 and v["totals"]["cases"]==7,
            "independent stress study")
    r=read("rival224.json")
    path=read("rival224_path.json")
    cpu=read("rival224_cost.json")
    require(r["lock"]==competitor.verify_lock()==cpu["lock"]==path["primary"] and
            r["archive"]==digest(HERE/"rival224.jsonl.gz")==cpu["archive"]==path["archive"] and
            r["worlds"]==40 and r["audited"]["steps"]==1792000,"independent rival")
    gates=read("rival224_verified.json")
    require(gates["steps"]==r["audited"]["steps"] and gates["independent_intervals"]==6 and
            gates["branches"]==400 and gates["reconstructed_gates"]==5727015,"independent rival filters")
    print("long-horizon, growth, reversal and duration archives matched",flush=True)


def secondary():
    import priority224 as ranking
    import prospect224 as prospect
    import audit224_sync as aligned
    import sdk224,cost224,birth224,handoff224
    recovery=read("recovery224.json")
    require(recovery["study"]==study_id() and recovery["source"]==digest(HERE/"recovery224.py")
        and len(recovery["incidents"])==5 and recovery["actual_effects"]==recovery["full_replay"]==
        recovery["steps"]==1134 and all(x["delayed"]>0 for x in recovery["incidents"]),"recovery")
    sdk224.verify(read("sdk224.json"))
    cost224.verify()
    prior=read("priority224.json")
    count=prior["coverage"]
    require(prior["lock"]==ranking.check() and prior["archive"]==digest(ranking.DATA) and
        count["records"]==96 and count["opportunities"]==192 and
        count["physical_steps"]==96*2240+count["branches"]*192 and
        set(prior["results"])=={"12","48","192"} and len(prior["windows"])==48,"matched voting")
    matched=read("handoff224.json")
    require(matched["lock"]==handoff224.check() and matched["archive"]==digest(handoff224.DATA) and
            matched["steps"]==565248 and len(matched["by_world"])==matched["worlds"]==96 and
            len(matched["tests"])==4,"post-primary rule intervention")
    child=read("birth224.json")
    c=child["coverage"]
    require(child["lock"]==birth224.check() and child["archive"]==digest(birth224.DATA) and
            c["scenes"]==128 and c["worlds"]==64 and
            c["executed_steps"]==128*2240*2+c["branches"]*192 and
            c["physical_steps"]==128*2240+c["branches"]*192 and
            c["born"]==c["never"]+c["too_late"]+c["tested"] and
            len(child["items"])==64 and len(child["tests"])==4 and
            sum(len(a) for g in child["items"].values() for a in g)==c["tested"],
            "birth prediction coverage")
    alarm=read("prospect224.json")
    require(alarm["lock"]==prospect.check() and alarm["archive"]==digest(prospect.DATA) and
            alarm["steps"]==1075200 and len(alarm["per_pair"])==sum(alarm["confusion"].values())==96,
            "transfer admission")
    sync=read(aligned.OUTPUT)
    require(sync["lock"]==aligned.stamp() and sync["raw"]==digest(HERE/aligned.DATA)
            and sync["results"]["steps"]==282624,"withdrawal matching")
    print("birth prediction, warning, vote sharing, aligned withdrawal, clocks and integration matched",flush=True)


def local_links():
    for path in HERE.glob("*224*.md"):
        for link in re.findall(r"\[[^]\n]+\]\(([^)\n ]+)\)",path.read_text()):
            if not link.startswith(("http:","https:","#")):
                name=link.split("#")[0]
                require((HERE/name).is_file() and (HERE/name).resolve().is_relative_to(HERE),
                        "missing internal link",path.name,name)


def quick():
    import table224
    import integer224
    import stats224
    manifest=HERE/"SHA256SUMS224"
    if manifest.exists():
        names=files_ok(manifest)
        require(INDEX.name in names and "runs224.jsonl.gz" in names and "verify224.py" in names,
                "release incomplete")
        print("distribution members",len(names),flush=True)
    names=files_ok(INDEX)
    expect={x.name for x in HERE.glob("*224*") if x.is_file() and
            x.name not in (INDEX.name,manifest.name) and x.suffix in {".py",".md",".mmd",".html",".json",".gz"}}
    require(names<=expect and {"verify224.py","runs224.jsonl.gz","kernel224.py","results224.json",
        "Alpha-224-notes.md","model224.md","comparison224.md","README224.md"}<=names,"incomplete index")
    local_links()
    previous_interventions()
    secondary()
    result=read("results224.json")
    physics=read("physics224.json")
    independent=read("integer224.json")
    trace=read("ledger224.json")
    require(result["archive"]==physics["archive"]==trace["archive"]==independent["archive"]==
            digest(b.DATA) and physics["id"]==result["lock"]==b.verify_lock(),"different archive")
    require(independent["stats"]==digest(HERE/"results224.json") and independent["count"]==
            len(result["contrasts"])==76,"statistical check")
    trials=physics["results"]
    require([trials[k] for k in ("rows","trajectories","physical_steps","policy_rows",
        "policy_trials","policy_steps")]==[696,8648,21529600,10,120,351920],"independent replay")
    require(trace["metrics"]["paths"]==1176 and trace["metrics"]["steps"]==2979840,"ballot replay")
    extra=read("export_check224.json")
    require(extra["script"]==digest(HERE/"export_check224.py") and
            extra["total"]["donors"]==len(extra["worlds"])==96 and
            extra["total"]["identical"]==result["migration"]["packets"]["positive"]["same_as_joint"]
            and extra["total"]["alone"]+extra["total"]["added"]==
            result["migration"]["packets"]["joint"]["rules"],"export trace")
    require(result["families"]==stats224.FAMILIES and
            Counter(independent["passes"])==Counter(result["claims"]["passes"]),"registered families")
    for v,s in zip(result["contrasts"],integer224.endpoints(),strict=True):
        require(tuple(v[f] for f in ("family","cohort","first","second","metric"))==s[:-1]
            and v["lower"]+v["higher"]+v["equal"]==v["worlds"]==len(v["differences"]),"bad endpoint")
    require(table224.render()==table224.OUT.read_text(),"stale table")
    print("model, companion studies and 76 main statistics matched",jsonline(result["claims"]),flush=True)


def sample():
    import check224 as numeric
    import ledger224 as ballots
    spec=next(b.conditions())
    rows=load_rows(b.DATA)
    row=next(rows)
    rows.close()
    require(row["lock"]==b.verify_lock(),"missing protocol")
    a=numeric.inspect(spec,row,rerun=True)
    c=ballots.replay(row)
    require(a["policy_steps"]==44800 and c["steps"]==4480,"partial example")
    print("first world, pair scene",a["policy_trials"],"methods,",c["steps"],"rule checks",flush=True)


if __name__=="__main__":
    cli=ArgumentParser()
    flags=cli.add_mutually_exclusive_group()
    for x in ("core","quick","tests","sample","stats","physical","all"):
        flags.add_argument("--"+x,action="store_true")
    cli.add_argument("--workers",type=int,default=3)
    args=cli.parse_args()
    if args.workers<1:
        cli.error("workers must be positive")
    core()
    if not (args.core or args.tests):
        quick()
    if args.tests or args.all:
        run("-m","unittest","discover","-p","test_*224*.py")
        run("verify223.py","--tests")
    if args.sample:
        sample()
    if args.stats or args.all:
        for group in (("theory224.py","--check"),("stats224.py",),("integer224.py",),
                ("table224.py",),("prospect224.py","fast"),("horizon224_tail.py",),
                ("horizon224_numeric.py",),("priority_check224.py",),("cross224.py",),("handoff_check224.py",),("cost224.py",),("sdk224.py",)):
            run(*group)
    if args.physical or args.all:
        for group in (("check224.py","--workers",str(args.workers)),
                      ("ledger224.py","--workers",str(args.workers)),("export_check224.py",),
                      ("recovery224.py",),("audit224_check.py",),("audit224_scope.py",),
                      ("audit224_trace.py",),("audit224_sync_check.py",),("rival224_study.py","check"),
                      ("rival224_check.py",),("rival224_path.py",),
                      ("horizon224_check.py","223"),("horizon224_check.py","224"),
                      ("horizon224_growth_check.py",),("birth224.py","check"),
                      ("priority224.py","check"),("prospect224.py","check"),
                      ("handoff224.py","check"),("handoff_check224.py","--policies")):
            run(*group)
    print("verification successful")
