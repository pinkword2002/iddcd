"""Small integrity, replay, and statistical entry points for Alpha 225."""
from argparse import ArgumentParser
from pathlib import Path
import json
import re
import subprocess
import sys

from check218 import require
from data219 import HERE,digest,jsonline
from kernel225 import study_id
from verify222 import files_ok
import verify224
import bench225 as b
import forecast225 as forecast
import transfer225 as transfer
import factor225 as factor
import future225 as future
import reopen225 as reopen
from lab225 import readback

MODEL="debb7826d13ff0aac3afefe03e7515d8a5ecb99beacd6880bd1c025e12fd4365"
LOCKS={
    "reopen225":"255fb2abcc14e2b246d66a75cee851046b3ee9c6c9e0f0c4b4d12561ff8bb0e5",
    "future225":"5c717af97f3a7c95c6ecfcf14545e43b6c0c038ef849efbf1c69f4a74c8abbb2",
    "factor225":"61f876969a7bf1e5dca0ab0da54e131dccf1d150955589b6c2cd7c30ea5da2a1",
    "factor_path225":"0c69d4b8d8754db8d158547ec9cabb0509680f5ded17e645f7e915a566c0e0f5",
    "trials225":"7591223e8576e3fe78e7543bb9674dc1f373850f1d5cbee8d4ccca40c6850487",
    "forecast225":"2b6e5ff8da286dc575c619e7ea266a3bd3e35b344c9f189c7e8daa01c4adeeb3",
    "transfer225":"81747934c98d7cebc2638fafd2dec47ae8795b6c5ee7809aeba828e41daef0af",
    "rival225":"5ea0c3946db7cb67623a193bc139f6909029f4933efd8cfc8642e63a10a47f75",
    "rival225_blind":"f01fb2a196cb0f66df22c4f8abbc8458c0d46e42ee55f1040307cfdd771ef1c4",
    "audit225":"ee9fb516f45457293f79145c2e923d8ca113004faad821a7f7e8c64204e4d1c3"}


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def run(*args):
    print("checking",*args,flush=True)
    result=subprocess.run([sys.executable,"-BES",*args],cwd=HERE,stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT,text=True)
    if result.returncode:
        print(result.stdout[-3800:],flush=True)
        result.check_returncode()
    for line in result.stdout.splitlines():
        if line.startswith(("Ran ","OK","verification successful")):
            print(line,flush=True)


def core():
    import audit225
    import fixture225
    import rival225_study
    import rival225_blind
    from kernel225 import FILES
    verify224.core()
    mapped=files_ok(HERE/"core225.sha256")
    require(set(FILES)|{"iddcd225.py"}==mapped and study_id()==MODEL,"model contract")
    for key,value in LOCKS.items():
        require(digest(HERE/(key+"_lock.json"))==value,"study definition changed",key)
    for item in (b,forecast,transfer,factor,future,reopen):
        require(item.check()==LOCKS[item.NAME],"frozen study",item.NAME)
    require(audit225.stamp()==LOCKS["audit225"] and rival225_study.lock(True)==LOCKS["rival225"] and
            rival225_blind.verify_protocol()==LOCKS["rival225_blind"],"external trials")
    fixture225.build()
    require((HERE/"runtime225.mmd").read_text().strip() in (HERE/"model225.md").read_text(),
            "stale diagram")
    ids=[set(s[0] for s in study.specs()) for study in (b,forecast,transfer,factor,future,reopen)]
    ids.extend([set(audit225.TEST),set(range(rival225_study.FIRST,rival225_study.FIRST+rival225_study.COUNT))])
    require([len(k) for k in ids]==[208,128,128,416,128,64,64,48]
            and len(set.union(*ids))==1184,"seed collision")
    manifest=HERE/"SHA256SUMS225"
    if manifest.is_file():
        names=files_ok(manifest)
        require({"kernel225.py","handoff226.md","forecast225.jsonl.gz","verify225.py"}<=names,
                "unsupported partial package")
        print("release members",len(names),flush=True)
    print("225 model, preserved definitions and ten protocols",study_id(),flush=True)


