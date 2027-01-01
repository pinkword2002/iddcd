"""Integrity, isolated restart, physical and statistical checks for Alpha 226."""
from argparse import ArgumentParser
import json
import re

from check218 import require
from data219 import HERE, digest, load_rows
from kernel226 import FILES, study_id
from verify222 import files_ok
from verify225 import read, run
import verify225
import bench226 as b
import duration226 as duration
import school226 as school
import context226 as boundary
import bridge226 as bridge
import cue226 as cue
import cases226


MODEL = "4c236738d1fc598e6c0ec5541239007d22bba21dc796d67e9850cd5cbcca62cc"
LOCKS = {
    "cue226":"3fd9c06fe31ebb676266e5d6fbf4c49e14ffa72527fdda7f64b259f34723c2e7",
    "hazard226":"e6dc628a50cb5c127da566ce5adced96a71a03a6b856f2c957ce40b648263477",
    "distill226":"e91b491831ecc07e517c4d7a562d686d1a854dc435388225525ea69775a48f83",
    "bridge226":"57ec4da8efbcc6db2b4fefc9d3dc99e1925097a667d662695fe4016493d172ee",
    "context226":"90fc4b3e25dcc6cfea94806300b84c9a216e11044711668b8ae6b600c241a72d",
    "audit226":"e0d528e209ff2f65d103802cb8c8d709cd001482bad8f5b5127a0d8a73b82500",
    "duration226":"df714fed42278a8d76cb18b09dbde99aa9db436a23f327792d80447ef05a7145",
    "rival226":"996a3ad4e2240950244fbcc631150abbbf087ed9e5961a44d88644b7e7c63511",
    "rival226_pre":"f22f005312d7d364a8293cd0db9d86165c9aa06f3436746d74654bf7882bea75",
    "rival226_trace":"eb5352fc8f0f8ff6b58bf5f6651a18b8f524a09cd09f32dd9ff9ff90b28d0b72",
    "school226":"6b392a157b241e4b167eea99e253faa4e75318565b2fcb2b26de2a0fa56ed41f",
    "trials226":"8a30909bcb422a939f6b8864aebb81609c2f96fbf129a18c492263d4aecdf61d"
}


def core():
    import distill226
    import fixture226
    import audit226
    import rival226_study as rival
    import rival226_trace
    import theory226
    import proof226
    import hazard226_study
    verify225.core()
    require(study_id()==MODEL and b.PROGRAM==MODEL,"model version")
    require(files_ok(HERE/"core226.sha256")==set(FILES)|{"iddcd226.py"},"model members")
    for key,expected in LOCKS.items():
        require(digest(HERE/(key+"_lock.json"))==expected,"study change",key)
    for study in (b,duration,school,boundary,bridge,distill226,cue):
        require(study.check()==LOCKS[study.NAME],"design drift",study.NAME)
    require(audit226.stamp()==LOCKS["audit226"] and
            rival.lock()==LOCKS["rival226_pre"] and rival.lock(True)==LOCKS["rival226"] and
            rival226_trace.seal()==LOCKS["rival226_trace"],"review changed")
    ids=[set(s[0] for s in lab.specs()) for lab in (b,duration,school)]
    ids.extend([set(audit226.TEST),set(s[0] for s in rival.jobs()),set(s[0] for s in boundary.specs())])
    ids.append(set(s[0] for s in bridge.specs()))
    ids.append(set(s[0] for s in cue.specs()))
    require(list(map(len,ids))==[304,192,128,96,112,64,128,128] and len(set.union(*ids))==1152,
            "formal seed collision")
    locked=(HERE/"theory226.json").read_text("utf-8")
    require(theory226.serialized()==locked,"theoretical witness")
    proof226.check_sample()
    require(hazard226_study.seal()==LOCKS["hazard226"],"additional time model")
    cases226.check()
    fixture226.build()
    require((HERE/"runtime226.mmd").read_text().strip() in (HERE/"model226.md").read_text(),
            "diagram mismatch")
    verify_engineering()
    manifest=HERE/"SHA256SUMS226"
    if manifest.exists():
        names=files_ok(manifest)
        require({"kernel226.py","handoff227.md","replay226.jsonl.gz","verify226.py"}<=names,
                "incomplete handoff")
        print("verified release members",len(names),flush=True)
    print("226 core · 1152 disjoint worlds · five initial studies plus three supplements",MODEL,flush=True)


