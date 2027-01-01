"""Regenerate the paired comparison tables with no hand-copied point estimates."""
from argparse import ArgumentParser
import json
from data219 import HERE,atomic
from check218 import require

OUT=HERE/"comparison225.md"
NAMES={"adaptive224":"Alpha 224","native225":"纯亲验 225","timer":"固定定时规则",
       "local":"局部相抵规则","plain":"无附加屏蔽","nohold225":"取消版本隔离",
       "release225":"紧迫时放开旧记录","quieted225":"紧迫时禁止外源执行",
       "allhigh225":"取消紧迫专用附加条件","no192_225":"不以 192 步分调节许可",
       "norisk225":"移除新增执行风险筛查","sham225":"置乱示范"}
METHODS={"joint-flat":"同表达式，去掉关联","joint-single":"按单项排序",
       "joint-sample":"等数量随机取样","joint-positive":"旧版正单项",
       "joint-blank":"无移植","joint-first":"仅第一成员","joint-second":"仅第二成员",
       "joint-interaction":"联合 − 第一 − 第二 + 空包",
       "joint-open":"动态筛查 − 开放","joint-stop":"动态筛查 − 停票",
       "alert-open":"预警择路 − 开放","alert-stop":"预警择路 − 停票",
       "stop-blank":"停票 − 无移植"}
SCENES={"main":"复杂关系","stable":"不变","single12":"单站短换","wide48":"广域长换","long":"长程"}
PREDICTION={"mse192-mse0":"192 步预测 − 恒零","mse192-mse12":"192 步预测 − 12 步历史分",
            "mse192-mse48":"192 步预测 − 48 步历史分","mseMerged-mseRaw":"合并信用 − 直接逆概率信用"}
ACTION={"learn-base":"调整许可概率 − 不调本窗","long-equal":"按 192 步排序 − 均匀选",
        "long-medium":"按 192 步排序 − 按 48 步排序"}


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def number(n,scale=100,digits=3):
    if abs(n*scale)<.5*10**-digits:
        return "0" if n==0 else f"{n*scale:+.2e}"
    return f"{n*scale:+.{digits}f}".replace("-","−")


def cell(item,scale=100,digits=3):
    a,b=item["interval"]
    return number(item["mean"],scale,digits),f"[{number(a,scale,digits)}, {number(b,scale,digits)}]"


def judgement(q,protect=False,interaction=False):
    if protect:
        return "通过" if q["passed"] else "超出容差" if q["interval"][0]>q["margin"] else "未排除风险"
    if not q["lower"]+q["higher"]:
        return "样本一致"
    if interaction:
        return "负交互" if q["improved"] else "正交互" if q["worse"] else "未定"
    return "降低" if q["improved"] else "升高" if q["worse"] else "未定"


def contrast(rows,key,result,scale=100,digits=3,protect=False,interaction=False):
    if result is None:
        rows.append(f"| {key} | — | — | — | — | 未识别 |")
        return
    n=result["lower"]+result["equal"]+result["higher"]
    pair=f'{result["lower"]} / {result["equal"]} / {result["higher"]}'
    center,range_=cell(result,scale,digits)
    rows.append(f"| {key} | {n} | {center} | {range_} | {pair} | {judgement(result,protect,interaction)} |")


def header(text):
    return ["",f"| {text} | 世界数 | 差值 | 校正区间 | 降 / 平 / 升 | 判读 |",
            "|---|---:|---:|---:|---:|---|"]


def rate(v):
    return "—" if v is None else f"{v:.2%}"