def links():
    for file in list(HERE.glob("*225*.md"))+[HERE/"handoff226.md"]:
        prose=re.sub(r"\$\$[\s\S]*?\$\$|`[^`\n]*`|\$[^\n$]+\$","",file.read_text())
        for url in re.findall(r"\[[^\[\]\n]*\]\(([^()\s]+)\)",prose):
            if url.startswith(("https:","http:","#")):
                continue
            p=HERE/url.split("#")[0]
            require(p.resolve().is_relative_to(HERE) and p.is_file(),"broken link",file.name,url)


def keyed(group,results):
    source=digest(HERE/(group+".jsonl.gz"))
    for name in results:
        q=read(name)
        require(q["archive"]==source and q["lock"]==LOCKS[group],"source mismatch",name)
    return source


def quick():
    from factor_path225 import lock
    from sdk225 import verify as sdk_check
    from cost225 import verify as timing
    import table225
    require((HERE/"trials225.jsonl.gz").is_file(),"need full research archive")
    verify224.quick()
    names=files_ok(HERE/"indexes225.sha256")
    require({"verify225.py","stats225.json","trials225.jsonl.gz","check225.json","handoff226.md",
             "Alpha-225-notes.md","comparison225.md","model225.md","cost225.json",
             "forecast225.jsonl.gz","transfer225.jsonl.gz","audit225.jsonl.gz",
             "rival225.jsonl.gz","factor225.jsonl.gz","observer225.py"}<=names,"partial local index")
    links()
    require(lock()==LOCKS["factor_path225"],"secondary pathway lock")
    seed_source=keyed("factor225",["factor_verify225"])
    first=read("factor_stats225")
    require(first["source"]==seed_source and first["seal"]==LOCKS["factor225"] and
            first["steps"]==787725 and read("factor_verify225")["verified"],"factorial study")
    require(read("factor_path225")["rows"]==digest(HERE/"factor_path225_rows.json"),
            "additional credit study")
    main=keyed(b.NAME,["stats225","check225","sample225","observer225_detailed"])
    keyed(forecast.NAME,["forecast_stats225","forecast_cross225","observer225_forecast","feedback225"])
    keyed(transfer.NAME,["transfer_stats225","observer225_receivers"])
    keyed(future.NAME,["future_stats225"])
    extra=read("future_stats225")
    counts=extra["counts"]
    require(counts["environments"]+counts.get("ineligible",0)==future.N
            and counts["branches"]==counts["environments"]*4*future.K
            and len(extra["prediction"])==len(extra["behavior"])==3,
            "additional single nominee replication")
    keyed("rival225",["rival225"])
    keyed("audit225",["audit225"])
    audit_archive=digest(HERE/"audit225.jsonl.gz")
    require(read("audit225_path")["archive"]==audit_archive and
            read("signal225")["archive"]==audit_archive and
            read("signal225")["source"]==digest(HERE/"signal225.py"),"independent timing study")
    keyed(reopen.NAME,["reopen_stats225"])
    resume=read("reopen_stats225")
    require(resume["physical"]==558336 and resume["eligible"]==64 and
            [len(resume[k]) for k in ("selection","alternatives","safety")]==[6,6,12],"early release")
    extra_check=read("supplement_check225")
    require(extra_check["script"]==digest(HERE/"supplement_check225.py"),"supplementary checker")
    for label,nb in (("future",6),("reopen",24)):
        test=extra_check[label]
        require(test["stats"]==digest(HERE/(label+"_stats225.json")) and
                test["archive"]==digest(HERE/(label+"225.jsonl.gz")) and
                test["tests"]==nb and test["max_error"]<2e-12,"supplementary cross-check")
    require(read("rival225_blind")["archive"]==digest(HERE/"rival225.jsonl.gz")
            and read("rival225")["steps"]==798720 and read("audit225")["physical"]==1752064,
            "independent study size")
    data=read("stats225")
    physical=read("check225")
    require(data["size"]==b.size() and physical["trajectories"]==7376 and
            physical["covered_steps"]==19325440 and
            sum(physical["routes"][k] for k in ("normal","direct","familiar"))==14197248,
            "main count")
    require({k:len(v) for k,v in data["comparisons"].items()}==
            dict(primary=5,mechanism=7,longterm=5,protection=24),"main contrasts")
    require(sum(w[1] for w in read("sample225")["unshared"].values())==70,"partial cold replay")
    f=read("forecast_stats225")
    require(read("forecast_cross225")["reference"]==digest(HERE/"forecast_stats225.json")
            and len(f["behavior_family"])==3 and len(f["forecast_family"])==4
            and f["worlds"]+f["counts"]["worlds_without_any"]==128,"forecast study")
    replay=read("feedback225")
    require(replay["source"]==digest(HERE/"feedback225.py")
            and replay["counts"]["affected_windows"]==f["counts"]["within_code_action_change"]
            and replay["counts"]["swaps"]==2*len(replay["outcomes"]),"feedback intervention")
    r=read("transfer_stats225")
    require(r["donors_archive"]==main and r["n_recipient_environments"]==256 and
            len(r["inheritance"])==8 and len(r["protection"])==5,"transfer study")
    for group,total in (("detailed",645360),("forecast",286720),("receivers",196608)):
        z=read("observer225_"+group)
        require(z["counts"]["steps"]==total and z["observer"]==digest(HERE/"observer225.py"),
                "live credit coverage",group)
    j=read("recovery225")
    require(j["steps"]==j["actual_effects"]==j["full_replay"]==1303 and len(j["incidents"])==5 and
            j["source"]==digest(HERE/"recovery225.py") and j["study"]==MODEL,"recovery fixture")
    sdk_check(read("sdk225"))
    timing()
    require(table225.render()==(HERE/"comparison225.md").read_text(),"stale comparison table")
    run("theory225.py","--check")
    print("225 releases and registered outcomes verified",data["decision"],flush=True)


