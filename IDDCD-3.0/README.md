# IDDCD 3.0 统一动态运行核心

**3.0.0-alpha.1　｜　单主体、离散事件、可复现实验版**

这个版本把个体内部变化和外部行动放进同一个事件循环。一个主体只保留一份需要、一份动力、一张路径经验图和一份资源账。学习和规划共享路径证据。心理活动可以同时完成，互斥的外部行动每批最多执行一次。

这是计算研究原型。心理名称沿用 IDDCD 的理论定义。参数为可替换假设，输出不能用作人的心理测量或诊断。实验结论及反例见 [研究记录](RESEARCH.md)，代码沿用关系见 [来源与差异](PROVENANCE.md)。

## 1　开始运行

环境为 Node.js 18.17 或更高版本，本次在 24.24.0 下测试。无需依赖安装、联网或外部模型。解压后在含 package.json 的目录执行。

~~~sh
node examples/demo.cjs
node --test
node research/run.cjs --quick
~~~

独立文件可以直接运行，也可通过 CommonJS 导入。独立版含相同核心与演示，完整测试和多组实验仅在源码包中提供。

~~~sh
node IDDCD-3.0.cjs
~~~

演示分四步。第 0 至 7 刻安排两次先加一再翻倍的运算。此时缺失与动力均为零，第二步必须等第一步结果经过编译并进入可访问内容。主体把实际运行中的输入和输出留作组合证据，另花资源比较候选。第 8 刻环境激活一项缺失，第 9 刻更新动力，第 10 刻新组合在一次外部响应中输出 18，第 11 刻收到反馈。撤销规则写入、关闭组合或读出时，测试表现不同。

## 2　接入自己的环境

~~~js
const { Core } = require('./index.cjs')
const agent = new Core({
  needs: [{ d: .8, a: 1 }],
  edges: [{ id: 'A', period: 2 }, { id: 'B', period: 3 }],
  policy: 'joint', retry: 'timed'
})
while (agent.nextTime < 20) {
  const f = agent.step()
  if (f.action?.token) {
    // 外界知道结果。主体只能在交付后处理选中路径的反馈。
    const result = Number(f.action.id === 'B')
    agent.feedback(f.action.token, result, 1)
  }
  console.log(f.t, f.m, f.action?.id, f.next.d)
}
const saved = JSON.stringify(agent.snapshot())
const restored = Core.resume(JSON.parse(saved))
~~~

用单文件时将导入路径换为 ./IDDCD-3.0.cjs。控制器可以读取行动和已经发生的观测。实验的隐藏成功率、未选动作结果及评价答案都应留在环境侧。

| 接口 | 语义 |
|---|---|
| new Core(config) | 创建主体，首批时间为 0。无边时仅有内部活动 |
| time / nextTime | 上一提交刻、下一到期刻。初始 time 为 −1 |
| schedule(at,event) | 在未来整数刻投递信息，返回主体本身。可在第一步之前选择 0 |
| step() | 前进一个到期批次。可以跳过没有事件的时刻。返回脱离内部状态的追踪记录 |
| feedback(token,y,delay) | 有回执的动作执行后调用且只调用一次。1 成功，0 失败，null 未观测。延迟为正整数，默认 1。允许多份不同来源或不同时刻的反馈同时在途 |
| pending | 当前尚未登记反馈的外部行动凭据。通行边无需回执 |
| inspect() | 当前内部状态副本，不包含未来事件队列。研究者读出，不等于主体自我察觉 |
| snapshot() / Core.resume(s) | 可信实验用的完整可续跑快照，含待接收消息、未登记回执及规则版本。只接受本版格式。外部环境的时钟和随机数状态需另行保存 |
| assess(skills,cases) | 枚举主体在一次调用中可用的规则，返回 matched、total、best、capable。测试输入为非空的 [{x,y}] 数组，不回写主体 |
| executeSkill(skills,name,x) | 调用已安装或基础操作。无可用结果返回 null |
| sequenceName(first,second) | 返回按先后顺序识别的内部组合名称，用于检测和任务路由 |

### 时间与同批因果

同批行动读取旧的图、动力、结构和情绪存量。到期的外界刺激可以提交新状态或启动一个活动。两个已完成结果同时保留，同刻取消不能抹掉已完成的结果。动作在 t 发出，delay=1 的结果在 t+1 到达并写入，最早影响 t+2 的行动。没有观测就没有成败证据。只在时钟到期时更新对应变量。资源在每批分配，活动按工作单元计费。时间推进是逻辑并发，不依赖操作系统线程顺序。

### 追踪记录

- f.d、f.a、f.m、f.z 是提交前的缺失、激活、已有动力和 Z。f.generated 是新动力向量，动力时钟未到则为 null。f.next 提供提交后的关键量。
- f.channels 包含各候选权重、方向性资源贡献、实际分配、阈值与可执行性。f.ledger 中 used、control、reserved、free 之和等于 capacity。低于启动阈值仍可能花费资源。
- f.action 为唯一动作或 null。goal 表示本批达标的目标候选。仅靠自动请求可有行动，无需生成新目标。通行和补给动作按已知边到达终点，补给成败独立返回。
- f.completed、failed、cancelled 分开记录活动结局。f.results 是实际内部运算输出，f.visible 是本批编译成功的内容。f.proposals 是本批生成、以后才有机会执行的组合学习任务。
- f.pressure 提供各项新压抑、有效存量、Z 新生及释放。f.births 按事件记录新生情绪。f.versions 记录路径证据和技能状态的版本。版本号不可直接当成自我超越次数。

## 3　参数与干预

