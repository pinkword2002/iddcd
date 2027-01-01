"""Produce concise, unrounded-decision comparison tables from locked analyses."""
from argparse import ArgumentParser
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
TARGET = ROOT/"comparison226.md"
FULL = "adaptive226"
WHOLE = {
    "primary":("主对照", "main", ("adaptive225","adaptive224","native226","timer","anchor","local","plain")),
    "mechanism":("关闭或改变单一机制", "main", ("noopen226","mute226","unrated226","prior226",
                                           "nocue226","nonempty226","ungraded226","sham226")),
    "longterm":("不重置的长程运行", "long", ("adaptive225","timer","anchor","noopen226","mute226","prior226"))}
NAME = dict(adaptive225="Alpha 225",adaptive224="Alpha 224",native226="只用个人经验",
            timer="直接定时 24/6",anchor="独立锚定规则",local="局部规则",plain="无额外屏蔽",
            noopen226="禁止提前放行",mute226="禁时间节点决策",unrated226="跳过个人授权条件",
            prior226="固定时长先验",nocue226="关闭跨站恢复线索",nonempty226="禁止空接管",
            ungraded226="不检查放行错误率",sham226="打乱示范",prior="固定先验",solo="无跨站信号",
            hard="固定 24 步",smooth="指数余期",half="恒 0.5",stop1="本步禁止",
            stop12="禁止 12 步",wide12="全部解除 12 步",standard="24/6 教师",brief="8/0 教师",
            patient="48/12 教师",quorum="局部多数教师",sham="打乱建议",
            self="无示范",panel="匿名三来源",average="三列等权平均",slot0="预选第一列",
            slot1="预选第二列",slot2="预选第三列",mute="三来源禁票")
SCENES={"main":"复杂关系","guard":"风险保护","stable":"不变","single12":"短换","wide48":"广域长换",
        "pulses":"多次冲击","long":"长程"}


def read(name):
    return json.loads((ROOT/(name+".json")).read_bytes())


def delta(z,scale=100,digits=3):
    return f'{scale*z["mean"]:+.{digits}f}'


def interval(z,scale=100,digits=3):
    lo,hi=z["interval"]
    return f"[{scale*lo:+.{digits}f}, {scale*hi:+.{digits}f}]"


def result(z):
    return "更低" if z["improved"] else "更高" if z["worse"] else "未分出"


def percent(a,b=1):
    return f"{100*a/b:.3f}%" if b else "无样本"


def table(lines,head,rows):
    lines.extend(("","| "+" | ".join(head)+" |","|"+"---|"*len(head)))
    for row in rows:
        if len(row)!=len(head):
            raise RuntimeError(row)
        lines.append("| "+" | ".join(map(str,row))+" |")
    lines.append("")


