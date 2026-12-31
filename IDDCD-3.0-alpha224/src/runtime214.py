"""Reproducible CLI and interactive line-oriented JSON adapter."""
import argparse as _arg214
import sys as _sys214
import json as _json214
from prev212 import ACTIONS212,encode212,submit212,_one212
from world213 import Individual213
from world214 import VERSION214,MODES214
from monitor214 import Observed214
from adaptive214 import Adaptive214
from lean210 import Lean210
from scenes214 import Habitat214


def _actor214(name,cap=6):
    if name=="213":
        return Individual213(714)
    if name=="lean":
        return Lean210(714)
    if name=="adaptive":
        return Adaptive214(714,cap=cap)
    return Observed214(714,mode=name,cap=cap)


def run214(seed,scene,steps,mode,cap=6,trace=False):
    a=_actor214(mode,cap)
    w=Habitat214(seed,scene)
    gap=severe=hits=tokens=queries=0
    for t in range(steps):
        act=a.decide(w.public,w.gaps)
        z=a.last
        packet=a.perspectives() if trace else None
        r=w.step(act,z["tokens"])
        a.receive(r)
        gap+=sum(r.gaps)/5
        hits+=int(any(r.intake))
        severe+=int(max(r.gaps)>=.75)
        tokens+=z["tokens"]
        queries+=int(act==6)
        if trace:
            event=dict(serial=t+1,views=packet,action=act,label=ACTIONS212[act],
                       gaps=r.gaps,intake=r.intake,expense=r.expense,
                       navigation=[z["expanded"],z["valued"]],tokens=z["tokens"],
                       counterfactual=a.counterfactual(),conditional=a.counterfactual(exclusive=True),
                       trust=a.trust.report(),models=a.models.report(),residual=a.detector.report())
            print(encode212(event))
    result=dict(mode=mode,gap=gap/steps,severe=severe/steps,service=hits/steps,
                nodes=(a.expanded+a.scanned)/steps,queries=queries,tokens=tokens)
    if isinstance(a,Observed214):
        result.update(generated=a.models.generated,granted=a.models.granted,
                      revoked=a.models.revoked,backoffs=a.backoffs,alarm=a.detector.first,
                      trust=a.trust.report())
    return result


def _live214(a):
    for line in _sys214.stdin:
        try:
            if len(line)>32000:
                raise ValueError("packet too long")
            req=_json214.loads(line,object_pairs_hook=_one212)
            ans=submit212(a,req)
            ans.update(views=a.perspectives(),models=a.models.report(),trust=a.trust.report(),
                       residual=a.detector.report())
            if "settle" in req:
                ans.update(cf=a.counterfactual(),exclusive_hypothesis=a.counterfactual(exclusive=True))
        except (TypeError,ValueError,RuntimeError,OverflowError,RecursionError) as exc:
            ans=dict(error=str(exc),settled=a.t)
        print(encode212(ans),flush=True)


def runtime214(argv=None):
    p=_arg214.ArgumentParser(description="IDDCD 3.0 Alpha 214　世界模型生成、竞争与撤权")
    p.add_argument("command",nargs="?",default="demo",choices=("demo","compare","trace","live"))
    p.add_argument("--seed",type=int,default=214)
    p.add_argument("--steps",type=int)
    p.add_argument("--cap",type=int,choices=range(1,13),default=6)
    p.add_argument("--scene",choices=("clean","switch","burst"),default="switch")
    p.add_argument("--mode",choices=MODES214+("adaptive",),default="full")
    args=p.parse_args(argv)
    if args.command=="live":
        _live214(_actor214(args.mode,args.cap))
        return
    n=args.steps if args.steps is not None else (8 if args.command=="trace" else 896)
    if n<1:
        p.error("steps must be positive")
    if args.command=="trace":
        run214(args.seed,args.scene,n,args.mode,args.cap,True)
        return
    names=("full","213","lean","no_models","local","no_latent","fixed_trust","adaptive") if args.command=="compare" else (args.mode,)
    print(f"{VERSION214}   场景 {args.scene}   世界 {args.seed}   {n} 拍")
    print("策略             平均缺口   严重占时   补入率   每拍图取点   测量   生成/授权/撤权")
    for mode in names:
        r=run214(args.seed,args.scene,n,mode,args.cap)
        changes=f"{r['generated']}/{r['granted']}/{r['revoked']}" if 'generated' in r else "—"
        print(f"{mode:<14} {r['gap']:8.5f} {r['severe']:9.2%} {r['service']:8.2%}"
              f" {r['nodes']:10.2f} {r['queries']:6d}    {changes}")
        if len(names)==1:
            print("首按残差报警位置",r["alarm"] or "未触发","　信任核对",r["trust"]["updates"],"次")
    print("单世界演示。adaptive 是追加探索，213 和 lean 使用各自原预算。")
    print("未核实设备结构时，换键结果保持未知。用 trace 查看逐拍证据。")


if __name__=="__main__":
    runtime214()
