"""Offline audit for the Alpha 219 release. Default mode does not overwrite any data."""
from argparse import ArgumentParser
from math import isclose
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory
import json
import os
import subprocess
import sys

from data219 import HERE, digest, load_rows

LOCK = "4631c0bb397aac2febc10a6cd651814252115a4004ce3aa0413e8ce0cfbee4f8"
SUPPLEMENT = "dde774c0487dd35cb350d0c9aea8f4153efbe01f5c35ededac9fd7a46a29c25e"
EXTENSION = "66d588aae6db379123b8c17161e04ef542643f8a52a0ca2565137a0cf725e0d6"
POSTHOC = {"focus_plan219.md":"219f35a6d12addd19ac34b46b8517b561614762a7d133e657a5d4d26cdc84558",
           "focus219.py":"27f7aa9d3ca36ab200ab4a7531e4b4bbe51c9e495138a93883d60744ec87a07f",
           "test_focus219.py":"26df9ae37ef37636240d96e2bc75ea007f79597b7cc82f172766a6fde6b6a8b5",
           "regimes_plan219.md":"650b17431825056e56f898c433bb76857798257e634eb9b57bd8948f06f543c2",
           "regimes219.py":"fe7be57356ea91dd6cc1b28e7d6936dc066728313f4bca493cce1a4febd8e895",
           "test_regimes219.py":"f131d95d9a4712c858dddac2410c43bc47457bbf1db914ef2df5997834f73c77"}
LEGACY = "3e4b51923bb76e7171b42e944ec767a30229ce69557836f9068138e5c454bb85"
MOVED = ("bridge218.py","repeat218.py","reserve218.py")
GROUPS = ("main219","longrun219","gate219")
RAW = GROUPS+("paired219","logic219","targets219","factual219","access219","one219","regimes219")
EXTRA = ("focus219","factors219","audit219","couple219","cost219","long_sdk219","long_rolling219","both219",
         "continuity_native219","continuity_graph219","continuity_sdk219","continuity_rolling219")
OUTPUTS = sorted([n+".json" for n in RAW+EXTRA]+[n+".jsonl.gz" for n in RAW]+
                 ["physical_"+n+".json" for n in GROUPS])


def ensure(ok,*context):
    if not ok:
        raise AssertionError(context)


def near(a,b):
    ensure(isclose(a,b,abs_tol=2e-12,rel_tol=5e-13), "numerical discrepancy",a,b)


def read(name,base=HERE):
    return json.loads((base/name).read_bytes())


def hash_check(base,name,expected):
    f = base/name
    ensure(not f.is_symlink() and f.resolve().is_relative_to(base.resolve()) and
           f.is_file() and digest(f)==expected,"hash mismatch",name)


def sources():
    hash_check(HERE,"frozen219.json",LOCK)
    hash_check(HERE,"supplements219.json",SUPPLEMENT)
    hash_check(HERE,"extension219.json",EXTENSION)
    hash_check(HERE,"reference218/bench218.py",LEGACY)
    frozen = read("frozen219.json")["files"]
    additional = read("supplements219.json")["files"]
    ext = read("extension219.json")["files"]
    ensure(len(frozen)==161 and len(additional)==9,"incomplete source record")
    for name, expected in frozen.items():
        loc = name if name not in MOVED else "reference218/"+name
        hash_check(HERE,loc,expected)
        if loc!=name:
            original=(HERE/loc).read_bytes()
            adjusted=original.replace(b"import bench218 as ",b"from reference218 import bench218 as ")
            adjusted=adjusted.replace(b'"bench218.py"',b'"reference218/bench218.py"')
            ensure(adjusted==(HERE/name).read_bytes(),"unapproved legacy change",name)
    for name,entry in additional.items():
        hash_check(HERE,name,entry["sha256"])
    for name,expected in (ext|POSTHOC).items():
        hash_check(HERE,name,expected)
    if (HERE/"SHA256SUMS").exists():
        checked=set()
        for line in (HERE/"SHA256SUMS").read_text(encoding="utf8").splitlines():
            h,name=line.split("  ",1)
            ensure(name not in checked,"duplicate release entry",name)
            checked.add(name)
            hash_check(HERE,name,h)
        ensure(set(OUTPUTS)|set(frozen)|set(additional)|set(ext)|set(POSTHOC)|{"results219.json"} <= checked,
               "release omissions")
    print("source lock and supplements",len(frozen),len(additional),len(ext),len(POSTHOC),flush=True)