def whole(lines,x,screen,prices):
    q=x["comparisons"]
    for family,(title,key,keys) in WHOLE.items():
        if set(keys)!=set(q[family]):
            raise RuntimeError("unreported comparator")
        values=x["estimates"][key]
        baseline=values[FULL]["metrics"]["S"]
        lines.extend(["## "+title,"",f'候选 S 为 **{percent(baseline)}**，共 {x["size"][key]["worlds"]} 个独立世界。'])
        rows=[]
        for name in keys:
            z=q[family][name]
            comparison=values[name]["metrics"]["S"]
            if abs(baseline-comparison-z["mean"])>1e-10:
                raise ValueError(name)
            rows.append([NAME[name],percent(comparison),delta(z),interval(z),result(z),
                         f'{z["lower"]} / {z["equal"]} / {z["higher"]}'])
        table(lines,["对照","对照 S","差值","校正区间","候选 S","低 / 同 / 高的世界数"],rows)
    decision=x["decision"]
    lines.extend(["## 风险检查","",f'登记的 5 万次重抽中，有 {decision["guard_passed"]} / 58 项的区间上界不高于容差。'
                  "S、C、D 的上限依次为 1、0.5、0.5 个百分点。L 和 Y 的上限分别为 25 步、12 步。"
                  "未通过表示无法排除超容差风险。全部上界见[主统计](stats226.json)。"])
    bad=[]
    for key in sorted(decision["unresolved"]):
        other,scene,m=key.split(".")
        z=q["protection"][key]
        unit=1 if m in ("L","Y") else 100
        bad.append([NAME[other],SCENES[scene],m,delta(z,unit),interval(z,unit),unit*z["margin"]])
    if bad:
        table(lines,["相对","情境","指标","差值","校正区间","上限"],bad)
    lines.append("")
    change=read("pulse226")
    key=change["item"].split("/")[1]
    original=q["protection"][key]
    if change["first"]!=original["interval"] or original["mean"]!=change["exact"]["mean"]:
        raise ValueError("wrong protection data")
    lines.append("**反复冲击时的触顶风险处于边界。** 48 个世界中，C 为至少一个需要缺口达到 1 的时间占比。"
                 f'226 减 225 的平均增量为 {delta(original)} 个百分点，容差为 0.5 个百分点。'
                 "对同一批世界重抽，只有这一项的保护判断发生变化。")
    checks=[]
    for name,points,passed in (("登记 50,000 次",change["first"],change["registered"]),
                                ("补充 500,000 次",change["second"],change["replicated"]),
                                ("精确重抽分布",change["exact"]["interval"],change["exact"]["passed"])):
        checks.append([name,interval({"interval":points},100,4),"通过" if passed else "未排除超限"])
    table(lines,["计算方法","校正区间（百分点）","本项保护"],checks)
    lines.extend(["精确计算仅复核这项发生变化的比较，未对其他 57 项逐一做精确枚举。"
                  "复核消除了有限次随机重抽的误差，原始世界的数量仍为 48。"
                  "不能确认真实风险超限，也不能确认全部保护稳健通过。"
                  "参见[计数代码](pulse226.py)及[计算结果](pulse226.json)。",""])
    lines.append("进入下一步升级讨论需要主组和长程均优于 225、直接定时和锚定规则，同时通过全部风险保护。"
                 +("本轮达到讨论条件。" if decision["promotion_discussion"] else "本轮未达到讨论条件。"))
    lines.extend(["","## 规则、放行与开销","",
        "同一版本可被放行多次。首次可见按每个版本第一次解除额外隔离且未被普通票挡回计数。"
        "当前用途正确既可能是已经恢复，也可能是该版本从未失效。"])
    rows=[]
    for key in ("main","guard","long"):
        a=x["estimates"][key][FULL]
        b=a["admission"]
        t=screen["screen"][key]
        rows.append([SCENES[key],a["paths"],b["accepted"],b["exact"],b["presided"],
                     b["lost"],b["revived"],t.get("first",0),percent(t.get("first_wrong",0),t.get("first",0))])
    table(lines,["组别","轨迹","学得","精确式","曾决策","曾撤权","再获权","首次可见","其中仍错"],rows)
    rows=[]
    for name in (FULL,"adaptive225","timer","anchor","noopen226","native226"):
        p=prices["median"][name]
        rows.append(["候选" if name==FULL else NAME[name],f'{p["pre_us"]:.1f}',f'{p["post_us"]:.1f}',
            f'{p["ratio226"]:.2f}',"未测" if p["state_bytes"] is None else f'{p["state_bytes"]/1024:.1f}'])
    table(lines,["策略","撤源前 μs/步","撤源后 μs/步","候选耗时倍数","快照 KiB"],rows)
    lines.append("CPU 只计决策和接收。倍数为 12 个同场景撤源后耗时比的中位数，单列的两项中位数不可直接相除。"
                 "计时受机器负载影响。费用单位是模拟环境的收费规则，未对实际 CPU 时间折价。")


