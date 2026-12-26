# IDDCD 3.0 Alpha 3 · 经验如何改变下一次检索

**当个体保留了很多已学结构，一次只能组合其中四项时，依据过去的成败调整检索顺序，能否比简单轮换解决更多任务？**

本版让同一主体中的不同需要各自积累检索经验。程序能保留学过的组合，推测下一次用哪些构件，检验自己的预测，再改变后续检索顺序。主体不能读取隐藏任务、正确结果、未选行动的反馈或未来事件。

主实验中，自适应策略通过 437 / 512 项混合任务，先查早期组再轮换通过 458 / 512 项。学会改变检索顺序并未在这个比较中带来更高通过率。详见 [实验记录及反例](RESEARCH.md)。

## 快速体验

Node.js 18.17 或更高，本次使用 24.24.0。无第三方依赖。解压后在含 package.json 的目录执行。

~~~sh
node examples/organization.cjs
node --test
node research/organization.cjs --quick
~~~

独立版可直接运行 `node IDDCD-3.0-alpha.3.cjs`。运行 `node tools/bundle.cjs` 可在 dist 目录重建相同文件。也可以从独立版导入 Core。研究脚本、统计表和测试位于源码包内。

### 示例的三个观察点

初始有加一 A 和翻倍 B。两条行动路径分别服务需要 0、需要 1，共享已安装的技能目录。环境只对主体试出的答案反馈 0 或 1。示例先通过交互获得 AA、AB、BA、BB 和 ABAB。字母从左到右执行。

| 任务 | 关联需要 | 实际检索顺序 | 尝试次数 | 保留输入 7 的输出 |
|---|---|---|---:|---:|
| x | 0 | 早期组 → 近期组 | 35 | 142 |
| y | 1 | 早期组 | 3 | 10 |
| z | 0 | 近期组 | 17 | 143 |

最初两项需要都从早期组开始。任务 x 通过两次调用 ABAB 形成新的结构。经过不同反馈，需要 0 下一次先查近期组，需要 1 先查早期组。三道题难度不同，不能据尝试数认定速度提高。示例启用了自动请求，单独用它也无法证明主动性。

## 最小接入代码

~~~js
const {Core} = require('./index.cjs')
const c = new Core({
  needs:[{d:1,a:1,l:.06,tonic:.06,sensitivity:0,dose:.2}],
  edges:[{id:'response', discover:true, threshold:.01}],
  discovery:{seed:1,window:'adaptive',span:24,stepCost:.01}
})
c.step()
const edge='response'
function run(context,score) {
  for(let x=50; x<150; x++) {
    const a=c.schedule(c.nextTime,{type:'cue',edge,context,x}).step().action
    if(a)c.feedback(a.token,Number(a.value===score(x)))
    const receipt=c.step()
    if(receipt.adaptations.length) console.log(receipt.adaptations)
    if(c.predict(edge,context,7)!==null) return c.predict(edge,context,7)
  }
  return null
}
const scores=[x=>x+2,x=>2*x+2,x=>2*x+1,x=>4*x,x=>4*x+6,x=>16*x+30]
scores.forEach((score,i)=>console.log(run('task'+i,score)))
console.log(c.preview(edge,'next'))
~~~

只有外部评分器持有 score。环境自行给出问题并登记实际行动的回执。主体内部只通过 cue 接收情境代号和整数输入。示例的 100 轮上限与正式实验的费用预算分开。

## 运行记录

| 接口 | 说明 |
|---|---|
| `c.preview(edge,context)` | 返回当前快照下一次可检索的集合、先前预测和情境起点。只读，不保证一定能行动 |
| `action.trial.view` | 真实尝试当时的目录长度 count、检索模式 side、构件 ids 和预测 origin。已绑定情境可直接执行，标为 direct |
| `c.feedback(token,y,delay)` | 选中动作后、下一步前登记一次。1、0、null 分别为成功、失败、无观测。默认延迟 1 刻，第 t 刻行动的回执最早影响 t+2 的选择 |
| `frame.changes` | 记录候选、失败、安装、复用、撤回及过期证据。两次不同输入通过才确认，同一输入重复不累积 |
| `frame.adaptations` | 每条可归因的新确认所引起的预测误差、两个更新率和权重变化。未产生更新时为空 |
| `c.inspect().organization[i]` | 需要 i 对应的长期估计、历史条件估计表、最近两次可归因记录及预测器相对表现 |
| `c.inspect().skills.inventions` | 共享的组合结构和实际依赖关系。更改检索顺序不会删除技能 |
| `c.predict(edge,context,x)` | 只读测量已确认情境，未确认或超出可计算范围返回 null。没有行动成本，不能代替真实行动 |
| `c.snapshot()` 与 `Core.resume(snapshot)` | 保存并恢复本版状态。外部评分器、任务顺序和剩余实验预算必须另行保存 |

## 参数与策略

| discovery 字段 | 默认 | 含义 |
|---|---|---|
| window | adaptive | 如何选择首次检索及后续切换 |
| catalogue | tail | 第二组构件的选择方式。tail 取最近四项。uniform 与 linked 为另做的探索对照 |
| span | 24 | 可切换组每累计这么多条有效失败回执切换一次，首次成功后的复核保留原窗口 |
| needGain、affectGain | 各 1 | 范围为 0 到 1，分别控制已激活的缺失与情绪总量对增益的影响 |
| reuse、depth | true、2 | 允许跨情境调用组合，每次最多 2 项。深度可设 1 至 4 |
| strategy、seed | eliminate、1 | 先排除失败候选，当前候选用尽后重启。resample 允许重抽。种子为 32 位非负整数 |
| stepCost | .02 | 每多调用一项增加的行动启动阈值，与研究预算的换组价格分开 |

window 为 first 或 recent 时始终检索相应一组。rotate 从早期开始轮换，reverse 从近期开始轮换。slow 采用长期估计，conditional 采用最近两次可归因结果的条件估计，adaptive 依据过去的预测误差混合两者。后三种也遵循相同切换周期。所有策略仅在可复用组合超过四项时才可能区分两组。保留 `install:false` 对照，可识别当前情境但不安装新结构。

## 范围与复算

- [研究记录](RESEARCH.md) 包含更新方程、任务构造、失败分类、对照结果和复算命令。
- [通用接口](REFERENCE.md) 涵盖统一时序、资源、路径、需要、压抑、评价及前意识读出。
- [版本来源](PROVENANCE.md)、[Alpha 2](RESEARCH-ALPHA2.md) 及 [Alpha 1](RESEARCH-ALPHA1.md) 保留演变记录。早期演示可运行 examples/discovery.cjs 和 examples/demo.cjs。
- 本项目是合成环境下的机制研究。模型量未按人类行为数据校准，不能直接解释或诊断个人心理状态。
