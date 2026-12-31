"""Isolated verification entry point for the portable and full Alpha 221 releases."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
from subprocess import run
import sys
from tempfile import TemporaryDirectory

from check218 import require
from data219 import HERE,save_json,digest,load_rows,jsonline

PRIMARY=("matrix","retention","sustained")
BACKENDS=("native","graph","sdk","rolling")
EXTRA=("observer","fork","opening","source","decompose","calibrate","urgency","location","attribution","alerts")
RAW=tuple(k+"221.jsonl.gz" for k in PRIMARY)
RESULT="results221.json"
LOCK="b8b2a7613980846b846f80db12c01510efb03c51f4e2c67004ae6f6a0c5b9835"


def read(filename,folder=HERE):
    return json.loads((folder/filename).read_bytes())


def verify_list(filename):
    listing={}
    for line in (HERE/filename).read_text(encoding="utf8").splitlines():
        value,path=line.split("  ",1)
        f=HERE/path
        require(not f.is_symlink() and f.resolve().is_relative_to(HERE) and
                path not in listing and digest(f)==value,"file mismatch",path)
        listing[path]=value
    return listing


def locked():
    from bench221 import frozen
    from extra221 import check_source
    from params221 import PARAMS
    from develop221 import RAW as tuning,summarize
    from source221 import lockinfo as source_inputs
    from decompose221 import seal as decomp
    from calibrate221 import lockinfo as calibration
    from urgency221 import inputs as urgent_inputs
    from location221 import inputs as locate_inputs
    from attribution221 import identity as cost_breakdown
    from alerts221 import identity as supplement
    from timing221 import identity as timing_reference
    from theory221 import serialized
    require(frozen()==LOCK,"wrong candidate")
    require(len(verify_list("definitions/ORIGINAL.sha256"))==95,"missing originals")
    verify_list("tune221.sha256")
    require(read("prior219.json")["n"]==39392,"different offline corpus")
    t=summarize(list(load_rows(HERE/tuning)))
    dev=read("develop221.json")
    require(dev["archive"]==digest(HERE/tuning) and dev["plan"]==digest(HERE/"tune_plan221.md")
            and t["winner"]==6 and tuple(t["params"])==PARAMS and
            jsonline(t)==jsonline({k:v for k,v in dev.items() if k in t}),"development")
    for k in ("observer","fork","opening"):
        check_source(k)
    require(read("source_lock221.json")==source_inputs() and read("decompose_lock221.json")==decomp()
            and read("calibrate_lock221.json")==calibration()
            and read("urgency_lock221.json")==urgent_inputs()
            and read("location_lock221.json")==locate_inputs()
            and read("attribution_lock221.json")==cost_breakdown()
            and read("alerts_lock221.json")==supplement()
            and read("timing_lock221.json")==timing_reference(),"different component input")
    exact=serialized()
    if isinstance(exact,str):
        exact=exact.encode()
    require(exact==(HERE/"theory221.json").read_bytes(),"decision-tree identity")
    for f,h in read("rival_lock221.json")["before_validation"].items():
        require(digest(HERE/f)==h,"independent control drift",f)
    return dict(freeze=LOCK,study=read("frozen221.json")["study"],development=t["steps"])


def stable(case):
    fields=("steps","actor","epoch","seed","scene","mode","routes","state_sha256",
            "actions_sha256","trace218_sha256","trace219_sha256","trace220_sha256",
            "trace221_sha256","progress221","memory_calls","distinct_keys","verified_firsts",
            "effect_receipts","witnessed_steps","role_invitations","adjustments")
    return {k:case[k] for k in fields}


def recovery(folder=HERE,*,extended=True):
    from continuity221 import SEEDS,SCENES,SHORT,LONG,LONG_SCENE,LONG_SEED,PHASES
    from cost221 import summarize
    from journal215 import PERIOD
    old={}
    exits=actions=0
    for backend in BACKENDS:
        path="continuity_"+backend+"221.json"
        study=read(path,folder)
        cases=study["cases"]
        expected=list(zip(SCENES,SEEDS))
        if backend=="native":
            expected.insert(0,(LONG_SCENE,LONG_SEED))
        require([(x["scene"],x["seed"]) for x in cases]==expected and study["backend"]==backend,
                "incomplete fault panel",backend)
        require(study["exits"]==len(expected)*len(PHASES)
                and study["steps"]==sum(x["steps"] for x in cases),"counts")
        exits+=study["exits"]
        actions+=study["steps"]
        for case in cases:
            key=case["scene"],case["seed"]
            n=case["steps"]
            cuts=LONG if key==(LONG_SCENE,LONG_SEED) else SHORT
            st=case["boundaries"]
            require(case["mode"]=="adaptive221" and case["backend"]==backend
                    and case["interruptions"]==len(cuts) and case["absolute_target_idempotent"]
                    and [(v["cut"],v["target"]) for v in st[:-1]]==list(zip(PHASES,cuts))
                    and st[-1]["settled"]==n==case["effect_receipts"]==case["distinct_keys"]
                    ==case["six_views_checked"]==sum(case["routes"].values())
                    and all(not t["rebuilt"] and t["replayed"]<=PERIOD for t in st),key)
            require(old.setdefault(key,stable(case))==stable(case),"backend drift",key,backend)
            c=case["progress221"]
            require(c["attentive"]==case["witnessed_steps"] and c["offers"]==case["role_invitations"]
                and c["damped"]==case["adjustments"] and c["revised"]>=c["unknown"]
                and c["started"]<=c["offers"] and c["reranked"]<=c["damped"]
                and c["observations"]>=c["changes"] and c["learned"]<=c["episodes"],
                "evidence counters",backend,key)
            if backend in ("sdk","rolling"):
                require(all(sum(q["plugins"][name] for q in st)>0 for name in ("contexts","searches")),
                        "absent SDK")
                if backend=="rolling":
                    require(sum(q["plugins"]["rotations"] for q in st)>0,"no index renewal")
    extra=0
    if extended:
        for name in ("sdk","rolling"):
            block=read("long_"+name+"221.json",folder)
            last=block["intervals"][-1]
            require(stable(block)==old[(LONG_SCENE,LONG_SEED)] and
                 last["at"]==block["reopened_at"]==10000 and block["backend"]==name
                 and block["snapshot"]==10000//PERIOD*PERIOD and last["contexts"]==313
                 and last["searches"]==block["memory_calls"]
                 and last["indexed"]-last.get("copied",0)==block["verified_firsts"]
                 and last.get("rotations",0)==(19 if name=="rolling" else 0)
                 and all(b["active"]<=64 for b in block["intervals"]),"long SDK drift",name)
            extra+=last["at"]
    cost=read("cost221.json",folder)
    profile=summarize(cost["runs"])
    require(profile=={k:cost[k] for k in profile},"profiling error")
    return dict(backend_checks=actions,forced_exits=exits,extended=extra,
                unique_scenarios=len(old),cost_steps=profile["steps"])


def related():
    import audit221
    from replay221 import EXAMPLES
    audit=audit221.execute(HERE,"quick")
    require(audit["physical"]==3440640 and audit["additional"]==368640,"audit scope")
    gates=audit["gates"]["window"]
    require(len(gates)==12 and len(audit["tables"]["window"])==36 and
            all(n==sum(r["passed"] for k,r in audit["tables"]["window"].items()
                       if k.startswith(label+":")) for label,n in gates.items()),
            "audit window group counts")
    check={}
    for label in EXTRA:
        record=read(label+"221.json")
        target=digest(HERE/(label+"221.jsonl.gz"))
        require(record.get("source",record.get("raw",record.get("log")))==target and
                record.get("build",record.get("lock"))==digest(HERE/(label+"_lock221.json")),
                "supporting evidence mismatch",label)
        check[label]=record
    require(check["source"]["events"]==76800 and check["decompose"]["events"]==107520
            and check["observer"]["actions"]==4492800 and check["opening"]["actions"]==2933760
            and check["fork"]["n"]==96 and check["calibrate"]["steps"]==44467200,"sample count")
    f=check["fork"]
    require(f["actions"]==2*f["natural_steps"]+32*sum(x["opportunities"] for x in f["relevant"].values()),
            "bad number of paired decisions")
    for key in ("probe","brake","view"):
        cases=f["relevant"][key]
        require(cases["best"]["delta"]<=cases["worst"]["delta"] and
                0<cases["n"]<=96,"bad selected case")
    periods=read("timing221.json")
    require(periods["source"]==f["source"] and periods["build"]==digest(HERE/"timing_lock221.json")
          and periods["opportunities"]==f["relevant"]["probe"]["opportunities"]
          and periods["reps"]==100000 and sum(len(w) for w in periods["tests"].values())==24,
          "unmatched probe history")
    parts=check["attribution"]
    require(parts["actions"]==12057600 and parts["n"]==96 and
            len(parts["scenes"])==5,"factorial design")
    for g in parts["groups"].values():
        for score in ("D","S"):
            z=g[score]
            total=sum(z[k]["mean"] for k in ("retain","residual","replace","verify","brake"))
            require(len(z)==9 and abs(total-z["total"]["mean"])<1e-11,"different decomposition")
    alert=check["alerts"]
    negative=alert["groups"]["stable"]["arms"]
    require(alert["n"]==64 and alert["actions"]==5058560 and alert["resamples"]==100000
            and all(negative[k]["supplement"]["hidden"]==0 for k in ("recent","concurrent"))
            and len({r["S"] for r in negative.values()})==1 and
            sum(len(item) for g in alert["groups"].values() for item in g["difference"].values())==18,
            "warning transfer check")
    site=check["location"]
    require(site["actions"]==529920 and site["n"]==96 and
            all(z["possible"]==15360 and z["windows"]==1920 and
                z["groups"]["all"]["paired"]<=z["possible"] and
                z["groups"]["no_witness"].get("gap",0.)==0.
                for z in site["comparisons"].values()),"station matching")
    direct=check["urgency"]
    require(direct["fork"]==f["source"] and direct["actions"]==f["natural_steps"] and
            direct["firsts"]==f["relevant"]["brake"]["opportunities"]
            and direct["aligned"]==960 and direct["opportunities"]==1843200,
            "different trajectories or ranking events")
    w=check["opening"]["calendars"]
    require(all(x["events"]==1280 and x["events"]==sum(x["first_phase"].values())
                for x in w.values()) and w["stable"]["observed"]==w["stable"]["divergence"]==0,
                "failed negative control")
    replay=read("replay221.json")
    require(replay["trial"]==LOCK and [(r["stage"],r["seed"],r["case"]) for r in replay["examples"]]
           ==list(EXAMPLES) and replay["actions"]==sum(r["actions"] for r in replay["examples"])
           ==1230000,"preset policy rerun")
    return dict(audit_primary=audit["physical"],audit_forks=audit["additional"],attribution=parts["actions"],alerts=alert["actions"],
                audit_risk=audit["passed"],audit_risk_total=len(audit["tables"]["risk"]),
                audit_window=sum(gates.values()),audit_window_total=len(audit["tables"]["window"]),
                audit_window_groups_passed=sum(n==3 for n in gates.values()),audit_window_groups_total=len(gates),
                observer=check["observer"]["actions"],location=site["actions"],opening=check["opening"]["actions"],
                timing=f["actions"],probe_offers=periods["opportunities"],same_history=direct["opportunities"],calibration=check["calibrate"]["steps"],rerun=replay["actions"])


def primary():
    from bench221 import STUDY
    from independent_stats221 import check_plan
    check_plan()
    independent=read("independent_stats221.json")
    require(independent["frozen"]==LOCK and independent["resamples"]==100000,"stats build")
    report={}
    for stage,(first,n,steps,cases,arms) in STUDY.items():
        trial=read(stage+"_stats221.json")
        raw=read(stage+"_physical221.json")
        reader=independent["stages"][stage]
        table=trial["families"]
        ed=reader["families"]
        require(reader["verified"] and reader["seeds"]==n and set(table)==set(ed)
           and reader["summary_sha256"]==digest(HERE/(stage+"_stats221.json")) and
           reader["seed_sha256"]==trial["seed_sha256"]==digest(HERE/(stage+"_seeds221.jsonl.gz"))
           and trial["frozen"]==LOCK and trial["first"]==first,"statistical audit",stage)
        require(steps*n*len(cases)*len(arms)==trial["subject_actions"]==raw["steps"]==
                reader["subject_actions"] and n*len(cases)*len(arms)==reader["subjects"]==raw["paths"]
                and n*len(cases)==raw["games"],"n",stage)
        require(raw["windows"]==raw["paths"]*dict(matrix=60,retention=0,sustained=620)[stage],
                "windows",stage)
        for tag,group in table.items():
            ok=sum(x["passed"] is True for x in group["cells"])
            tested=sum(x["passed"] is not None for x in group["cells"])
            require(group["size"]==len(group["cells"]) and group["passed"]==ok and
                  group["tested"]==tested and all(group[k]==v for k,v in ed[tag].items()),
                  "comparison family",stage,tag)
        passed=sum(c["passed"] for c in table.values())
        tested=sum(c["tested"] for c in table.values())
        require(trial["all_gates_met"]==reader["all_gates_met"]==(passed==tested),
                "claim changed",stage)
        report[stage]=dict(ticks=raw["steps"],n=n,paths=raw["paths"],passed=passed,tested=tested,
             intervals=reader["intervals"],rational_notes=reader["nominal_rational_boundary_differences"])
    require(sum(r["ticks"] for r in report.values())==432000000 and
            sum(r["tested"] for r in report.values())==431 and
            sum(r["intervals"] for r in report.values())==455,"wrong design")
    return report


def check_all():
    from tables221 import produce
    from parallel_check221 import check as verify_shards
    source=locked()
    api=recovery()
    supporting=related()
    study=primary()
    schedule=verify_shards()
    require((HERE/"tables221.md").read_text(encoding="utf8")==produce(HERE),"out-of-date table")
    return dict(source=source,engineering=api,support=supporting,primary=study,schedule=schedule,
          current_default="shadow",all_primary_met=all(q["passed"]==q["tested"] for q in study.values()),
          audit_risk_met=supporting["audit_risk"]==60)


def inventory():
    paths=sorted(p.name for p in HERE.iterdir() if p.is_file() and p.name!=RESULT and
            p.name.endswith(("221.json","221.jsonl.gz")))
    require(set(RAW)<=set(paths),"record the full version first")
    return {p:digest(HERE/p) for p in paths}


def quick():
    compact=(HERE/"PORTABLE221").exists()
    doc=read(RESULT)
    names=doc["checksums"]
    for path,h in names.items():
        f=HERE/path
        if compact and path in RAW and not f.is_file():
            continue
        require(Path(path).name==path and digest(f)==h,"archive checksum",path)
    for stage,raw in zip(PRIMARY,RAW):
        require(names[raw]==read(stage+"_physical221.json")["file"],"physical source",stage)
    if (HERE/"SHA256SUMS221").exists():
        expected=verify_list("SHA256SUMS221")
        must=set(names)|{RESULT,"tables221.md","README221.md","model221.md","Alpha-221-notes.md"}
        if compact:
            must=must.difference(RAW)|{"PORTABLE221"}
        require(must<=set(expected),"incomplete release")
    require(doc["verified"]==check_all(),"summary disagrees with source")
    print("Alpha 221",("portable" if compact else "full"),"verified",flush=True)
    print("432,000,000 paired task actions. 455 intervals. Default: shadow.",flush=True)
    print({k:(z["passed"],z["tested"]) for k,z in doc["verified"]["primary"].items()},flush=True)


def call(*args):
    print("Running",*args,flush=True)
    run([sys.executable,"-B",*args],cwd=HERE,check=True)


def main():
    p=ArgumentParser()
    g=p.add_mutually_exclusive_group()
    g.add_argument("--quick",action="store_true")
    g.add_argument("--tests",action="store_true")
    g.add_argument("--stats",action="store_true")
    g.add_argument("--physical",action="store_true")
    g.add_argument("--replays",action="store_true")
    g.add_argument("--native",action="store_true")
    g.add_argument("--sdk",action="store_true")
    g.add_argument("--record",action="store_true")
    p.add_argument("--jobs",type=int,default=2)
    options=p.parse_args()
    if options.record:
        obj=dict(verified=check_all(),checksums=inventory())
        save_json(HERE/RESULT,obj)
    if options.tests:
        call("-m","unittest","discover","-p","test*221.py")
        return
    quick()
    if options.stats:
        call("statistics221.py","all","--check","--jobs",str(options.jobs))
        call("independent_stats221.py","all")
        for tag in EXTRA:
            call(tag+"221.py","--check")
        call("timing221.py","--check")
        call("audit_check221.py","--stats")
        call("rival_study221.py","--check")
        call("rival_probe221.py","--check")
    if options.physical:
        if any(not (HERE/n).exists() for n in RAW):
            p.error("完整行动档案需使用完整包或先从种子重新运行三组主试验")
        call("parallel_check221.py","--raw")
        call("physical221.py","all","--check","--jobs",str(options.jobs))
        call("audit_check221.py","--ledger")
        call("calibrate221.py","--physical")
        call("attribution221.py","--physical")
        call("alerts221.py","--physical")
    if options.replays:
        call("replay221.py","--suite","--check","--jobs",str(options.jobs))
        for k in ("probe","brake","view"):
            for side in ("best","worst"):
                call("replay221.py","--case",k,"--side",side,"--rows","0")
        call("attribution221.py","--sample")
        call("alerts221.py","--sample")
        call("location221.py","--sample")
        call("urgency221.py","--sample")
        call("audit221.py","--sample")
        for side in ("loss","gain"):
            call("audit_case221.py","--example",side)
        call("rival_study221.py","--sample")
        call("calibrate221.py","--example")
    if options.native or options.sdk:
        with TemporaryDirectory() as temp:
            path=Path(temp)
            for backend in BACKENDS if options.sdk else ("native",):
                call("continuity221.py",backend,"--out",temp)
                f=f"continuity_{backend}221.json"
                require([stable(c) for c in read(f,path)["cases"]]==[stable(c) for c in read(f)["cases"]],
                        "different engine results",backend)
                if backend in ("sdk","rolling"):
                    with (path/f"long_{backend}221.json").open("w") as handle:
                        run([sys.executable,"-B","long221.py","--backend",backend],
                            cwd=HERE,stdout=handle,check=True)
                    name=f"long_{backend}221.json"
                    require(stable(read(name,path))==stable(read(name)),"longer run changed",backend)


if __name__=="__main__":
    main()