def challenges(lines,rival,audit):
    lines.extend(["","## 独立竞争与反向审查","",
        "[竞争试验](rival226.md)针对先恢复一半站点的情境。"
        "112 个世界各自经历两个未来，后续其余站恢复或改变用途，两种未来等权。每条路径撤源后 1,216 步。"
        "表中列出候选与全部对手的合并比较。两个未来各自的结果、交互和其他对手间比较见[预先登记的 23 项](rival226.json)。"])
    s=rival["outcomes"]["both"]
    rows=[]
    for other in ("adaptive225","adaptive224","timer","anchor","mute226","noopen226","local","plain"):
        z=rival["contrasts"][FULL+"-"+other+"/both"]
        if abs(s[FULL]["S"]-s[other]["S"]-z["mean"])>1e-12:
            raise ValueError(other)
        rows.append([NAME[other],percent(s[FULL]["S"]),percent(s[other]["S"]),delta(z),interval(z),result(z)])
    table(lines,["对照","候选 S","对照 S","S 差值","校正区间","候选 S"],rows)
    guard=sum(v["passed"] for v in rival["protection"].values())
    lines.extend([f"本组风险保护通过 {guard}/18 项。",
        "","[独立反向审查](audit226.md)让 96 个世界在每轮开站时各有六个未来。"
        "S40 只计每轮第 9 至 48 步。前两项比较沿用各策略自身的历史。"
        "最后一项从 226 的开站前状态分叉，只禁用本轮的主动放行。"
        "每列给出 226 减对照及其校正区间，前两列差值同属整机族，最后一列差值属于干预族。"])
    kinds=dict(quick16="短换",long16="长换",island="局部恢复",other8="分批恢复",
               mixed8="交错恢复",relapse="复发")
    rows=[]
    for kind,label in kinds.items():
        one=audit["rates"][kind]
        values=[label,percent(one[FULL]["S40"])]
        for control in ("adaptive225","timer","noopen226"):
            family="intervention" if control=="noopen226" else "whole"
            z=audit["tests"][family][kind+"/"+FULL+"-"+control+"/S40"]
            if abs(one[FULL]["S40"]-one[control]["S40"]-z["mean"])>1e-12:
                raise ValueError((kind,control))
            values.append(delta(z)+" "+interval(z))
        rows.append(values)
    table(lines,["未来","226 的 S40","减 225","减直接定时","减同史禁放行"],rows)
    detail=audit["ambiguity"]
    lines.append(f'覆盖开站全部 94 步的保护通过 {audit["passed"]}/36 项。'
                 f'短换与复发尚未产生可区分回执时，发现 {detail["records"]:,} 个站点时刻的旧记录只在一支正确。'
                 f'其中 {detail["opened"]:,} 个获准放行，{detail["held"]:,} 个继续隔离。'
                 "此项描述的是旧记录的可辨识性。只有实际行动与结算才反映缺口变化。"
                 "其余干预及 225 短长效应复验见[全部 59 项](audit226.json)。")