def development():
    import tune_route219, tune219, mind219
    for label,study in (("tune_route219",tune_route219),("tune219",tune219)):
        x=read(label+".json")
        rows=x.pop("rows")
        ensure(study.summarize(rows)==x,"development selection",label)
    model=read("prior219.json")
    ensure(model["route"]==read("tune_route219.json")["selected"] and
           tuple(read("tune219.json")["selected"])==mind219.SCHEDULE and
           model["source"]==digest(HERE/"develop219.jsonl.gz") and model["n"]==39392,
           "training boundary")
    print("fit source, ordinary route and scheduling grids verified",flush=True)


def signature(row):
    fields=("scene","seed","epoch","actor","mode","steps","verified_firsts","fee",
            "queries","six_views_checked","effect_receipts","distinct_keys",
            "policies","actions_sha256","memory_calls","state_sha256","routes",
            "trace218_sha256","trace219_sha256","progress217","progress218","progress219",
            "blocks","switches","active","memory_peak_bound","scored","paired","referenced")
    return {k:row[k] for k in fields}


def recovery(base=HERE,backends=None):
    from kernel215 import BACKENDS,PHASES
    from continuity219 import SCENES, SEEDS, SHORT, LONG, LONG_SCENE, LONG_SEED
    backends=BACKENDS if backends is None else backends
    direct=(LONG_SCENE,LONG_SEED)
    short=dict(zip(SCENES,SEEDS,strict=True))
    seen={}
    total_exits=0
    for b in backends:
        doc=read("continuity_"+b+"219.json",base)
        golden = ([direct] if b=="native" else []) + list(short.items())
        ensure(b==doc["backend"] and [(c["scene"],c["seed"]) for c in doc["cases"]]==golden,
               "recovery population",b)
        ensure(doc["steps"]==sum(c["steps"] for c in doc["cases"]) and
               doc["exits"]==sum(c["interruptions"] for c in doc["cases"]),"totals",b)
        total_exits+=doc["exits"]
        for c in doc["cases"]:
            key=(c["scene"],c["seed"])
            long=key==direct
            sig=signature(c)
            ensure(seen.setdefault(key,sig)==sig and c["backend"]==b,"recovery signature",key,b)
            st=c["boundaries"]
            ensure(c["absolute_target_idempotent"] and c["interruptions"]==len(PHASES)
                   and tuple(v["cut"] for v in st[:-1])==PHASES
                   and tuple(v["target"] for v in st[:-1])==(LONG if long else SHORT)
                   and st[-1]["settled"]==c["steps"] and all(v["replayed"]<=64 for v in st),
                   "interruption boundaries",key)
            ensure(c["steps"]==c["distinct_keys"]==c["effect_receipts"]==c["six_views_checked"]
                   ==sum(c["policies"].values())==sum(c["routes"].values())==(10000 if long else 576),
                   "lost or duplicate step",key)
            q=c["progress219"]
            ensure(q["invited"]==q["pending"]+q["completed"]==c["progress217"]["offered"]["cross"]
                   and q["cancelled"]==0 and q["pending"]<=2 and q["cells"]<=8 and
                   all(q[k]==c["progress218"][k] for k in ("invited","completed","pending","authorized")),
                   "delayed labels",key)
            if b in ("sdk","rolling"):
                ensure(all(sum(r["plugins"][k] for r in st)>0 for k in ("searches","contexts")),
                       "inactive SDK")
            if b=="rolling":
                ensure(sum(r["plugins"]["rotations"] for r in st)>0,"missing rotation")
    for b in ("sdk","rolling"):
        if b not in backends:
            continue
        c=read("long_"+b+"219.json",base)
        last=c["intervals"][-1]
        ensure(signature(c)==seen[direct] and c["backend"]==b and c["reopened_at"]==last["at"]==10000,
               "long SDK recovery",b)
        ensure(last["contexts"]==313 and last["searches"]==c["memory_calls"]
               and last["indexed"]-last.get("copied",0)==c["verified_firsts"]
               and last.get("rotations",0)==(19 if b=="rolling" else 0)
               and all(x["active"]<=64 for x in c["intervals"]),"SDK integration counts",b)
    print("matching runtime signatures",len(seen),"traces,",total_exits,"forced exits",flush=True)
    return seen