def sample():
    for i,(spec,result) in enumerate(zip(factor.specs(),readback(factor.NAME,factor.check(),
                                                factor.specs()),strict=True)):
        if i in (0,160):
            require(jsonline(factor.simulate(spec))==jsonline(result),"factorial sample",i)
    for command in (("check225.py","--sample"),("forecast_stats225.py","--sample"),
                    ("future_stats225.py","--sample"),("reopen_stats225.py","--sample"),
                    ("transfer_stats225.py","--sample"),("rival225_study.py","sample"),
                    ("audit225.py","--sample"),("audit225_direct.py",),("recovery225.py",)):
        run(*command)


def diagnostics():
    for command in (("theory225.py","--check"),("factor_stats225.py",),
                    ("factor_path225.py","--check"),("stats225.py",),
                    ("forecast_stats225.py",),("forecast_cross225.py","--check"),("feedback225.py",),
                    ("future_stats225.py",),("transfer_stats225.py",),("cross225.py","both"),
                    ("rival225_cross.py",),("rival225_blind.py","verify"),
                    ("audit225_path.py",),("signal225.py",),("reopen_stats225.py",),("supplement_check225.py",),
                    ("cost225.py",),("sdk225.py",)):
        run(*command)


def physical(workers):
    for command in (("check225.py",),("factor_verify225.py","--check"),
                    ("rival225_study.py","verify"),("audit225_check.py",)):
        run(*command)
    for group in ("detailed","forecast","receivers"):
        run("observer225.py",group,"--workers",str(workers))


if __name__=="__main__":
    cli=ArgumentParser()
    for flag in ("core","quick","tests","sample","stats","physical","all"):
        cli.add_argument("--"+flag,action="store_true")
    cli.add_argument("--workers",type=int,default=2)
    opts=cli.parse_args()
    core()
    if opts.quick or opts.all or not any((opts.core,opts.tests,opts.sample,opts.stats,opts.physical)):
        quick()
    if opts.tests or opts.all:
        run("-m","unittest","discover","-p","test_*225*.py")
        run("factor_path225_tests.py")
        run("verify224.py","--tests")
    if opts.sample or opts.all:
        sample()
    if opts.stats or opts.all:
        diagnostics()
    if opts.physical or opts.all:
        physical(opts.workers)
    print("verification successful")
