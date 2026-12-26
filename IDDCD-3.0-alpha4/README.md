# IDDCD 3.0 Alpha 4 · 什么时候该换组？

一个主体保留着许多已学构件，每次只能取出四个。它在第一组连续失败，还剩两个候选。此时把时间留给另一组，值得吗？

Alpha 4 把每项任务的预算接入主体。它可以查看已经付费取出的候选，结合此前的检索经验，给切换和复核预留费用。它看不到正确答案，也不知道未检索的一组能否解题。

**主比较没有显示优势。** 在每题 50 单位、换组费 2 的混合任务中，按预算换组通过 440 / 512 项，固定 25 次通过 453 项。低预算下，提前换组有利于一类环环相扣的任务。在新种子复核中，按预算换组通过 401 / 1,024 项，固定 15 次通过 414 项。详见 [研究记录](RESEARCH.md)、[逐题数据](research/budget.json) 和 [低预算复核](research/scarcity.json)。

## 快速体验

完整压缩包内的 dist 目录已有可直接打开的离线报告和单文件程序。使用 Node.js 18.17 或更高版本，本次验证使用 24.22.3。无需安装第三方依赖。在本目录运行以下命令。

~~~sh
node examples/budget.cjs
node --test
node research/budget.cjs --quick
~~~

演示中的主体先学会 AA、AB、BA、BB 和 ABAB。A 表示加一，B 表示翻倍，从左到右执行。每题从对应策略的同一预学习快照重新开始，预算 34，换组费 2。正式研究采用连续任务。

| 隐藏目标 | 固定 25 次 | 按预算换组 |
|---|---|---|
| ABA | 花费 18，通过，输入 7 得到 17 | 第 15 次后换组，花费 33，未确认 |
| ABABABAB | 第 25 次后换组，花费 34，未确认 | 第 15 次后换组，花费 34，通过，输入 7 得到 142 |

第一题的正确解就在早期组第 16 个位置。主体提前离开时还没有看到它。第二题需要近期组的构件，多出来的时间足够完成复核。这两道题刻意选择了相反的结果，不能用来估计平均通过率。

## 在自己的环境中使用

~~~js
const {Core} = require('./index.cjs')
const edge = 'response'
const c = new Core({
  needs: [{d:1, l:.06, tonic:.06, sensitivity:0, dose:.2}],
  edges: [{id:edge, discover:true, threshold:.01}],
  discovery: {
    seed:1, window:'rotate', timing:'budget',
    budget:34, switchCost:2, failureGain:0, stepCost:.01
  }
})
c.step()
function learn(context, score) {
  for (let x=50; c.quote(edge,context).allowed; x++) {
    const frame = c.schedule(c.nextTime,{type:'cue',edge,context,x}).step()
    const a = frame.action
    const bill = frame.charges[0]
    if (bill.swap) console.log(context, bill.reason, bill.stats)
    if (a) c.feedback(a.token, Number(a.value === score(x)))
    c.step()
    const result = c.predict(edge,context,7)
    if (result !== null) return result
  }
  return null
}
const tasks = [x=>x+2, x=>2*x+2, x=>2*x+1, x=>4*x, x=>4*x+6, x=>16*x+30]
tasks.forEach((score,i)=>console.log(i, learn('task'+i,score)))
~~~

评分函数只在环境中使用。主体接收路径、情境代号和整数输入，只有选中的动作能收到 0、1 或无观测的回执。最后一次读出为 142。通用的并发、资源、回执及恢复接口见 [REFERENCE.md](REFERENCE.md)。

### 控制检索

| discovery 参数 | 默认值 | 作用 |
|---|---|---|
| budget | null | 关闭内置计费。正安全整数为每对路径和情境的独立额度，初次开户后不会自动重置 |
| switchCost | 2 | 检索构件集合改变时的附加费用，允许 0 |
| timing | fixed | fixed 沿用原周期，exhaust 查尽后再换，budget 根据候选与余额决定是否提前换 |
| failureGain | 0 | 仅 budget 允许启用，范围 0 至 1。调节以往查尽记录的影响，补充比较使用 0.25 |
| window | adaptive | rotate 固定从早期开始，reverse 从近期开始，adaptive 学习起点。slow 与 conditional 分别用长期和条件估计选择起点 |
| span | 24 | 仅 fixed 使用。主对照显式设 window 为 rotate，span 为 25 |

exhaust 和 budget 要求启用计费、复用、排除式搜索和可切换的起点策略。两者在第一次付费时锁定当前情境的目录范围，其他情境后来学到的构件不会插入本次搜索。仅 fixed 允许固定单组 first、recent 或重抽策略 resample。旧接口的默认行为保留。新策略须显式启用。

| 观察位置 | 可以读到什么 |
|---|---|
| `c.quote(edge,context)` | 仅计费模式可用。只读返回是否允许、扣款前余额、实收费、建议集合及理由。已取出的组可带有候选统计 |
| `c.preview(edge,context)` | 允许时返回检索视图，计费模式中停止时返回 null。读操作均不消耗预算 |
| `frame.charges` | 每次线索的实际结算，含无法行动时的费用和拒付时的零费用。判断动作是否发生要看 frame.action |
| `frame.exhaustions` | 由有效负回执触发的查尽记录。与确认成功的 frame.adaptations 分开 |
| `c.inspect().accounts` | 各账户的消费、机会数、换组数、当前已付费视图、先前查尽次数和本情境查尽记录 |
| `c.snapshot()` | 含剩余预算所需的账户和在途反馈。只支持本版可信快照。环境进度、评分器与随机状态仍须单独保存 |

### 复现与构建

~~~sh
node research/budget.cjs > budget-copy.json
node research/scarcity.cjs > scarcity-copy.json
node tools/bundle.cjs
node tools/report.cjs
node dist/IDDCD-3.0-alpha.4.cjs
~~~

前两条输出可分别与 research/budget.json 和 research/scarcity.json 比较。主研究可选 --mixed、--chain、--lag 或 --plain。--quick 只检查运行路径，采用不同种子。两个构建命令也可合并为 `npm run build`。

- 单文件 `dist/IDDCD-3.0-alpha.4.cjs` 可直接运行，或用 require 导入核心。
- 浏览器打开 `dist/IDDCD-3.0-alpha.4.html` 可离线切换实验条件、策略和种子，查看每题的判定及成本汇总。页面读取构建时嵌入的实测数据。
- [版本来源](PROVENANCE.md) 说明代码沿革。[Alpha 3 接口与旧示例](GUIDE-ALPHA3.md) 和 [上一阶段研究](RESEARCH-ALPHA3.md) 保留了原始检索学习方法。

本工程研究合成环境中的单主体计算机制。结果未用人类数据校准，不能解释或诊断个人心理状态。
