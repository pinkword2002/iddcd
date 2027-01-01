"""One-command offline verification of definitions, snapshots and paired experiments."""
from argparse import ArgumentParser
import subprocess
import sys

from data219 import HERE,digest,jsonline
from verify222 import core as previous,files_ok,read
import bench223 as b
from kernel223 import study_id


def core():
    previous()
    manifest=HERE/"SHA256SUMS223"
    if manifest.exists():
        checked=files_ok(manifest)
        b.require("runs223.jsonl.gz" in checked and "verify223.py" in checked,"partial distribution")
        print("verified archive members",len(checked),flush=True)
    b.require(b.lock()=="6ada6d38897fba62904cc0e68bc26d908acb80c3b28432c08830dcb46fba63df",
              "primary lock")
    b.require((HERE/"runtime223.mmd").read_text().strip() in (HERE/"model223.md").read_text(),"diagram")
    from forecast_study223 import lock
    from fork223 import check
    from audit223 import stamp
    from rival223_study import stamp as selector
    import growth223 as growth
    import duration223 as duration
    b.require(read("rival223_lock.json")==selector(),"selector contract")
    b.require(read("audit223.json")["meta"]==stamp(),"independent subject")
    b.require(growth.check()=="766821828f065443600c7660a775bbfc5d5af72caec8a31ddbc15d50001fb366",
              "development relation study")
    duration.check()
    print("223 protocol, definitions and build",study_id(),check(),lock(),flush=True)


def quick():
    import audit223 as a
    import rival223_study as r
    import repeat223 as new
    import forecast_study223 as f
    import fork223 as fork
    import theory223
    import growth223 as growth
    import duration223 as duration
    from cost223 import summary
    base=read("results223.json")
    checked=read("replay223.json")
    integer=read("integer223.json")
    arms=digest(b.DATA)
    b.require(base["total"]==checked["physical_steps"]==8326400 and
              base["trajectories"]==checked["trajectories"]==3376 and
              checked["rows"]==324 and checked["policy_rows"]==10 and checked["policy_steps"]==
              4*16*2240+3*4*3600+4*10000+2*6*2240 and checked["mode"]=="sample","missing work")
    b.require(base["lock"]==checked["lock"]==b.lock() and
              base["archive"]==checked["archive"]==integer["archive"]==arms and
              checked["checker"]==digest(HERE/"check223.py") and
              base["analysis"]==digest(HERE/"stats223.py"),"primary version")
    b.require(integer["count"]==67 and integer["stats"]==digest(HERE/"results223.json") and
              integer["script"]==digest(HERE/"integer223.py"),"integer study")
    harms=read("risk223.json")
    b.require(harms["archive"]==arms and harms["pairs"]==len(harms["rows"])==40 and
              harms["stats"]==integer["stats"] and harms["script"]==digest(HERE/"risk223.py") and
              harms["plan"]==digest(HERE/"risk_plan223.md"),"transfer harm audit")
    from hashlib import sha256
    lineage=read("lineage223.json")
    h=sha256()
    count=0
    for spec,row in b.valid():
        count+=1
        if spec[0]=="relation":
            h.update(jsonline(row).encode())
    b.require(count==324,"selection and transfer")
    b.require(lineage["rel"]==h.hexdigest() and lineage["trajectories"]==160 and
              lineage["steps"]==358400 and lineage["trace"]==digest(HERE/"audit_rights223.py") and
              lineage["source"]==digest(HERE/"lineage223.py"),"lineage study")
    b.require(theory223.serialized()==(HERE/"theory223.json").read_text(),"theory")
    cost=read("cost223.json")
    b.require(cost["registered"]==b.lock() and cost["study"]==study_id() and
              cost["source"]==digest(HERE/"cost223.py") and cost["median"]==summary(cost["rows"]),
              "cost record")
    challenge=read(a.REPORT)
    data=digest(HERE/a.DATA)
    b.require(challenge["sha256"]==data and len(challenge["results"]["risks"])==24
              and len(challenge["results"]["effects"])==10,"review data")
    for name in ("audit_value223","audit_support223"):
        report=read(name+".json")
        b.require(report["archive"]==data and report["source"]==digest(HERE/(name+".py")),name)
    b.require(read("audit_value223.json")["plan"]==digest(HERE/"audit_value_plan223.md"),"review plan")
    replication=read(new.REPORT)
    b.require(replication["lock"]==new.check() and replication["archive"]==digest(HERE/new.DATA) and
              replication["new_actions"]==860160 and replication["replication"]["n"]==128,"replication")
    selector=read("rival223.json")
    trace=read("rival223_trace.json")
    b.require(selector["archive"]==trace["archive"]==digest(HERE/"rival223.jsonl.gz") and
              selector["steps"]==376320 and trace["steps"]==125440 and
              selector["lock"]==digest(r.LOCK) and trace["source"]==digest(HERE/"rival223_trace.py"),
              "external benchmark")
    forks=read("fork223.json")
    b.require(forks["lock"]==fork.check() and forks["archive"]==digest(fork.DATA) and
              forks["checker"]==digest(HERE/"fork_check223.py") and
              forks["factual_steps"]==143360 and forks["branch_steps"]==forks["forks"]*12
              and forks["trajectories"]==64,"short interventions")
    rights=read("audit_rights223.json")
    b.require(rights["primary"]==arms and rights["forks"]==forks["archive"] and
              rights["source"]==digest(HERE/"audit_rights223.py") and
              (rights["traces"],rights["total"])==(428,1149760),"permission audit")
    residual=read("forecast223.json")
    panel=residual["policy"]
    b.require(panel["archive"]==digest(f.DATA) and panel["lock"]==f.lock() and
              residual["script"]==digest(HERE/"forecast_check223.py") and
              residual["precision"]["archive"]==forks["archive"] and
              panel["checked"]["policy_steps"]==17920 and panel["checked"]["physical_steps"]==573440,
              "pre-decision forecast")
    extra=read(growth.REPORT)
    trace=read("growth223_check.json")
    b.require(extra["archive"]==trace["archive"]==digest(HERE/growth.DATA) and
              extra["lock"]==trace["lock"]==growth.check() and extra["n"]==trace["worlds"]==96 and
              extra["paths"]==trace["paths"]==1152 and extra["actions"]==trace["steps"]==2580480 and
              trace["summary"]==digest(HERE/growth.REPORT) and
              trace["checker"]==digest(HERE/"growth223_check.py") and
              trace["physics"]==digest(HERE/"audit_check221.py"),"growth replication")
    active=read(duration.OUTPUT)
    b.require(active["archive"]==digest(HERE/duration.DATA) and active["lock"]==duration.check()
              and active["checked"]["physical_steps"]==403200 and len(active["parts"])==5
              and [row["seed"] for row in active["paths"]]==list(duration.SEEDS),"active stress")
    life=read("survival223.json")
    b.require(life["archive"]==active["archive"] and life["source"]==digest(HERE/"survival223.py")
              and [row["seed"] for row in life["rows"]]==list(duration.SEEDS),"lineage survival")
    keys=[{s[1] for s in b.specs()},set(a.SEEDS),set(new.SEEDS),{s[0] for s in fork.specs()},
          {s[1] for s in f.specs()},set(range(r.FIRST,r.FIRST+r.N)),set(growth.SEEDS),set(duration.SEEDS)]
    b.require(sum(map(len,keys))==len(set().union(*keys))==486,"overlapping worlds")
    print("verified 486 distinct simulation seeds across eight studies",jsonline(base["claims"]),flush=True)