def competition(tag):
    from bench219 import ARMS, EXTERNAL, OWN
    data=read(tag+".json")
    replay=read("physical_"+tag+".json")
    n=10000 if tag=="longrun219" else 1024
    ensure(data["worlds"]==320 and data["seeds"]==64 and data["steps"]==n and
           tuple(data["arms"])==ARMS and replay["trajectories"]==320*len(ARMS) and
           replay["steps"]==data["actions"]==320*n*len(ARMS) and
           replay["archive"]==digest(HERE/(tag+".jsonl.gz")),"policy roster",tag)
    fields=("gap","severe","longest") if n==10000 else ("gap","severe")
    all_results=data["means"]["all"]
    passes=[]
    for arm in ARMS:
        x=all_results[arm]
        phys=replay[str(n)][arm]
        steps=phys["steps"]
        ensure(steps==320*n and sum(phys["severe_by_need"])>=phys["high"],"coverage")
        near(x["gap"],fmean(x["need"]))
        near(x["severe"],phys["high"]/steps)
        near(x["longest"],phys["longest_sum"]/320)
        near(x["service"],phys["hits"]/steps)
        near(x["fees"]/n,phys["per_tick"]["fees"])
        near(x["tokens"],phys["tokens"]/320)
        for a,b in zip(x["severe_by_need"],phys["severe_by_need"],strict=True):
            near(a,b/steps)
        if n==10000:
            for k in ("gap","severe"):
                near(x[k],fmean(q[k] for q in x["periods"]))
        if arm==OWN:
            continue
        decisions=[]
        for k in fields:
            test=data["comparisons"][arm][k]
            near(test["mean"],all_results[OWN][k]-x[k])
            lo,hi=test["interval"]
            passed=(hi<0 if k=="gap" else hi<=(.01 if k=="severe" else 25.))
            ensure(lo<=hi and passed==test["passed"] and
                   test["lower"]+test["equal"]+test["higher"]==64,"test verdict",tag,arm,k)
            decisions.append(passed)
        ensure(all(decisions)==data["meets"][arm],"joint criterion",arm)
        if arm in EXTERNAL:
            passes.extend(decisions)
    ensure(len(passes)==data["external_total"] and sum(passes)==data["external_passed"] and
           all(passes)==data["external_all"],"external policy criteria",tag)
    print(tag,data["actions"],"actions",sum(passes),"/",len(passes),"external criteria",flush=True)
    return data


def short_window():
    import inspect219
    data=read("paired219.json")
    x=data["table"]["all"]
    n=x["n"]
    ensure(data["pairs"]==n==x["higher"]+x["lower"]+x["equal"] and
           data["main_steps"]==320*1536 and data["branch_steps"]==24*n,"paired coverage")
    near(x["gain"],x["no_D"]-x["yes_D"])
    near(x["gain"],fmean(x["gain_by_need"]))
    for key,value in dict(gain=x["gain"],need_null=x["zero"]-x["mse"],
                         need_time=x["prior"]-x["mse"],due=(x["due_yes"]-x["due_no"])/n,
                         change_constant=x["constant"]-x["brier"],
                         change_route=x["route"]-x["brier"]).items():
        near(data["tests"][key]["mean"],value)
    for k,item in data["examples"].items():
        if item is not None:
            v=inspect219.get(k)
            for arm in ("no","yes"):
                near(fmean(step["d"] for step in v[arm].pop("steps")),v[arm]["D"])
            serialized=json.loads(json.dumps({field:v[field] for field in item}))
            ensure(serialized==item,"pair example",k)
    print(n,"complete paired histories,",data["censored"],"censored",flush=True)