def verify_engineering():
    import cost226
    cost226.verify()
    flow=read("flow226")
    require(flow["study"]==MODEL and flow["steps"]==3904 and flow["cut"]==1024
            and flow["source"]==digest(HERE/"flow226.py")
            and flow["action_digest"]=="1991c265005097883b6b89fe993cdae011031267ec02acdc2f7ff18dccd60a58"
            and all(sum(v[key] for v in flow["counts"].values())==flow["total"][key]
                    for key in ("normal","familiar","direct","residual","attributed","disagreement"))
            and sum(flow["total"][k] for k in ("normal","familiar","direct"))==flow["steps"]
            and all(len(x["slots"])==6 and x["slots"][1] is None and x["slots"][5] is None
                    for x in flow["first_after"].values()),"six-way observation")
    report=read("journal226")
    require(report["study"]==MODEL and digest(HERE/"journal226.py")==report["source"]
            and report["actual_effects"]==report["steps"]==report["full_replay"]==1281
            and len(report["incidents"])==9 and report["first_release"]==1029
            and len({v["interrupt"] for v in report["incidents"]})==5,"recovery evidence")
    student=read("detach226")
    require(student["study"]==MODEL and student["paired_decisions"]==2880 and
            student["code"]==digest(HERE/"detach226.py") and
            student["fixture"]==digest(HERE/"example_world226.json") and
            all(not name.startswith("rival") and digest(HERE/name)==val
                for name,val in student["components"].items()) and
            "rival222" in student["absent"] and student["summary"]["release"]["right_count"]==1917,
            "clean process evidence")


def archive_links():
    active=sorted(p for p in HERE.glob("*.md") if "226" in p.name or p.name=="handoff227.md")
    for file in active:
        prose=re.sub(r"\$\$[\s\S]*?\$\$|`[^`\n]*`|\$[^\n$]+\$","",file.read_text())
        for url in re.findall(r"\[[^\[\]\n]*\]\(([^()\s]+)\)",prose):
            if url.startswith(("https:","http:","#")):
                continue
            path=HERE/url.split("#")[0]
            require(path.resolve().is_relative_to(HERE) and path.is_file(),"missing file link",file,url)


def expected(group,reports):
    source=digest(HERE/(group+".jsonl.gz"))
    for item in reports:
        value=read(item)
        require(value["archive"]==source and value["lock"]==LOCKS[group],"archive mismatch",item)
    return source


def checktransfer(raw_bridge):
    import distill226
    a=read("path226")
    require(a["main"]==digest(HERE/"bridge226.json") and
            a["source"]==digest(HERE/"path226.py") and len(a["records"])==128,
            "wrong path")
    expected("bridge226",["precision226"])
    numeric=read("precision226")
    require(numeric["primary"]==a["main"] and numeric["code"]==digest(HERE/"precision226.py")
            and len(numeric["contrasts"])==9 and not numeric["different"],"quantile sensitivity")
    expected("distill226",["distill226"])
    d=read("distill226")
    require(d["parent"]==raw_bridge and d["worlds"]==128 and
            set(d["loss"])==set(distill226.LOSS) and set(d["match"])==set(distill226.MATCH)
            and d["above_half"]==all(d["loss"][k]["improved"] for k in ("T-N","S-N","S-half"))
            and d["structure"]==all(d["match"][k]["improved"] for k in ("S-M","S-R","centered")),
            "shadow study")


def checkcue():
    expected(cue.NAME,["cue226","sample_cue226"])
    x=read(cue.NAME)
    ok=all(r["passed"] for r in x["guards"].values())
    require(x["physical"]==cue.EXEC*x["worlds"]==1851392 and x["worlds"]==128
            and x["logical"]==2375680 and len(x["details"])==128
            and set(x["behavior"])==set(cue.PAIRS) and len(x["guards"])==8
            and len(x["first"])==6 and read("sample_cue226")["steps"]==cue.N*28
            and x["prioritize"]==(ok and x["behavior"]["linked-full"]["improved"]
                                       and x["first"]["linked.wrong"]["improved"]),"cue study")
    require(x["summary"]["none"]["counts"]["new"]==0,"embargo")