完整默认值和校验在 src/config.cjs 中。未知配置键会被拒绝。名称使用非空字符串。所有量均为模型时间和无量纲数。

| 配置 | 常用设置与解释 |
|---|---|
| needs | 非空数组。每项 d=.8，a=1，l=.10，tonic=.08，sensitivity=.04，dose=.48，theta=.35。block=null 使用已见路径的受阻估计。affectGain 默认为零，可让既有绝望量影响下一轮缺失 |
| position、edges | 默认 home。每条边必须有唯一 id，默认从 home 回 home，need=0。need=null 为通行边。period=1、phase=0 指定开放时刻。threshold=.2，auto=0。skill 可要求已有执行结构，input 为整数 |
| policy、retry、horizon | joint 联合，plan 只规划，learn 只看当前边。额外重试可选 timed、none、constant。规划视界 1 至 64，默认 8 |
| learning | adaptive 按预测误差调节增益，fixed 固定 0.25，meta 用后来的同路径反馈比较快慢影子预测，frozen 冻结路径参数。冻结仍登记真实证据 |
| drive | kind 可选 common、instant、twin、mixed、stock。默认 common，下降留存 .75，上升步长 1，上限 3。cost 默认为零，启用后按本批定向占用结算 |
| clocks | life、need、drive、pressure、emotion、read 六个独立周期，默认均为 1。读取和情绪留存可以异步运行 |
| body | initial、capacity 默认 1，regen、keep、fatigue、control、reserve 默认 0。前两项指定生理初值与容量比例，后五项为恢复、维护、运行消耗、调节和保留 |
| pressure | gate=.30，delay=2，k=.12，rate=.10，relief=.04。压抑继续存在时可以产生 Z。释放量不从压抑中扣除 |
| mind | auto=.30，threshold=.10，zBias=1，decay=.8，topK=4，intermediate=false。emotionCost 默认 0，启用后 load 可选 sum、net、max |
| compose、install | 自动从实际依赖活动提取示例默认关闭，演示显式开启。install 默认开启，关闭时保留候选识别 |

### 外部投递

每个对象含 type，其他字段如下。活动名 job 在一次运行中唯一。以下所列为可运行的输入形式。

~~~js
const {Core} = require('./index.cjs')
const c = new Core({compose:true})
c.schedule(0,{type:'compute',job:'one',skill:'A',x:3})
c.schedule(0,{type:'compute',job:'two',skill:'B',after:'one'})
c.schedule(5,{type:'signal',need:0,a:.5,block:.8})
c.schedule(6,{type:'appraisal',id:'e1',source:'s1',target:'teacher',
  context:'exam',need:0,deadline:15,judgment:'possible',
  confidence:.85,doubt:true,phase:'final'})
while (c.nextTime<=8) c.step()
console.log(c.inspect().skills)
~~~

| type | 约束 |
|---|---|
| compute | 给出 job、skill、整数 x，或用 after 指定前序任务。基础 I 原样、A 加一、B 翻倍。after 只能读取已经编译的结果 |
| lesson | 给出 job、skill、整数 x、y。明确教学，与从运行历史提取示例分别实验 |
| cancel / forget | 分别指定 job 或 skill。撤销安装保留证据。依赖该结构的上层功能会暂时不可执行 |
| signal | 指定 need 及 d、a、block 的任意非空子集。用于对照干预，同一字段同刻冲突会报错。直接设定 d 不登记真实成功 |
| appraisal | 字段见示例。judgment 为 possible、impossible、unknown。phase 为 mid 或 final。deadline 为包含当前刻的最后有效时刻。确信和怀疑分别记录 |
| release | 可指定非负 run、goal、overlap、extra，按运行和心理目标两条渠道结算。重叠量不得超过较小项，协同要求两项均正 |

compute 和 lesson 均可设 steps、period、auto、weight、threshold，默认分别为 1、1、.6、0、.5。多步活动只在有足够资源的到期批次前进。未编译队列和已编译结果缓存各至多 128 项。上游失败、被取消或结果被淘汰时，依赖任务会在下一次检查时失败。未知依赖最长等待 128 次调度。持续缺少资源的普通任务可用 cancel 中断。用户任务不使用 @pair/ 前缀，外部教学不使用 seq/ 前缀。

## 4　工程结构

| 文件 | 作用 |
|---|---|
| index.cjs、src/core.cjs | 唯一主体入口、批量提交、动作回执 |
| src/config.cjs、src/state.cjs | 配置校验、事件队列、快照检查 |
| src/dynamics.cjs、src/balance.cjs | 2.1 动力算子、时钟、需要与压抑结算 |
| src/activities.cjs | 活动实例、资源竞争、外部执行选择 |
| src/graph.cjs | 证据、适应性评分、有限视界规划 |
| src/appraisal.cjs | 来源评价、希望与绝望、前意识和可见内容 |
| src/coordination.cjs、src/skills.cjs | 组合证据、结构安装、调用与测试 |
| examples、test、research | 示例、回归测试、研究环境和逐组数据 |
| tools/bundle.cjs | 用本地源文件重建独立版，默认写入 dist |

## 5　复现与核对

~~~sh
node --test
node research/run.cjs > reproduced.json
node research/matched.cjs > matched-reproduced.json
node tools/bundle.cjs
node dist/IDDCD-3.0.cjs
~~~

第一个研究脚本输出应与 research/results.json 一致，第二个应与 research/matched.json 一致。两份 JSON 均为按组统计，单次轨迹可用 research/worlds.cjs 导出的 simulate 复算。若只需快速检查，在第一个研究脚本后加 --quick 可将每格缩减到 16 个种子，结果将与完整表不同。