def secondary():
    import cost219
    from gate219 import rate
    cost=read("cost219.json")
    for k,v in cost219.summarize(cost["runs"]).items():
        ensure(cost[k]==v,"cost report")
    gate=read("gate219.json")
    census=read("physical_gate219.json")
    ensure(census["archive"]==digest(HERE/"gate219.jsonl.gz") and
           census["steps"]==gate["2048"]["actions"]+gate["10000"]["actions"] and
           gate["rate"]==rate(),"gate validation census")
    for n in ("2048","10000"):
        for m,x in gate[n]["means"].items():
            row=census[n][m]
            near(x["severe"],row["high"]/row["steps"])
            near(x["longest"],row["longest_sum"]/gate[n]["worlds"])
    for name,key in (("targets219","raw_sha256"),("logic219","archive_sha256")):
        ensure(read(name+".json")[key]==digest(HERE/(name+".jsonl.gz")),"raw digest",name)
    factual=read("factual219.json")
    ensure(factual["rate"]==gate["rate"] and factual["steps"]==128*5*1536 and
           factual["n"]==sum(q["n"] for q in factual["arms"].values()),"one-sided assessment")
    q=read("focus219.json")
    ensure(q["source"]==digest(HERE/"logic219.jsonl.gz") and q["family"]==18 and
           q["n"]==read("logic219.json")["219"]["overall"]["n"],"initial priority review")
    f=read("factors219.json")
    ensure(f["family"]==24,"factorial comparison count")
    for tag,count in (("main219","1024"),("longrun219","10000")):
        ensure(f[count]["digest"]==digest(HERE/(tag+".jsonl.gz")),"factorial inputs")
        comparisons=read(tag+".json")["comparisons"]["adaptive218"]
        for k,t in f[count]["means"].items():
            near(t["route"]+t["verification"],t["total"])
            if k in comparisons:
                near(t["total"],comparisons[k]["mean"])
    a=read("audit219.json")["results"]
    ensure(a["main_steps"]==1622016 and len(a["estimates"])==24 and
           all(t["passed"] for t in a["estimates"])==a["wide"],"stress conditions")
    ensure(read("couple219.json")["results"]["factual_steps"]==32*5*1024,"coupling study")
    guard=read("guard219.json")
    ensure(len(guard["rows"])==guard["worlds"]==20 and guard["totals"]["actions"]==10240 and
           all(sum(r["counts"][k] for r in guard["rows"])==v for k,v in guard["totals"].items()),
           "guard totals")
    access=read("access219.json")
    ensure(access["archive"]==digest(HERE/"access219.jsonl.gz") and
           access["actions"]==32*5*10000*4 and access["n"]==sum(r["n"] for r in access["summaries"])
           and len(access["contrasts"])==6 and len(access["prediction"])==5,"training access study")
    for mode,raw in (("one","one219"),("both","develop219")):
        filename=mode+"219.json"
        ensure(access["weights"][mode]==digest(HERE/filename) and
               read(filename)["source"]==digest(HERE/(raw+".jsonl.gz")),"direct learner",mode)
    regimes=read("regimes219.json")
    ensure(regimes["archive"]==digest(HERE/"regimes219.jsonl.gz") and
           regimes["actions"]==2850816 and regimes["original"]["family"]==6 and
           regimes["controlled"]["family"]==21,"regime comparison")
    print("independent studies, controls and resource measurements verified",flush=True)
    return a["wide"]


def quick():
    sources()
    files=read("results219.json")["files"]
    ensure(sorted(files)==OUTPUTS,"result file set")
    for name,expected in files.items():
        hash_check(HERE,name,expected)
    development()
    results=[competition(name) for name in GROUPS[:2]]
    short_window()
    wide=secondary()
    recovery()
    eligible=all(x["external_all"] and x["meets"]["passive219"] for x in results) and wide
    print("promotion criteria met:",eligible,flush=True)


