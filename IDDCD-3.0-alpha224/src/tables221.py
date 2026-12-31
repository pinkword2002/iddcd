"""Build the research tables directly from checked, full-precision output."""
from argparse import ArgumentParser
from pathlib import Path
import json
from data219 import HERE
from check218 import require

OWN="adaptive221"
FOUR=("adaptive220","local","confirm","rival221")
CONTROLS={"adaptive221":"完整候选","adaptive220":"上版","local":"单站触发两类暂停","confirm":"两站确认",
           "rival221":"独立简化对手","mute12":"固定暂停且不检索","unprotected220":"上版去保护",
           "repair220":"上版只保留路线修复","shadow":"默认参照","independent221":"去邻接修正",
           "fixedscope221":"固定广域","fixedtime221":"固定期限","nolearn221":"去跨事件先验",
           "undamped221":"去紧迫折减","passive221":"去用途绕行","nocross221":"去全部交叉绕行",
           "early221":"尽早查","later221":"延后查","noassist221":"去定向保护","blank221":"只暂停"}
TITLES={"single12":"两站 12 步","single48":"两站 48 步","near12":"同区四站 12 步",
        "near48":"同区四站 48 步","split12":"分散四站 12 步","split48":"分散四站 48 步",
        "wide12":"整类八站 12 步","wide48":"整类八站 48 步","stable":"原位恢复",
        "near96":"同区四站 96 步","pulses":"反复换位","clean":"常规变化","switch":"易失效分组转移",
        "burst":"集中停供","outage":"局部与全局停供","patch":"分区停供",
        "mixed":"混合时长","unmarked":"无停供提示","renewal":"区域中心迁移",
        "pair":"两组互换","cycle":"四类循环","split":"一半例外","relay":"中途反转"}


def cell(trial,tag,label,m,k):
    values=[r for r in trial["families"][tag]["cells"]
              if (r["label"],r["model"],r["metric"])==(label,m,k)]
    require(len(values)==1,"not a unique decision")
    return values[0]


def delta(rec,factor=100.,dp=2):
    def signed(x):
        if abs(x*factor)<.5*10**(-dp):
            return f"{0.:.{dp}f}"
        return f"{x*factor:+.{dp}f}".replace("-","−")
    if rec.get("interval") is None:
        return "样本不足"
    lo,hi=rec["interval"]
    if factor==100. and any(0.<abs(x*factor)<.5*10**(-dp) for x in (lo,rec["mean"],hi)):
        dp=max(dp,5)
    return f'{signed(rec["mean"])} ［{signed(lo)}，{signed(hi)}］'


def pct(x):
    if x is None:
        return "无分母"
    return f"{x:.5%}" if 0.<abs(x)<.0001 else f"{x:.2%}"


def table(out,headers,rows,num=1):
    out.append("| "+" | ".join(headers)+" |")
    out.append("|"+"---|"*num+"---:|"*(len(headers)-num))
    for r in rows:
        require(len(headers)==len(r),"ragged table")
        out.append("| "+" | ".join(str(x) for x in r)+" |")
    out.append("")


def meanrow(data,key="S"):
    return [pct(data[v][key]) for v in (OWN,*FOUR)]