def life(lines,x):
    z=x["counts"]
    lines.extend(["","## 持续时间与恢复证据","",
        f'{x["worlds"]} 个世界共记录 {z["starts"]:,} 次新冲突。按世界、时刻去重后，'
        f'{read("order226")["counts"]["times"]:,} 个时点共有 {z["queries"]:,} 条站点预报。'
        f'在 144 步内实际回到旧用途 {z["physical"]:,} 次，亲验确认 {z["confirmed"]:,} 次。'
        f'在实际首次回归时或之后又观测到异常的有 {z["violations"]:,} 次。'
        "每条预报平均五个预测期的 Brier 损失。按世界平均，差值用原损失单位，越低越好。"])
    rows=[]
    for g,label in (("start","发现时"),("later","后续")):
        d=x["forecast"][g]
        for k in ("prior","solo","hard","smooth","half"):
            if k not in d["comparison"]:
                continue
            e=d["comparison"][k]
            rows.append([label,NAME[k],f'{d["mean"]["learned"]:.5f}',f'{d["mean"][k]:.5f}',
                         delta(e,1,5),interval(e,1,5),result(e)])
    table(lines,["时点","对照","候选","对照损失","差值","校正区间","候选损失"],rows)
    rows=[]
    for k in ("1","2"):
        q=x["witness"].get("all."+k,{})
        n=q.get("n",0)
        rows.append([k,n,*[percent(q.get(name,0),n) for name in ("local12","group","group12")]])
    table(lines,["第几个不同站点","见到的窗口","本站维持 12 步","全组当下恢复","全组维持 12 步"],rows)
    lines.append("第二站回执来自能再测到其他站点的窗口。分母会变，二者相减不能估计多核验一站的收益。")
    lines.extend(["","## 首次放行后，同一经历的四条路径","",
        f'2,304 个窗口中 {z["triggers"]:,} 个触发。其余窗口的差值为零。'
        "下表 S 差值以所有窗口为分母。行动分歧率以触发窗口为分母。"])
    rows=[]
    for rule in ("stop1","stop12","wide12"):
        for h in (12,48,192):
            label=rule+"."+str(h)
            q=x["contrasts"][label]
            a=x["forks"]["all."+label]
            rows.append([NAME[rule],h,percent(a["command"],a["n"]),delta(q),
                         interval(q),result(q)])
    table(lines,["干预","时段","行动曾不同","S 差值","校正区间","候选 S"],rows)

    lines.extend(["","## 恢复线索和版本错误","",
        "只计每条记录第一次放行且未被普通投票挡回的时刻。下表来自最初的时长试验，以额外规划视图为准。"
        "旧版本正确可能由恢复或从未失效造成。各项为事件比例，不按世界再平衡。"])
    rows=[]
    for key,label in (("all","全部"),("related","相关用途"),("other","其他用途"),("duration","仅时长")):
        v=x["offers"]["first."+key]
        rows.append([label,v["n"],v["wrong"],v["restored"],v["intact"],
                     percent(v["wrong"],v["n"]),percent(v["safe4"],v["n"])])
    table(lines,["主线索","首次可见","错误","已经复原","从未失效","当下错误率","连续四步可用"],rows)
    rows=[]
    for key,label in (("start","发现时"),("later","后续")):
        for h in (1,8,24,48,96):
            v=x["areas"][key+"_h"+str(h)]
            rows.append([label,h,percent(v["pred"]),percent(v["truth"]),percent(v["personal"])])
    table(lines,["时点","预测期","预测尚未回归","物理上尚未回归","个人尚未确认"],rows)
    lines.append("各预测期按全部预报描述，区别于按世界等权的主要误差。"
                 "同刻多站预报的[顺序修正](order226.md)保留原始数据和全部比较。")


def transfer(lines,x):
    lines.extend(["## 换教师与选来源","",
        "128 个新世界，前 1,024 步只让时间程序接受示范。原始屏蔽集合的 F1 在共同亲验流上计算。"
        "各策略再独立行动 1,344 步。三名教师按轮次共享一份建议预算。"])
    a=x["all"]["arms"]
    rows=[]
    for name in ("standard","brief","patient","anchor","quorum","sham","panel","mute","self","timer"):
        z=a[name]
        m=z.get("model",{})
        score=z.get("f1",{}).get(name)
        rows.append([NAME[name],m.get("accepted","—"),m.get("exact","—") if name in ("standard","brief","patient") else "—",
            "—" if score is None else f"{score:.4f}",m.get("used","—"),percent(z["metrics"]["S"]),z["harm"]])
    table(lines,["策略","学得","精确式","匹配 F1","曾决策","S","比无示范高逾 1 点的世界"],rows)
    lines.append("来源辨识采用交叉匹配 F1 减正确匹配 F1。负差支持区分来源。")
    table(lines,["两位教师","F1 差","校正区间"],[[" 与 ".join(NAME[n] for n in k.split("_")),
              delta(v,1,4),interval(v,1,4)] for k,v in sorted(x["identity"].items())])
    rows=[]
    for m in ("self","standard","timer","brief","patient","anchor","quorum","sham","slot0","average"):
        v=x["policy"][m]
        rows.append([NAME["panel"],NAME[m],delta(v),interval(v),result(v)])
    for k,v in sorted(x["specific"].items()):
        first,second=k.split("_")
        rows.append([NAME[first],NAME[second],delta(v),interval(v),result(v)])
    table(lines,["待检策略","对照","S 差值","校正区间","待检 S"],rows)
    lines.append("自主选源与指定单一教师采用相同的总查询预算。每位来源单独可见的示范量不同。"
                 "三列等权平均只表示事先随机固定位置的期望，不能按事后收益选列。")