def call(*args,output=None):
    args=list(map(str,args))
    print("running",*args,flush=True)
    env={**os.environ,"MEM0_TELEMETRY":"false","MKL_NUM_THREADS":"1","OMP_NUM_THREADS":"1",
         "OPENBLAS_NUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1"}
    r=subprocess.run([sys.executable,"-B",*args],cwd=HERE,env=env,
                     stdout=subprocess.PIPE,stderr=None,check=True)
    if output is not None:
        output.write_bytes(r.stdout)


def stats(jobs):
    for program,flag in (("test_rival219","--check"),("paired219","--recount"),
                         ("bench219","--recount"),("gate219","--check"),("factual219","--check"),
                         ("factors219","--check"),("targets219","--check"),("couple219","--quick"),
                         ("audit219","--quick"),("logic219","--check"),("guard219","--check"),
                         ("train_one219","--check"),("focus219","--check")):
        call(program+".py",flag)
    call("bench219.py","--recount","--long")
    call("access219.py","--check","--jobs",jobs)
    call("regimes219.py","--check","--jobs",jobs)


def compare(base,names):
    for name in names:
        if name.endswith(".gz"):
            # Deflate output can differ across zlib versions. Compare decoded records.
            for a,b in zip(load_rows(base/name),load_rows(HERE/name),strict=True):
                ensure(a==b,"trajectory mismatch",name)
        else:
            ensure(read(name,base)==read(name),"output mismatch",name)
        print("matches",name,flush=True)


def sample():
    """Regenerate the first patch world of each study, without using runner caches."""
    import access219, audit219, bench219, couple219, develop219, factual219, gate219
    import logic219, paired219, regimes219, targets219, train_one219, tune219, tune_route219
    from data219 import jsonline

    def same(before,after,label):
        ensure(jsonline(before)==jsonline(after),"fresh simulation differs",label)
        print("reproduced",label,flush=True)

    def row(stem,seed,version=None):
        for r in load_rows(HERE/(stem+"219.jsonl.gz")):
            k,s=(r["task"][:2] if "task" in r else (r["seed"],r["scene"]))
            if k==seed and s=="patch" and (version is None or r["version"]==version):
                return r
        raise AssertionError((stem,seed,version))

    for label,study in (("tune_route",tune_route219),("tune",tune219)):
        job=next(v for v in study.jobs() if v[1]=="patch")
        r=next(v for v in read(label+"219.json")["rows"] if v["scene"]=="patch")
        same(r,study.trial(job),label)
    route=read("tune_route219.json")["selected"]
    task=next(v for v in develop219.jobs() if v[1]=="patch")
    same(row("develop",task[0]),develop219.trial((task,route)),"paired training")
    same(row("one",task[0]),train_one219.factual((task,route)),"one-path training")
    for name,fn,entries in (
        ("main",bench219.trial,bench219.plans()),("longrun",bench219.trial,bench219.plans(True)),
        ("paired",paired219.simulate,paired219.jobs()),("factual",factual219.single,factual219.jobs()),
        ("targets",targets219.simulate,targets219.jobs()),("access",access219.trial,access219.jobs())):
        job=next(v for v in entries if v[1]=="patch")
        same(row(name,job[0]),fn(job),name)
    for n in (2048,10000):
        job=next(v for v in gate219.jobs() if v[1]=="patch" and v[3]==n)
        same(row("gate",job[0]),gate219.trial(job),("gate",n))
    for j in (0,1):
        job=regimes219.plans(j)[0]
        saved=next(r for r in load_rows(HERE/"regimes219.jsonl.gz") if tuple(r["task"])==job)
        same(saved,regimes219.trial(job),("regimes",job[1]))
    for v in (218,219):
        job=next(q for q in logic219.design(v) if q[2]=="patch")
        same(row("logic",job[1],v),logic219.world(job),("logic",v))
    a=read("audit219.json")
    for condition in audit219.CASES:
        k=audit219.SEEDS.start
        actual=audit219.trial(k,condition,"adaptive219")
        original=next(r for r in a["trajectories"] if r["seed"]==k and
                      r["case"]==condition and r["arm"]=="adaptive219")
        forks=[r for r in a["forks"] if r["seed"]==k and r["case"]==condition]
        same((original,forks),actual,("stress",condition))
    c=next(r for r in read("couple219.json")["trajectories"] if r["scene"]=="patch")
    same(c,couple219.trial(c["seed"],"patch"),"coupling")


