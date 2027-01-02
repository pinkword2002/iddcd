"""An offline individual with recorded observations and an optional policy comparison."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from example225 import steps
from read227 import predictions
from example226 import learned
from mind227 import Individual227
from mind239 import Individual239,MODES
from mind226 import Individual226
from mind225 import Individual225
from rights223 import flags

CUT=1024
CONTROLS=("adaptive227","rule227","anchor","timer","scope239","single239")
OPTIONS=tuple(k for k in dict.fromkeys((*MODES,*CONTROLS)) if k!="pilot227")


def fixture():
    name="example_world227.json"
    content=(__loader__.get_data(name) if hasattr(__loader__,"archive")
             else Path(__file__).with_name(name).read_bytes())
    return json.loads(content)


def make(mode,stream):
    if mode=="anchor":
        from rival226 import Rival226
        return Rival226(stream=stream)
    if mode=="timer":
        from rival225 import Rival225
        return Rival225(stream=stream,rule=mode)
    if mode in MODES:
        return Individual239(stream=stream,mode=mode,teacher_steps=CUT)
    cls={"adaptive225":Individual225,"adaptive226":Individual226}.get(mode,Individual227)
    return cls(stream=stream,mode=mode,teacher_steps=CUT)


def simulate(mode="adaptive239"):
    if mode not in OPTIONS:
        raise ValueError("unknown example mode")
    scene=fixture()
    a=make(mode,scene["stream"])
    new=isinstance(a,Individual227)
    digest=sha256()
    commands=bytearray()
    events={}
    transitions=[]
    cost=severe=cap=checks=0
    gaps=[0.]*5
    if new:
        p=a.network222.program
        prev=0,0
    for cmd,fee,receipt in steps(a,scene):
        t=a.t
        commands.append(cmd)
        digest.update(bytes([cmd])+fee.to_bytes(2,"little"))
        if t==CUT:
            history=digest.hexdigest()
            if new:
                samples=a.report222()["teacher_labels"]
                before=a.report227()
                if (a.teacher222 is not None or not p.sealed or p.search or p.book or
                        p._clock or p._size or p._release or p._target or
                        a.network222.imitation or a.network222.sources or a.network222.examples):
                    raise RuntimeError("teacher not removed")
        if t<=CUT:continue
        cost+=fee
        checks+=cmd==6
        severe+=max(receipt.gaps)>=.75
        cap+=max(receipt.gaps)>=1
        for i,d in enumerate(receipt.gaps):
            gaps[i]+=d
        if not new:continue
        now=p.grants+p.revoked,p.exception_grants+p.exception_losses
        if prev!=now:
            transitions.append(dict(step=t,timer=p.live,exception=p.exception_live,events=now))
            prev=now
        plan=a._report227
        if isinstance(a,Individual239):
            decision=a._report239
            if decision["choice"]!="reference" and "deviation" not in events:
                events["deviation"]=a.trace239
            if a.cal229.last and "grade" not in events:
                events["grade"]=dict(step=t,observation=a.cal229.last)
        if "forecast" not in events:
            forecasts=predictions(a)
            if forecasts:
                events["forecast"]=dict(step=t,**forecasts[0])
        if plan["trial"] and plan["trial"] not in events:
            which=plan["trial"]
            x=plan[which]
            events[which]=dict(step=t,tag=x["key"][1],p=x["p"],accepted=x["selected"],
                raw=x["raw"],forecast=x["forecast"],cmd=cmd)
        if plan["released"] and "release" not in events:
            site,=plan["released"][:1]
            item=next(x for x in plan["scores"] if x["version"][0]==site)
            events["release"]=dict(step=t,action=cmd,rights=flags(plan["local_rights"]),
                all_released=plan["released"],evidence=item,high=plan["high"])
        if plan["source"]=="program" and "takeover" not in events:
            events["takeover"]=dict(step=t,baseline=plan["baseline"],proposed=plan["proposed"],
                rights=flags(plan["rights"]),high=plan["high"],action=cmd)
        for start,key,h,p0,selected,count,tokens,probes,forecast,score in a.value227.last:
            label="mature"+str(h)
            if label not in events:
                events[label]=dict(step=t,start=start,scope=key[0],chance=p0,accepted=selected,
                             severe=count,tokens=tokens,probes=probes,forecast=forecast,weighted=score)
    n=a.t-CUT
    result=dict(version="239",world=scene["seed"],scene=scene["case"],mode=mode,steps=a.t,
        cut=CUT,warm_digest=history,events=events,action_digest=digest.hexdigest(),
        after=dict(steps=n,severe=severe,S=severe/n,cap=cap,C=cap/n,fee=cost,checks=checks,
                   D=sum(gaps)/(5*n),mean_needs=[q/n for q in gaps]))
    if new:
        result.update(samples=samples,summary=a.report227(),at_cut=before,history=transitions)
    if isinstance(a,Individual239):result["progress239"]=a.report239()
    return result,bytes(commands)


def compare(mode):
    row,commands=simulate(mode)
    panel={}
    for name in dict.fromkeys(("adaptive239",*CONTROLS)):
        if name==mode:continue
        other,actions=simulate(name)
        if other["warm_digest"]!=row["warm_digest"]:
            raise RuntimeError("mismatched teaching history")
        panel[name]=dict(after=other["after"],action_digest=other["action_digest"],
                         changed=sum(x!=y for x,y in zip(commands,actions,strict=True)))
    return dict(row,paired=panel)


def run(argv=None):
    parser=ArgumentParser(description="开发示例，离线运行，不写入个人状态。")
    parser.add_argument("--policy",choices=OPTIONS,default="adaptive239")
    parser.add_argument("--compare",action="store_true",help="比较旧版、直接规则和机制对照")
    parser.add_argument("--json",action="store_true")
    opt=parser.parse_args(argv)
    data=compare(opt.policy) if opt.compare else simulate(opt.policy)[0]
    if opt.json:
        print(json.dumps(data,sort_keys=True,ensure_ascii=False,allow_nan=False))
        return
    print("IDDCD 3.0 Alpha 239 · 单个合成世界",data["world"],data["mode"])
    print(f"共 {data['steps']} 步。第 {CUT} 步后仅凭个人回执继续行动。")
    if "summary" in data:
        x=data["summary"]
        y=x["expression"]
        print("学到的时间规则为",learned(y["expr"]))
        print("例外表达式",list(y["exception"]["expr"]),"通过验证",y["exception"]["validated"])
        print("整组接管",x["permission"]["used"],"步，局部放行",x["permission"]["accepted"],"条。")
        print("整组与单条随机次数",x["credit"]["trials"],"两段成熟回执",x["credit"]["grades"])
        for name,title in (("release","单条或整批放行"),("group","整组随机核验"),
                ("local","单条随机核验"),("mature48","48 步收益结算")):
            e=data["events"].get(name)
            if e:
                print(f"第 {e['step']} 步首次出现{title}。")
    if "progress239" in data:
        rep=data["progress239"]
        detail=rep["counters"]
        print(f"改道 {detail['changed']} 次，其中逐条评估后收紧放行 {detail['local']} 次，整组退回 {detail['group']} 次。")
        print(f"已结算 {rep['calibration']['graded']} 个预报窗口，个人局部结构峰值 {rep['growth']['peak']}。")
    z=data["after"]
    print(f"撤源后 {z['severe']}/{z['steps']} 步至少一项缺口严重，占 {z['S']:.3%}。")
    for k,r in data.get("paired",{}).items():
        print(f"{k:14s} 严重占比 {r['after']['S']:7.3%}，{r['changed']} 步命令不同。")
    print("开发样例只演示机制。正式结论见独立样本的研究记录。")
    print("行动与代价摘要",data["action_digest"])


if __name__=="__main__":
    run()