def run(*args):
    print("verifying",*args,flush=True)
    subprocess.run([sys.executable,"-BES",*args],cwd=HERE,check=True)


if __name__=="__main__":
    parser=ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    for label in ("quick","core","tests","stats","physical","all"):
        group.add_argument("--"+label,action="store_true")
    parser.add_argument("--workers",type=int,default=3)
    opt=parser.parse_args()
    core()
    if not opt.core and not opt.tests:
        quick()
    if opt.tests or opt.all:
        run("-m","unittest","discover","-p","test_*222*.py")
        run("-m","unittest","discover","-p","test_*223*.py")
        run("-m","unittest","repeat223_test","growth223_test")
    if opt.stats or opt.all:
        for args in (("theory223.py","--check"),("cost223.py",),("stats223.py",),("integer223.py",),("risk223.py",),
                     ("table223.py",),("audit223.py",),("audit_value223.py",),("repeat223.py",),
                     ("fork_check223.py",),("forecast_check223.py",),("growth223.py",)):
            run(*args)
    if opt.physical or opt.all:
        run("check223.py","--workers",str(opt.workers))
        run("audit_rights223.py","--workers",str(opt.workers))
        run("lineage223.py","--workers",str(opt.workers))
        run("audit_check223.py")
        run("audit_support223.py")
        run("repeat223_check.py")
        run("rival223_study.py","check")
        run("rival223_trace.py")
        if not opt.all:
            run("fork_check223.py")
        run("forecast_check223.py","--policy")
        run("growth223_check.py","--workers",str(min(opt.workers,3)))
        run("duration223.py","--workers",str(opt.workers))
        run("survival223.py")
    print("verification successful",flush=True)