def diagnostics():
    check=read("check225")["groups"]
    timing=read("cost225")["median"]
    estimates=read("stats225")["estimates"]["main"]
    out=["","## 7　恢复速度、旧记录再启用与成本","",
         "撤源后每段连续严重状态只计一次。恢复比例和平均时长限仍可观察 48 步的发作，平均时长最多按 48 步计。发作次数可随方案改变。以下均为描述性结果。","",
         "| 情境与方法 | 发作次数 | 末步仍严重 | 可追踪 48 步 | 12 步内恢复 | 48 步内恢复 | 限制平均时长 |",
         "|---|---:|---:|---:|---:|---:|---:|"]
    methods={"adaptive225":"完整 225","adaptive224":"224","nohold225":"取消版本隔离"}
    for group,name in SCENES.items():
        for m,label in methods.items():
            d=check[group][m]["episodes"]
            dur=d["duration48"]
            avg="—" if dur is None else f"{dur:.2f}"
            out.append(f'| {name} · {label} | {d["onsets"]} | {d["censored"]} | {d["full48"]} | {rate(d["recovery12"])} | {rate(d["recovery48"])} | {avg} |')
    out+=["","同版本从屏蔽到可用，且没有被局部推断接管才算一次恢复。只看详细样本。额外挡住的是站点与时点的组合，可超过步数。生效中的隔离会减少部分错误恢复，也可能挡住正确记录。","",
          "| 情境与方法 | 旧记录恢复 | 恢复时已错 | 条件错误率 | 紧迫时错误 / 恢复 | 每千步错误 | 额外挡住正确 / 过期 |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for group,name in SCENES.items():
        for m,label in methods.items():
            d=check[group][m]["versions"]
            hold=f'{d.get("hidden_right",0)} / {d.get("hidden_wrong",0)}' if m=="adaptive225" else "—"
            out.append(f'| {name} · {label} | {d.get("restored",0)} | {d.get("wrong",0)} | {rate(d["error"])} | {d.get("urgent_wrong",0)} / {d.get("urgent",0)} | {d["per_1000"]:.3f} | {hold} |')
    out+=["","每步内部记账取复杂关系组。CPU 用独立 12 个开发情境中的进程时间中位数，仅计撤源后的决策与接收回执，不含环境、打包或实验复核。状态大小为本地序列化快照。","",
          "| 方法 | 每步内部开销 | 每步 CPU 微秒 | 225 与该方法的配对时间比 | 状态 KiB |",
          "|---|---:|---:|---:|---:|"]
    for m in ("adaptive225","adaptive224","native225","timer","local","plain"):
        d=timing[m]
        mem="—" if d["state_bytes"] is None else f'{d["state_bytes"]/1024:.1f}'
        out.append(f'| {NAMES.get(m,"完整 225")} | {estimates[m]["metrics"]["fee"]:.2f} | {d["post_us"]:.1f} | {d["ratio225"]:.2f} | {mem} |')
    return out


def render():
    main=read("stats225")
    risk=main["comparisons"]["protection"]
    f=read("forecast_stats225")
    t=read("transfer_stats225")
    fac=read("factor_stats225")
    z=["# Alpha 225 · 预定对照结果","",
       "S 是至少一项需要缺口达到 0.75 的时间占比。除另有说明，差值为左侧方案减参照，单位为百分点，负值表示负担下降。每个世界先合并其情境或窗口，再等权比较。各族单独使用 50,000 次世界配对重抽和双侧 95% Bonferroni 百分位区间。未定表示区间包含零。降、平、升按各世界的配对差值计数。","",
       "## 1　整机与机制","",
       "复杂关系组每世界四个情境，每条轨迹计分 1,216 步。长程组在同一主体上经历五段变动，计分 10,176 步。下列三个表各自成族。"]
    for family,title,group,names in (
        ("primary","整机对照","main",("adaptive224","native225","local","timer","plain")),
        ("mechanism","逐项消融","main",("nohold225","release225","quieted225","allhigh225","no192_225","norisk225","sham225")),
        ("longterm","长程对照","long",("adaptive224","timer","local","nohold225","no192_225"))):
        est=main["estimates"][group]
        z+=["",f"### {title} · 完整 225 的 S 为 {est['adaptive225']['metrics']['S']:.3%}"]
        z+=header("参照与其 S")
        for m in names:
            contrast(z,f"{NAMES[m]} · {est[m]['metrics']['S']:.3%}",main["comparisons"][family][m])
    z+=["","### 同一主体的分段表现","",
        "每列为该段严重缺口占比。第一段去掉教学前缀，后四段每段 2,240 步。仅作描述。",
        "","| 策略 | 一 | 二 | 三 | 四 | 五 |","|---|---:|---:|---:|---:|---:|"]
    for m,value in main["estimates"]["long"].items():
        z.append("| "+NAMES.get(m,"完整 225")+" | "+" | ".join(f"{r['S']:.2%}" for r in value["stages"])+" |")
    z+=["","## 2　风险保护 · 24 项","",
        "以 224 为参照。S 与达到缺口上限的占比 C、平均缺口 D 用百分点表示。连续严重的最长时长 L、同一需要连续严重的最长时长 Y 用步数表示。上界不高于容差才通过风险保护。通过保护不能推断优效。"]
    z+=header("情境、指标及容差")
    for group,name in SCENES.items():
        for metric in ("S","C","D","L","Y"):
            key=group+"."+metric
            if key not in risk:
                continue
            q=risk[key]
            scale=1 if metric in ("L","Y") else 100
            contrast(z,name+" · "+metric+f" ≤ {q['margin']*scale:g}",q,scale,protect=True)
    z+=["","## 3　紧迫时的新建议和旧记录 · 10 项","",
        "对同一段 Alpha 224 经历只干预前 12 步中的紧迫时点，然后跟踪至第 192 步。H 继续隔离触发前的旧版本，R 解除额外隔离。0 禁止外源票执行，1 保留抽签产生的外源许可。交互为 (H1−R1)−(H0−R0)。"]
    z+=header("队列及比较")
    for group,name in (("broad","一般紧迫"),("proposal","可提名")):
        for edge in ("H0-R0","H1-R1","H1-H0","R1-R0","interaction"):
            contrast(z,name+" · "+edge.replace("interaction","交互"),fac["groups"][group]["effects"][edge],
                     interaction=edge=="interaction")
    z+=["","## 4　事前预测、事后归因与行为转化","",
        "前四项比较均方误差，表内单位为百分点的平方。前三项使用抽签前的分数，第四项衡量结算后的归因质量。"]
    z+=header("误差比较")
    for k,v in PREDICTION.items():
        contrast(z,v,f["forecast_family"][k],10000,5)
    z+=["","下三项以 S 的百分点为单位。第一项允许概率与学习反馈随策略改变。后两项固定双候选且只发一份许可，属于离线选项对比。"]
    z+=header("行为比较")
    for k,v in ACTION.items():
        contrast(z,v,f["behavior_family"][k],100,5)
    c=f["counts"]
    z+=["",f'在 {c["windows"]} 个窗口中，{c["shifted_probability_windows"]} 个的授权概率改变，{c["different_factual_lottery"]} 个在同一随机数下改变本次许可。固定首窗授权组合时，{c["within_code_action_change"]} 个窗口至少有一组的后续命令因策略改变而分歧。',
        "",f'把 S 的平均变化对称分解，概率重新分配占 {number(f["means"]["composition"],100,5)} 个百分点，固定具体授权组合后学习路径变化占 {number(f["means"]["learning"],100,5)} 个百分点。两项都是描述量，不能把其中一项当成单独试验的净收益。']
    audit=read("feedback225")
    e=audit["counts"]
    delays=[k["first_action"] for k in audit["outcomes"]]
    z+=["",f'**事后路径诊断。** 在 {e["codes"]} 个同许可组合对照中，{e["affected_codes"]} 个产生不同命令。首次命令分歧在分支第 {min(delays)} 至 {max(delays)} 步之间，{e["different_S"]} 个组合的 S 改变。在上述分歧样本内交换双方留给结算的授权概率，{e["same_commands"]}/{e["swaps"]} 次重现对方的全部命令。[逐例追踪](feedback225.json)仅作程序诊断。']
    z+=["","## 5　联合继承与移植风险","",
        "每位供体对应两个接收情境。先观察 768 步，再计分 1,472 步。前五项为联合方案减相应对照，后面三项限于供体导出了有效关系的子组。若关联从未改变提名，关联作用记为未识别。"]
    z+=header("继承比较")
    for k,v in METHODS.items():
        if k in t["inheritance"]:
            contrast(z,v,t["inheritance"][k],interaction=k=="joint-interaction")
    z+=["","开放与停票从相同接收史开始。预警在获得任何后续回执前选择其中一条路线。"]
    z+=header("保护比较")
    for k,v in METHODS.items():
        if k in t["protection"]:
            contrast(z,v,t["protection"][k])
    d=t["pathways"]
    r=t["warning"]
    a=r["all"]["warning"]
    roc=r["rated"]["auc"]
    auc="—" if roc is None else f"{roc:.3f}"
    z+=["",f'在 {t["n_recipient_environments"]} 个接收情境中，{d["link"]} 个收到一对带关联的结构，{d["attempted"]} 个再次共同合格，{d["changed_slates"]} 个相对无关联方案改变提名，{t["flow"]["flat"]["command_paths"]} 个改变命令，{d["changed_S"]} 个改变了 S。两个情境共用同一供体。',"",
        f'以开放相对停票使 S 上升超过 1 个百分点为损害。可评分比例 {rate(r["coverage"])}，这部分的 AUC 为 {auc}。缺测时不报警。全部情境中命中 {a["tp"]}，漏报 {a["fn"]}，误报 {a["fp"]}，正确放行 {a["tn"]}。召回率 {rate(a["recall"])}，精确率 {rate(a["precision"])}。']
    fut=read("future_stats225")
    stats=fut["counts"]
    z+=["","## 6　追加复验 · 单候选与后续随机授权","",
        f'首批预测结果揭晓后另取 128 个世界，{stats["environments"]} 个有首个单候选窗口。每窗共享四条后继抽签流。{stats["opposite_future"]} 个世界同时出现过减负和增负，{stats["environments"]-stats["nonzero_future"]} 个世界在四条流中均未改变严重占比。每个世界仍只算一个样本。48 与 192 步同向才调整的方案保留 {stats["allowed"]} 次调整，放弃 {stats["lost_shift"]} 次。']
    z+=header("预测误差 · 平方百分点")
    for k,v in zip(("mse192-mse0","mseAgree-mse0","mseAgree-mse192"),
                   ("完整 − 恒零","同向 − 恒零","同向 − 完整"),strict=True):
        contrast(z,v,fut["prediction"][k],10000,5)
    z+=header("行动结果 · 百分点")
    for k,v in zip(("learn-base","agree-base","agree-learn"),
                   ("完整 − 不调本窗","同向 − 不调本窗","同向 − 完整"),strict=True):
        contrast(z,v,fut["behavior"][k],100,5)
    z+=diagnostics()
    alt=read("reopen_stats225")
    cues=read("supplement_check225")["reopen"]["trigger_windows"]
    z+=["","## 8　追加压力试验 · 经历同站用途回归后","",
        "反向审查结束后另用 64 个新世界。16 个站点换位 8 步或 48 步。每轮复制原版 225 的同一状态，后续 94 步比较四条路线。主指标取开站第 9 至 48 步。一个站点从 A 转为 B 并在 48 步内回到 A，视为一条线索。选择性放行只暂停隔离早于该次 B 且属于 A、B 两种用途的记录，持续 12 次决策。广泛放行在同一时段暂停全部持续隔离。全程取消只在本分支生效。各臂保留独立的投票和局部推断。","",
        "| 换位时长 | 策略 | 线索生效 40 / 94 步期 | 改变隔离 | 改变命令 | 40 步 S | 全 94 步 S |",
        "|---|---|---:|---:|---:|---:|---:|"]
    modes={"full":"完整 225","pair":"选择性放行","broad":"广泛放行","off":"全程取消"}
    spans={"quick16":"8 步","long16":"48 步"}
    for scene,text in spans.items():
        for key,method in modes.items():
            q=alt["counts"][scene][key]
            val=alt["means"][scene][key]
            cue=cues[scene+"."+key]
            require(cue["any"]==q["seen"],"cue coverage")
            z.append(f'| {text} | {method} | {cue["mid"]} / {q["seen"]} | {q["lifted"]} | {q["acted"]} | {val["S40"]:.3%} | {val["S94"]:.3%} |')
    z+=["","每种时长各有 640 次事件。线索生效数分别按第 9 至 48 步和全部 94 步计，后者包含长换结束后的复原期。改变隔离表示相对当前路径原有隔离少挡过至少一条记录。改变命令相对完整 225。二者均按 94 步内事件计数。各臂继续独立学习，线索数可不同。"]
    for family,label in (("selection","选择性放行"),("alternatives","其余放行对照"),("safety","94 步风险保护")):
        z+=header(label+" · 百分点")
        for k,v in alt[family].items():
            scene,diff,metric=k.split(".")
            left,right=diff.split("-")
            name=spans[scene]+" · "+modes[left]+" − "+modes[right]
            if family=="safety":
                name+=f' · {metric} ≤ {100*v["margin"]:g}'
            contrast(z,name,v,protect=family=="safety")
    z+=["","[放行试验预案](reopen225_plan.md) · [独立来历与失效情境](audit225.md)"]
    z+=["","[追加预案](future225_plan.md) · [预案](plan225.md) · [预测预案](forecast225_plan.md) · [接收预案](transfer225_plan.md) · [独立反向审查](audit225.md) · [独立竞争压力试验](rival225.md) · [复核命令](README225.md)"]
    return "\n".join(z)+"\n"


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--write",action="store_true")
    command=cli.parse_args()
    report=render()
    if command.write:
        atomic(OUT,lambda file:file.write(report.encode("utf8")))
    require(OUT.read_text()==report,"wrong table")
    print("verified",OUT.name)