def quick():
    require((HERE/"trials226.jsonl.gz").is_file(),"requires full research package")
    import sdk226
    import play226
    import table226
    verify225.quick()
    names=files_ok(HERE/"indexes226.sha256")
    require({"verify226.py","stats226.json","trials226.jsonl.gz","check226.json","handoff227.md",
             "Alpha-226-notes.md","comparison226.md","model226.md","cost226.json","cross226.json",
             "duration226.jsonl.gz","school226.jsonl.gz","audit226.jsonl.gz","rival226.jsonl.gz",
             "journal226.json","detach226.json","replay226.jsonl.gz"}<=names,"local index")
    archive_links()
    sdk226.verify(read("sdk226"))
    expected(b.NAME,["stats226","check226","score226","cross226","sample226"])
    dp=expected(duration.NAME,["duration226","sample_duration226","order226"])
    raw_bridge=expected(bridge.NAME,["bridge226","sample_bridge226","path226"])
    br=read("bridge226")
    require(br["worlds"]==len(br["details"])==128 and br["physical"]==1196032 and
            br["logical"]==1720320 and set(br["contrasts"])==set(bridge.CONTRASTS)
            and read("sample_bridge226")["physical"]==4*bridge.COLD and
            br["above_half"]==all(br["contrasts"][key]["improved"] for key in
                                  ("T-P","X-P","X-half")),"transfer study")
    checktransfer(raw_bridge)
    checkcue()
    expected(school.NAME,["school226","sample_school226"])
    expected(boundary.NAME,["context226","sample_context226"])
    h=read("context226")
    require(h["worlds"]==64 and h["physical"]==64*boundary.EXEC and
            len(h["comparisons"])==9 and read("sample_context226")["worlds"]==4,
            "context supplement")
    sims=read("sensitivity226")
    require(sims["reps"]==500000 and len(sims["comparisons"])==79
            and sims["data"]==digest(HERE/"cross226.json")
            and sims["code"]==digest(HERE/"sensitivity226.py"),"numerical sensitivity")
    expected(b.NAME,["pulse226"])
    pulse=read("pulse226")
    q=read("stats226")
    s=read("check226")
    disputed="protection/adaptive225.pulses.C"
    require(sims["review"]==sims["flip"]==[disputed] and pulse["item"]==disputed
            and pulse["source"]==digest(HERE/"pulse226.py")
            and all(pulse["inputs"][name]==digest(HERE/(name+".json"))
                    for name in ("stats226","cross226","sensitivity226"))
            and pulse["first"]==q["comparisons"]["protection"]["adaptive225.pulses.C"]["interval"]
            and pulse["second"]==sims["comparisons"][disputed]["interval"]
            and pulse["exact"]["denominator"]==48*2576 and pulse["exact"]["upper_count"]=="624"
            and pulse["registered"] and not pulse["replicated"] and not pulse["exact"]["passed"]
            and pulse["exact"]["interval"][1]==624/(48*2576),
            "incorrect protection sensitivity")
    require(q["size"]==b.size() and {k:len(v) for k,v in q["comparisons"].items()}==
            dict(primary=7,mechanism=8,longterm=6,protection=58),"comparison families")
    require(s["physical"]=={k:v["executed"] for k,v in b.size().items()} and
            sum(s["physical"].values())==26692608 and
            read("sample226")["trajectories"]==91 and read("cross226")["decision"]==q["decision"]
            and read("cross226")["statistics"]==digest(HERE/"stats226.json")
            and read("score226")["authority"]==digest(HERE/"check226.json"),"whole study")
    guard=q["comparisons"]["protection"]
    gate=(all(q["comparisons"][g][m]["passed"] for g in ("primary","longterm")
              for m in (b.OLD,"timer","anchor")) and all(r["passed"] for r in guard.values()))
    require(q["decision"]["promotion_discussion"]==gate,"promotion error")
    z=read("duration226")
    from duration_order226 import ARCHIVE
    order=read("order226")
    require(order["archive"]==dp==ARCHIVE and order["lock"]==LOCKS["duration226"] and
            order["source"]==digest(HERE/"duration_order226.py") and
            order["key_digest"]==order["reconstructed_digest"] and
            order["counts"]["archived"]==order["counts"]["replayed"]==z["counts"]["queries"]
            and order["checked_predictions"]==15*z["counts"]["queries"] and
            order["counts"]["reordered_times"]==37 and order["counts"]["moved"]==78,
            "forecast coverage")
    import hazard226_study
    empirical=read("hazard226")
    require(empirical["archive"]==dp and empirical["lock"]==LOCKS["hazard226"],"hazard lock")
    hazard226_study.compare(empirical,z)
    replay=list(load_rows(play226.DATA))
    play226.verify(replay)
    require(replay[0]["archive"]==dp and replay[0]["count"]==z["counts"]["triggers"]
            and replay[0]["planned"]==2304 and z["worlds"]==192 and len(z["contrasts"])==9
            and read("sample_duration226")["rows"]==4,"duration trial")
    y=read("school226")
    require(y["worlds"]==128 and y["paid"]==3416576 and
            (len(y["identity"]),len(y["policy"]),len(y["specific"]))==(3,10,5)
            and len(read("sample_school226")["sample"])==4,"school trial")
    expected("audit226",["audit226"])
    challenger=read("rival226")
    audit=read("audit226")
    require(audit["study"]==MODEL and audit["worlds"]==len(audit["by_world"])==96
            and [row["seed"] for row in audit["by_world"]]==audit["seeds"]==list(range(32680000,32680096))
            and audit["comparisons"]==58560 and audit["windows"]==24960
            and audit["physical"]==2692992 and {k:len(v) for k,v in audit["tests"].items()}==
                dict(whole=12,intervention=8,replication=3,protection=36)
            and audit["passed"]==sum(q["passed"] for q in audit["tests"]["protection"].values())
            and audit["ambiguity"]["records"]==audit["ambiguity"]["opened"]+audit["ambiguity"]["held"],
            "adversarial replay")
    trace=read("rival226_trace")
    require(challenger["worlds"]==len(challenger["details"])==112 and challenger["steps"]==2795520
            and challenger["stamp"]==LOCKS["rival226"]
            and len(challenger["protection"])==18 and len(challenger["contrasts"])==23
            and trace["seal"]==LOCKS["rival226_trace"] and
            challenger["archive"]==digest(HERE/"rival226.jsonl.gz")==trace["archive"],
            "rival trial")
    actual_steps=(sum(s["physical"].values())+challenger["steps"]+audit["physical"]+
                  h["physical"]+z["counts"]["steps"]+y["paid"]+br["physical"]+
                  read("cue226")["physical"])
    require(actual_steps==41096832,"execution total",actual_steps)
    print("eight studies, action steps",actual_steps,flush=True)
    require(table226.render()==(HERE/"comparison226.md").read_text(),"outdated comparison")
    print("226 archives, programs, replay, estimands and decisions agree",flush=True)