def context(lines,z):
    label=dict(reset="换境清除",fixed="换境用固定先验",continuous="不重置",
               same="按原日历",rotate="重映射",pooled="两种未来等权")
    p=z["source"]
    lines.extend(["","## 补充试验　切换情境后保留哪一部分","",
        f'64 个新世界中有 {p["eligible"]} 个来源取得跨境保留资格，'
        f'其中 {p["same_rule"]} 个与固定先验表达式完全相同。'
        "保留组只携带时间表达式。除不重置组外，换境后都须重新获得决策权。"
        "每种未来 1,344 步，同一世界的两种未来配对。"])
    rows=[]
    for env in ("same","rotate","pooled"):
        a=z["panels"][env]
        for name in ("reset","fixed","continuous"):
            info=z["comparisons"][env+"."+name]
            rows.append([label[env],label[name],percent(a["carry"]["S"]),percent(a[name]["S"]),
                         delta(info),interval(info),result(info)])
    table(lines,["未来","对照","保留组 S","对照 S","差值","校正区间","保留组方向"],rows)
    d=z["panels"]["pooled"]["carry"]
    lines.append(f'两种未来共 {d["contexts"]} 个接收情境。'
                 f'{d["granted"]} 个取得资格，{d["authority"]} 个实际使用决策权，'
                 f'{d["withdrawn"]} 个被撤权，{d["recovered"]} 个再次获权。'
                 "不重置组还保留其他记忆，组间差距不能全归因给时间表达式。")
    lines.extend(["","## 重抽次数的敏感性",""])
    r=read("sensitivity226")
    lines.append("58 项风险保护的每个校正尾部在原 50,000 次重抽中仅约 22 个样本。"
                 "将同一批世界用独立随机流重抽 500,000 次，"
                 f'79 项判据中有 {len(r["flip"])} 项改变通过状态，'
                 f'{len(r["review"])} 项需注意蒙特卡洛误差。'
                 "这项补算没有增加世界数，仍按原登记判定。见[数值复核](sensitivity226.json)。")


def mechanism(lines,a,trace):
    lines.extend(["","## 规则提取和实际使用","",
        f'另取 {a["worlds"]} 个世界，{a["admitted"]} 个通过示范检验。'
        f'{a["exact"]} 个表达式完整匹配 24/6，{a["tied"]} 个拟合期有多个并列最优。'
        "X 和 G 携带撤源时的节点、当地时钟与个人计数。"
        "X 由研究者强制放入同一直接接口。G 接受个人许可与紧迫度约束，失去许可则停止额外干预。"
        "N 再允许旧结构回退。F 恢复主动放行。均保留原有局部推断。"])
    names=dict(P="无额外规则",T="直接定时",X="只用学得的节点",G="加个人许可",
               N="网络回退，禁放行",F="完整候选")
    table(lines,["路径","规则","严重时间占比 S"],
          [[key,name,percent(a["proportion"][key])] for key,name in names.items()])
    rows=[]
    for name in ("T-P","X-P","X-half","X-T","G-X","N-G","F-N","F-T","F-P"):
        z=a["contrasts"][name]
        counts=trace["summary"].get(name)
        def n(field):
            return counts["times"][field]["n"] if counts else "—"
        rows.append([name if name!="X-half" else "X−(T+P)/2",delta(z),
                     interval(z),result(z),n("mask"),n("command"),
                     counts["earlier_price_or_lookup"] if counts else "—",
                     counts["identical"] if counts else "—"])
    table(lines,["按前减后","S 差值","校正区间","前者","屏蔽不同","命令不同",
                 "费用或调用先变","完全同轨"],rows)
    keep="达到" if a["above_half"] else "未达到"
    lines.append(f'单独提取的规则{keep}保留超过一半平均定时收益的联合判据。'
        "后四列单位为世界。费用、跨站核验或检索任一项先于动作变化，含动作始终一致的世界。"
        "完全同轨要求逐步命令、计费、检索、反馈标记和额外屏蔽均相同。"
        "若只有少量不同，重抽区间可能过窄。未观察到差异不能推出普遍等效。"
        "F−T 等于 X−T、G−X、N−G 和 F−N 的和。这是特定替换顺序，N−G 含外围计算和后续反馈。"
        "原始明细中 X/G 的 acted 计非空屏蔽，N/F 计主动放行。G 的 granted 计个人许可，N/F 计实际决策权。二者均不得直接相减。"
        "见[逐步路径对比](path226.json)和[试验预案](bridge226_plan.md)。")