def replay(out,jobs):
    params=("--out",out,"--jobs",jobs)
    for name in ("tune_route219","tune219","develop219","paired219","gate219","factual219"):
        call(name+".py",*params)
        compare(out,[name+".json"] if name.startswith("tune") else
                [name+".jsonl.gz"]+([] if name=="develop219" else [name+".json"]))
    call("targets219.py","--out",out)
    compare(out,["targets219.jsonl.gz","targets219.json"])
    call("train_one219.py","--single",*params)
    compare(out,["one219.jsonl.gz"])
    call("access219.py",*params)
    compare(out,["access219.jsonl.gz","access219.json"])
    call("regimes219.py",*params)
    compare(out,["regimes219.jsonl.gz","regimes219.json"])
    call("guard219.py","--check")
    for name in ("main219","longrun219"):
        extra=["--long"] if name=="longrun219" else []
        call("bench219.py",*extra,*params)
        compare(out,[name+".jsonl.gz",name+".json"])
    call("census219.py","--data",out,*params)
    compare(out,["physical_"+name+".json" for name in GROUPS])
    call("factors219.py","--data",out,"--out",out)
    compare(out,["factors219.json"])
    call("test_rival219.py","--study",output=out/"rival_check219.json")
    compare(out,["rival_check219.json"])
    for name in ("audit219","couple219"):
        call(name+".py","--check")
    for v in (218,219):
        call("logic219.py","--run",v,"--cache",out/"logic")
    call("logic219.py","--collect","--cache",out/"logic","--out",out)
    compare(out,["logic219.jsonl.gz","logic219.json"])
    call("focus219.py","--data",out,"--out",out)
    compare(out,["focus219.json"])


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--quick",action="store_true",help="default checks, no new simulation")
    p.add_argument("--stats",action="store_true",help="recount statistics and confidence intervals")
    p.add_argument("--sample",action="store_true",help="repeat fixed worlds without local caches")
    p.add_argument("--physical",action="store_true",help="replay action ledgers without the policy")
    p.add_argument("--tests",action="store_true",help="run the project's unittest suite")
    p.add_argument("--refit",action="store_true",help="fit the development model with training dependencies")
    p.add_argument("--sdk",action="store_true",help="replay all recovery and long SDK sessions")
    p.add_argument("--replay",action="store_true",help="regenerate native studies in a temporary directory")
    p.add_argument("--jobs",type=int,default=3)
    a=p.parse_args()
    if a.jobs<=0:
        p.error("positive concurrency required")
    quick()
    if a.tests:
        call("-m","unittest","discover")
    if a.sample:
        sample()
    if a.stats:
        stats(a.jobs)
    if a.physical:
        call("census219.py","--check","--jobs",a.jobs)
    if a.refit or a.replay or a.sdk:
        with TemporaryDirectory() as tmp:
            out=Path(tmp)
            if a.refit:
                call("fit219.py","--out",out)
                hash_check(out,"prior219.json",digest(HERE/"prior219.json"))
                for mode in ("one","both"):
                    call("train_one219.py","--fit-"+mode,"--out",out)
                    hash_check(out,mode+"219.json",digest(HERE/(mode+"219.json")))
            if a.replay:
                replay(out,a.jobs)
            if a.sdk or a.replay:
                backends=("native","graph","sdk","rolling") if a.sdk else ("native",)
                for b in backends:
                    call("continuity219.py",b,"--out",out)
                if a.sdk:
                    for b in ("sdk","rolling"):
                        call("long219.py","--backend",b,output=out/("long_"+b+"219.json"))
                ensure(recovery(out,backends)==recovery(HERE),"archived state mismatch")
    print("verified Alpha 219",flush=True)


if __name__=="__main__":
    main()