def sample():
    run("check226.py","--sample","--workers","2")
    run("check_duration226.py")
    run("check_school226.py")
    run("check_context226.py")
    run("check_bridge226.py")
    run("check_cue226.py")
    run("rival226_study.py","sample")
    run("audit226.py","--sample")
    run("audit226_direct.py")
    run("audit226_witness.py")


def statistics():
    run("stats226.py")
    run("cross226.py")
    run("sensitivity226.py")
    run("pulse226.py")
    run("duration_order226.py")
    run("school226_stats.py")
    run("context226_stats.py")
    run("bridge226_stats.py")
    run("path226.py")
    run("precision226.py")
    run("distill226.py")
    run("cue226_stats.py")
    run("hazard226_study.py")
    run("rival226_cross.py")
    run("audit226_cross.py")
    run("audit226_timing.py")


def physical(workers):
    run("check226.py","--workers",str(workers))
    run("score226.py")
    run("rival226_study.py","verify")
    run("rival226_trace.py","verify")
    run("audit226.py","--quick")
    from audit226_check import verify
    require(verify(HERE/"audit226.jsonl.gz",HERE/"audit226_lock.json")==read("audit226"),
            "independent audit")


if __name__=="__main__":
    cli=ArgumentParser()
    for flag in ("core","quick","tests","sample","stats","physical","restart","all"):
        cli.add_argument("--"+flag,action="store_true")
    cli.add_argument("--workers",type=int,default=2)
    opts=cli.parse_args()
    core()
    if opts.quick or opts.all or not any((opts.core,opts.tests,opts.sample,opts.stats,opts.physical,opts.restart)):
        quick()
    if opts.tests or opts.all:
        with cases226.stage():
            run("-m","unittest","discover","-p","test_*226*.py")
        run("verify225.py","--tests")
    if opts.sample or opts.all:
        sample()
    if opts.stats or opts.all:
        statistics()
    if opts.physical or opts.all:
        physical(opts.workers)
    if opts.restart or opts.all:
        run("journal226.py")
        run("detach226.py")
        run("flow226.py")
    print("verification successful")