def finite(lines,n):
    x=n["contrasts"]["G-X"]
    lines.extend(["","### 极少数世界发生变化时","",
           f'G−X 只在 {x["changed"]}/128 个世界改变严重步数。原区间靠近零，'
           f'事后按同一经验分布[精确计算全部九项](precision226.py)的重抽分位数。'
           f'G−X 的极限百分位区间为 {interval(x,100,5)} 个百分点。'
           f'这九项中有 {len(n["different"])} 项改变方向判定。'
           "这里仅消除重抽次数的数值误差。观察到不同结果的世界仍然很少，不能因此判定真实风险已知。"
           "正式结论仍用最初的 50,000 次重抽。详见[精确计数](precision226.json)。"])


def learning(lines,x):
    c=x["counts"]
    lines.extend(["","## 影子检验　数值预测能否内化","",
        "沿用上面完整候选的个人回执，不新增世界或真实行动。原时长组中表现较好的经验曲线由研究者提名。"
        f'在 {x["worlds"]} 个世界中共取 {c["lessons"]:,} 份 20 位建议。'
        f'整行打乱时可移动 {c["movable"]:,} 份，实际改变 {c["changed"]:,} 份。'
        f'撤源后有 {c["queries"]:,} 个新异常可完整核对五期，剔除无预报世界 {len(x["excluded"])} 个。'
        f'正常学生 {c["grouped"]} 次保留分组，乱序学生 {c["sham_grouped"]} 次。'
        f'{c["eligible"]} 位个体有足够的个人证据，其中 {c["used"]} 位采纳学生，其他保留原生。'])
    names=dict(T="持续运行的经验预测器",N="原生时长",S="学生",M="同批建议均值",
               R="同一时间块乱序",A="据个人反馈授权")
    table(lines,["记号","预报","相对物理真值的 Brier","与经验教师的平方误差"],
          [[k,n,f'{x["truth"][k]:.5f}',f'{x["fidelity"][k]:.5f}'] for k,n in names.items()])
    rows=[]
    for family,goal,keys in (("match","教师",("S-M","S-R","S-N","centered")),
                             ("loss","物理真值",("T-N","S-N","S-M","S-R","S-T","S-half","A-N","A-S"))):
        for name in keys:
            note={"centered":"去每期均值 S−M","S-half":"S−(N+T)/2"}.get(name,name)
            z=x[family][name]
            rows.append([goal,note,delta(z,1,6),interval(z,1,6),result(z)])
    table(lines,["评价参照","误差之差","差值","校正区间","前者损失"],rows)
    flag=lambda key:"通过" if x[key] else "未通过"
    lines.append(f'超出平均值的条件规律判据{flag("structure")}，保留过半预测收益的判据{flag("above_half")}。'
                 "二者各需同时满足预案三项条件。每个世界等权，十二项同族校正。"
                 "S−(N+T)/2 比较三者的损失。后半段的 T 仅供事后评分。"
                 "见[预案](distill226_plan.md)和[逐世界差值](distill226.json)。")