def produce(where):
    def read(name):
        return json.loads((where/(name+"221.json")).read_bytes())
    q,keep,long=[read(k+"_stats") for k in ("matrix","retention","sustained")]
    a=read("audit")["results"]
    factors=read("attribution")
    alerts=read("alerts")
    branch=read("fork")
    paired_site=read("location")
    direct=read("urgency")
    timing=read("timing")
    opening=read("opening")
    observer=read("observer")
    extra=read("calibrate")
    models=q["policies"]
    out=["# Alpha 221　对照与反例数据表","",
        "由 [tables221.py](tables221.py) 直接读取留存结果。D 为五项平均缺口，S 为任一项达到 .75 的时间比例，C 为触顶时间比例。L 为连续高危最长步数，Y 要求同一项持续高危。五项均以小为优。比例差用百分点。行动负担的区间为候选减对照，负差有利。首选计数另注比较方向。区间在各自预定比较族内做双侧 Bonferroni 校正，判定用未舍入值。","","## 1　按种子等权汇总八格变化","","128 个种子，每个策略在每种日历下连续行动一万步。最后一列给出五个预定判据的通过数。其余三项补充日历不进入此均值。外部八个对手和十一项机制对照分开校正。",""]
    data=q["description"]["factor"]
    rows=[]
    for m in models:
        z=data[m]
        gate=ci="—"
        if m!=OWN:
            tag="outside" if m in models[1:9] else "inside"
            ci=delta(cell(q,tag,"factor",m,"S"))
            gate=str(sum(c["passed"] for c in q["families"][tag]["cells"] if c["model"]==m))+"/5"
        rows.append([CONTROLS[m],f"`{m}`",pct(z["S"]),ci,f'{z["D"]:.5f}',pct(z["C"]),
                      f'{z["L"]:.1f}',f'{z["Y"]:.1f}',gate])
    table(out,["方案","脚本名","S","S 差与区间","D","C","L","Y","通过"],rows,2)
    out.extend(["### 重开后 32 步","","T 为首次缓解受压需要前的等待，截断到 32。U 是该需要的平均缺口，N 是其余四项均值。核验列包含原有交叉核验，最后一列只计本次新增的用途核验。两列均为每一万步的次数。",""])
    table(out,["策略","T","U","N","交叉核验","其中用途核验"],[
        [CONTROLS[m],f'{data[m]["T"]:.2f}',f'{data[m]["U"]:.5f}',f'{data[m]["N"]:.5f}',
        f'{data[m]["cross"]:.1f}',f'{data[m]["role_checks"]:.1f}'] for m in (OWN,*FOUR,"passive221")])
    st=data[OWN]["site_ticks"]
    out.extend([f'候选在八格中临时改动了 {st["revoked"]:,} 个站点步次，其中原用途仍有效的比例为 {pct(st["false_fraction"])}。在 {st["transposed"]:,} 个给出替代用途的步次中，预测错误占 {pct(st["transposed_error"])}。有记录且进入评估视图的失效站点步次中，仍保留原判断的比例为 {pct(st["miss_fraction"])}。这些数会重复统计同一站，不能当成错误行动率。',"",
                "## 2　分场景结果","","下表为 S。各行的同一环境种子跨策略配对。保留环境使用另外 128 个种子，和换位组分别检验。",""])
    for trial in (q,keep):
        lines=[]
        for s in trial["calendars"]:
            data=trial["description"][s]
            lines.append([TITLES[s],*meanrow(data),f'{data[OWN]["D"]:.5f}'])
        table(out,["场景","221","220","单站触发两类暂停","两站确认","简化对手","221 的 D"],lines)
        if trial is q:
            # Post hoc arithmetic only. All arms and calendars have equal exposure.
            out.extend(["### 八格中哪些情境贡献了改善","",
                "以下在看到结果后按换位站数合并，用于解释均值。高危步数净减少量等于 220 的高危步数减去 221 的高危步数。负数表示 221 的高危时间更长。原判据和区间不变。",""])
            per,remain=divmod(q["subject_actions"],len(q["calendars"])*len(models))
            require(not remain and per==128*10000,"unbalanced comparison")
            groups=[("两站",("single",)),("四站",("near","split")),("八站",("wide",))]
            combined=[]
            for label,kinds in groups+[("合计",("single","near","split","wide"))]:
                cases=[k+h for k in kinds for h in ("12","48")]
                n=len(cases)*per
                new,old=[sum(round(q["description"][s][m]["S"]*per) for s in cases)
                         for m in (OWN,"adaptive220")]
                combined.append((label,n,new,old,old-new))
            total=combined[-1][-1]
            require(sum(r[-1] for r in combined[:3])==total and total>0,"net change")
            table(out,["换位范围","每个策略的步数","221 高危步数","220 高危步数","净减少步数","221 高危占比","220 高危占比"],
                  [[label,f"{n:,}",f"{new:,}",f"{old:,}",f"{diff:,}",pct(new/n),pct(old/n)]
                   for label,n,new,old,diff in combined])
            out.extend([f"两种八站情境占全部净减少步数的 {combined[2][-1]/total:.1%}。此比例取决于八格等权和对手选择，不能作为其他环境的预期改善幅度。","","### 五种旧环境",""])
    out.extend(["### 同一开窗状态的独立干预","","64 个新种子，每个 20 个开窗状态。下表把首次发现换位、到恢复才看到矛盾、实际改变命令分开。右侧比较完整策略与关闭新视图的同史分支。",""])
    rows=[]
    for s in q["calendars"]:
        x=opening["calendars"][s]
        f=x["first_phase"]
        rows.append([TITLES[s],x["events"],f.get("swapped",0),f.get("returned",0),
                     x["divergence"],delta(x["exposure"]["96"]["S"]["difference"])])
    table(out,["场景","开窗","变化时首见","恢复时首见","命令分流","96 步 S 差与区间"],rows)
    out.extend(["### 复原时的重新授权","","一次站点复原可对应账内为原用途、账内已是替代用途、尚无记录三种情况。下表只对账内记录正确却暂时未被采纳的站点计时。等待计到再获授权、下一次换位或观察结束，后两者视为截尾。误撤比例另以全部临时改动的站点步次为分母。",""])
    rows=[]
    for s in q["calendars"]:
        v=opening["calendars"][s]
        m=v["station_counts"]
        if not m.get("restored"):
            continue
        rows.append([TITLES[s],m["restored"],m.get("true_in_book",0),m.get("still_denied",0),
                  m.get("released",0),m.get("censored",0),
                  ("—" if v["restricted_delay"] is None else f'{v["restricted_delay"]:.2f}'),
                  pct(v["false_fraction"])])
    table(out,["场景","复原站次","账内正确","仍未采纳","获授权","截尾","平均等待步数","误撤比例"],rows)
    out.extend(["## 3　同一行为史的预测与一次选择的后果","","预测组在原版 220 的完全相同经历下，评估八格重开后两类相关已知站的未来旧用途失效。Brier 越低越好。",""])
    rows=[]
    for n in (1,4,12,32):
        z=observer["primary"][str(n)]
        rows.append([n,*[f'{z["loss"][m]:.5f}' for m in (OWN,"unchanged","constant25",
            "independent221","fixedscope221","fixedtime221","nolearn221")]])
    table(out,["步距","221","永远沿用","恒报 .25","去邻接","固定广域","固定期限","去跨事件先验"],rows)
    out.extend(["两类相关站均按各自最近一次成功补入判断旧用途是否失效。下表为未来一步的失效率差，单位为百分点。早期取重开偏移 5 和 11，后期取 17 和 31。只有预报和真值的区间均排除零且同向才算区分。",""])
    rows=[]
    for tag,label in (("spread","早期整类减两站"),("region","早期分散减同区"),
            ("duration","后期 48 步减 12 步"),("interaction","后期整类和两站的时长效应差")):
        x,y=[observer["diagnosis"][k][tag] for k in ("actual","forecast")]
        rows.append([label,delta(x),delta(y),"通过" if x["sign"]*y["sign"]>0 else "未通过"])
    table(out,["比较","实际差","预报差","区分"],rows)
    out.extend(["### 同样数量的变化发生在哪里","","上面的早期分散与同区比较只看总体失效率。下列追加检验换用 96 个种子，让同一站在两条分支中分别处于变化和原用途有效的状态。G 是两者相对开窗前用途的预测概率差，正差表示方向正确。Brier 差为候选减对照，负差表示误差较小。按种子等权。",""])
    rows=[]
    for target,name in (("location","位置"),("persistence","存续")):
        series=paired_site["comparisons"][target]["groups"]
        for subset,label in (("all","全部"),("unvisited","两路均未复访")):
            z=series[subset]
            rows.append([name+" · "+label,z["n"],z["paired"],delta(z["tests"]["gap"]),
                   f'{z["loss"]:.5f}',*[delta(z["tests"][k],1.,5) for k in ("half","receipt","wide")]])
    table(out,["逐站比较","种子","站点对","G（百分点）","Brier","减等概率","减最近回执","减固定广域"],rows)
    out.extend(["未复访按两条分支分歧之后、截至评分前均未在目标站成功补入判定。未复访组由两臂实际行动选出，可能已经在其他站取得可分辨信息。分母和分支窗口见[专门预案](location_plan221.md)。",""])
    out.extend(["另一个独立样本只改变一次决策，后续均按原策略运行。以下每组只在实际遇到相应条件的种子内比较。紧迫调节只在内部首选被改变时取样，临时视图还会影响核验与折减。",""])
    rows=[]
    for name,title in (("probe","接受减暂缓"),("brake","折减减不折减"),("view","临时调整减原账")):
        x=branch["relevant"][name]
        if not x["n"]:
            continue
        for n in (12,24,32):
            v=x["estimates"][str(n)]
            rows.append([title,n,x["n"],x["opportunities"],x["changed_action"],
                         delta(v["D"]["difference"],1.,5),delta(v["S"]["difference"])])
    table(out,["当步干预","观察步数","种子","事件","首命令改变","D 差与区间","S 差与区间"],rows)
    out.extend(["### 配平当次启动次数再看核验时机","",
        f'每个种子、场景内配平预期核验次数。共 {timing["opportunities"]:,} 次首邀，实际接受 {timing["actual"]:,} 次，三种分配的预期接受数均为 {timing["expected"]:.1f}。P 为原概率，F 只用当步分数，U 为组内均匀。以下均为每次首邀的期望差。目标站获证率以高为好，费用与负担以低为好。',""])
    rows=[]
    for label in ("P-U","P-F","F-U"):
        for n in ("12","32"):
            group=timing["tests"][label]
            rows.append([label,n,delta(group[n+"_D"],1.,6),delta(group[n+"_S"],100.,4),
                      delta(group[n+"_evidence"],100.,4),delta(group[n+"_expense"],1.,6)])
    table(out,["分配","步数","D 差","S 差（百分点）","获证率差（百分点）","实际费用差"],rows)
    out.extend(["只在已有首邀内重分配。未来的行动、核验次数及费用会因本次决定而改变。F、U 使用整组邀请信息，是[离线比较](timing_plan221.md)。",""])
    out.extend(["### 紧迫加分是否把错误用途推到首位","","复用上面的决策分支组自然经历，核对八格重开后各 96 步。按名义到达时刻核对用途。前三个计数列是内部首选，最后一列只统计原先没有出错却改选错误目标的次数。未排序时点另外记录。",""])
    c=direct["counts"]["eight"]
    table(out,["内部排序","用途正确","用途错误","用途未知","相对普通首选新增错误"],[
        [label,*[f'{c[k][m]:,}' for m in ("C","W","?","new")]]
          for k,label in (("N","普通"),("P","紧迫加分后"),("B","风险折减后"))])
    d=direct["comparison"]
    out.extend([f'共 {c["n"]:,} 个时点，含 {c["unranked"]:,} 个未排序时点。折减直接改变内部首选 {c["changed"]:,} 次。以下差值为每万时点的次数，每一行均以前者减去后者。',""])
    table(out,["比较","错误首选差与区间","正确首选差与区间"],[
        [label,*[delta(d[k+"_"+x],1.,3) for x in "WC"]]
         for k,label in (("PN","紧迫加分减普通"),("BP","风险折减减紧迫加分"),("BN","风险折减减普通"))])
    out.extend([f'仅看相对普通首选新增的错误，风险折减减紧迫加分的差为 {delta(d["BP_new"],1.,3)}。这些是规划中的首选，还可能被记忆、承诺和核验改变。详见[诊断预案](urgency_plan221.md)。',""])
    out.extend(["## 4　独立反向审查","","96 个新种子，四场各 2,240 步。各类供给数相同，改变替换关系。S 和重开后受压项首次补入等待 T 分开看。两种简单对手分别是单站触发两类暂停和无记忆检索固定暂停。",""])
    rows=[]
    for name in ("pair","cycle","split","relay"):
        z=a["means"][name]
        rows.append([TITLES[name],*[pct(z[m]["S"]) for m in (OWN,"adaptive220","local","mute12")],
                     f'{z[OWN]["T"]:.2f}',f'{z["local"]["T"]:.2f}'])
    table(out,["场景","221","220","单站触发两类暂停","固定暂停","221 的 T","单站的 T"],rows)
    out.extend(["### 追加分解　简单警示与完整候选的差距","","看到盲审结果后，另取 96 个新种子。以下总差为完整候选减单站触发两类暂停。其后五行之和等于总差，展示值有四舍五入。后三项按三功能全部六种加入顺序平均。参考[方案](attribution_plan221.md)和[全部结果](attribution221.json)。",""])
    rows=[]
    for label,title in (("total","总差"),("retain","只保留最近两类警示"),("residual","其余暂停机制差异"),
                        ("replace","临时替换用途"),("verify","新增用途绕行"),("brake","紧迫折减")):
        line=[title]
        for group in ("relation","one_pair"):
            y=factors["groups"][group]
            line.extend([delta(y["S"][label],100.,3),delta(y["D"][label],1.,5)])
        rows.append(line)
    table(out,["差异项","四类关系 S","四类关系 D","单对整类 S","单对整类 D"],rows)
    out.extend(["仅保留最近两类警示与原简单规则的差值反映丢弃其余类别未过期警示的影响。其余暂停机制差异同时涉及范围、证据条件及恢复等。两种环境组的场景设计和时长不同，分组内比较。",""])
    out.extend(["### 并行警示在 221 本身是否有效","","[追加检验](alerts_plan221.md)另取 64 个新种子。只给当前动态视图未覆盖的站增加短时警示。下表先列各策略高危时间比例，最后两列为补充并行警示减去对照的差。四类关系在同一种子内等权平均。",""])
    rows=[]
    for key,title in (("relation","四类关系"),("wide48","整类 48 步"),("single12","稀疏 12 步")):
        g=alerts["groups"][key]
        rows.append([title,*[pct(g["arms"][m]["S"]) for m in (OWN,"recent","concurrent","local")],
                     *[delta(g["difference"][m]["S"]) for m in ("recent",OWN)]])
    table(out,["环境","原 221","最近警示","并行警示","简单规则","并行减最近","并行减原版"],rows)
    out.extend(["无换位场四种策略的逐步行动和结算记录一致。其余对照、平均缺口与各策略遮蔽次数见[原始汇总](alerts221.json)。本项不改变正式候选。",""])
    out.extend(["## 5　连续十万步","","每个日历 32 个种子，中间不重置。末段为最后一万步。最差一成取各日历 S 最高的四个种子均值。变化差为候选首尾变化减上版首尾变化。",""])
    rows=[]
    for s in long["calendars"]:
        z=long["description"][s]
        own=z[OWN]
        rows.append([TITLES[s],*meanrow(z),pct(own["S0"]),pct(own["S9"]),pct(own["tail"]["S"]["mean"]),
                  delta(cell(long,"long_trend",s,"adaptive220","trend"))])
    table(out,["场景","221","220","单站触发两类暂停","两站确认","简化对手","221 首段","221 末段","最差一成","变化差与区间"],rows)
    out.extend(["## 6　事后提出的竞争修正","","来源检验暴露出的问题推动了两张经验表的比较。此处另用 64 个种子。前三个得分是原版 221 同一选择历史上的三分类 Brier。后三列分别给出三种策略独立行动后的 S，最后一列为条件表减原版。与上述二元预测的目标和入选条件不同。",""])
    rows=[]
    for g,title in (("factor","八格换位"),("other","其他五场"),("relation","关系四场")):
        y=extra["groups"][g]
        order=(OWN,"pooled","conditional")
        rows.append([title,*[f'{y["brier"][m]:.5f}' for m in order],
                     *[pct(y["outcomes"][m]["S"]) for m in order],
                     delta(y["decisions"][OWN]["S"])])
    table(out,["组别","原版预报","合并表","条件表","原版 S","合并表 S","条件表 S","S 差与区间"],rows)
    out.extend(["## 7　逐族判定","","不同族内对优越和可容忍的要求不同，不把它们合成胜率。",""])
    rows=[]
    for q0 in (q,keep,long):
        for k,y in q0["families"].items():
            rows.append([f"`{k}`",y["size"],y["tested"],y["passed"] if y["tested"] else "仅诊断"])
    rows.extend([["独立审查风险",60,60,a["passed"]],
                 ["独立审查窗口",36,36,sum(a["gates"]["window"].values())],
                 ["追加行动对照",60,60,extra["passed"]]])
    table(out,["比较族","区间","设门槛","通过"],rows)
    out.extend(["### 主试验未通过的项目","","均为 221 减对手。S、C 和时间趋势差用百分点，D 为缺口，L 和 Y 为步数。严格改善要求区间上界小于零，容限要求上界不超过指定值。跨零不能证明等效。",""])
    rows=[]
    for study,name in ((q,"主组"),(keep,"旧环境"),(long,"长程")):
        for family,group in study["families"].items():
            for z in group["cells"]:
                if z["passed"] is not False:
                    continue
                metric=z["metric"]
                scale=100. if metric in ("S","S9","trend","C") else 1.
                dp=5 if metric in ("D","D9") else 3
                scope={"all":"五场均值","factor":"八格均值"}.get(z["label"],TITLES.get(z["label"],z["label"]))
                limit=("< " if z["strict"] else "≤ ")+f'{z["margin"]*scale:g}'
                rows.append([name,scope,CONTROLS[z["model"]],metric,delta(z,scale,dp),limit])
    if rows:
        table(out,["组别","任务","对手","指标","差与区间","上界要求"],rows,3)
    else:
        out.extend(["全部达标。",""])
    out.extend(["[简短研究记录](Alpha-221-notes.md) · [运行与复核](README221.md) · [模型与边界](model221.md) · [独立来源试验](sources221.md)",""])
    return "\n".join(out)


if __name__=="__main__":
    ap=ArgumentParser()
    ap.add_argument("--check",action="store_true")
    ap.add_argument("--data",type=Path,default=HERE)
    args=ap.parse_args()
    path=args.data/"tables221.md"
    text=produce(args.data)
    if args.check:
        require(path.read_text()==text,"published text differs")
    else:
        path.write_text(text)