def sources(lines,x):
    lines.extend(["","## 外部恢复线索能否触发放行","",
        "根据最初时长组的错误分布提出问题，再用 128 个新世界检验。"
        "这里的分类仅限制主线索能否实际触发放行。所有条件均保留个人实测、反证检查和评分过程。"
        "没有把原同史分支和本组行动混在一起。每条轨迹实际观察撤源后 2,688 步。"])
    names=dict(full="完整策略",linked="禁其他用途",other="禁相关用途",
               time="只许时长",none="停用放行")
    rows=[]
    for k,name in names.items():
        v=x["summary"][k]
        c=v["counts"]
        rows.append([k,name,percent(v["metrics"]["S"]),c["new"],c["wrong"],c["correct"],
                     percent(c["wrong"],c["new"])])
    table(lines,["代号","限制","S","首次可见","当时错误","当时正确","可见后错误率"],rows)
    lines.append("最后一列按受影响的旧版本数计算。可见集受行动和过滤共同影响。"
                 "错误数量比较以全部步数为分母，正确条数减少也可能代表损失了原本有用的机会。")
    vals=[]
    for k in ("linked-full","other-full","time-full","none-full","linked-none",
              "linked-time","other-time","time-none","interaction"):
        z=x["behavior"][k]
        vals.append(["交互项" if k=="interaction" else k,delta(z),interval(z),result(z)])
    table(lines,["路径","S 差值","校正区间","差异"],vals)
    lines.append("交互项为 full−linked−other+time，对长期联用和学习反馈的共同作用作描述。")
    rows=[]
    for k in ("linked","other","time"):
        for feature,label in (("wrong","错误"),("correct","正确")):
            z=x["first"][k+"."+feature]
            rows.append([names[k],label,delta(z,1,4),interval(z,1,4),result(z)])
    table(lines,["减完整策略","首次记录","每千步条数差","校正区间","条数"],rows)
    rows=[]
    for k,z in sorted(x["guards"].items()):
        scale=1 if k in ("L","Y") else 100
        rows.append([k,delta(z,scale),interval(z,scale),scale*z["margin"],"通过" if z["passed"] else "未过"])
    table(lines,["仅禁其他用途相对完整策略","差值","校正区间","上界容差","保护"],rows)
    lines.append("SS、SL、LS、LL 分别为快快、快慢、慢快、慢慢，比较各自的 S。"
                 f'保护通过 {x["guard_passed"]}/8 项。按[补充判据](cue226_plan.md)，该限制'
                 +("可作为下一版优先候选。" if x["prioritize"] else "未达到优先推荐条件。")
                 +"该问题是从另一批世界的错误中提出，不能回填原定升级标准。")


def render():
    lines=["# IDDCD 3.0 Alpha 226 对照结果","",
        "[简短记录](Alpha-226-notes.md) · [整机](plan226.md) · [时长与同史试验](duration226_plan.md) · [教师](school226_plan.md)",
        "","除另有注明，差值为候选减对照，单位为百分点。S 是行动后任一需要缺口达到 0.75 的时间占比，"
        "C 是达到 1 的占比，D 是五项平均缺口。L 为连续严重最长步数，Y 为同一需要连续严重最长步数。"
        "均从撤源后统计，较低有利。区间以独立世界配对重抽 50,000 次，按预定比较族作双侧 95% Bonferroni 校正。"
        "跨试验未统一校正。判定使用未舍入的数值。区间含零不能证明等效。",""]
    whole(lines,read("stats226"),read("check226"),read("cost226"))
    challenges(lines,read("rival226"),read("audit226"))
    life(lines,read("duration226"))
    lines.extend(["## 补充预测对照","",
        "经验生存曲线只用已经成熟的个人回执。这项补充分析晚于主要试验登记，使用同一批时长世界。"
        "以下为候选减经验基线的 Brier 差。最后一列放宽同步假设，仅按亲验约束可行复原日期，"
        "给出损失差可能落入的外界。该界没有抽样置信度。"])
    curves=read("hazard226")["forecast"]
    rows=[]
    for group,title in (("start","发现时"),("later","后续")):
        t=curves[group]
        rows.append([title,f'{t["learned"]:.5f}',f'{t["empirical"]:.5f}',
                     delta(t,1,5),interval(t,1,5),interval(dict(interval=t["bounds"]),1,5)])
    table(lines,["时点","候选","经验基线","差值","校正区间","只用回执的界"],rows)
    sources(lines,read("cue226"))
    lines.append("")
    transfer(lines,read("school226"))
    mechanism(lines,read("bridge226"),read("path226"))
    finite(lines,read("precision226"))
    learning(lines,read("distill226"))
    context(lines,read("context226"))
    return "\n".join(lines).rstrip()+"\n"


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    value=render()
    if args.write:
        with TARGET.open("x",encoding="utf-8") as f:
            f.write(value)
    if TARGET.read_text("utf-8")!=value:
        raise SystemExit("comparison table differs")
    print("comparison verified",len(value))
