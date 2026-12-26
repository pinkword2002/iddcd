# 通用核心接口与第一轮实验复现

探索通道的输入、运行规则和新增接口见 [主说明](README.md)。旧版演示使用显式前序依赖，运行 `node examples/demo.cjs` 可重现。

## 接入自己的环境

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

用单文件时将导入路径换为 ./IDDCD-3.0-alpha.5.cjs。控制器可以读取行动和已经发生的观测。实验的隐藏成功率、未选动作结果及评价答案都应留在环境侧。

| 接口 | 语义 |
|---|---|
| new Core(config) | 创建主体，首批时间为 0。无边时仅有内部活动 |
| time / nextTime | 上一提交刻、下一到期刻。初始 time 为 −1 |
| schedule(at,event) | 在未来整数刻投递信息，返回主体本身。可在第一步之前选择 0 |
| step() | 前进一个到期批次。可以跳过没有事件的时刻。返回脱离内部状态的追踪记录 |
| feedback(token,y,delay) | 有回执的动作执行后调用且只调用一次。1 成功，0 失败，null 未观测。延迟为正整数，默认 1。允许多份不同来源或不同时刻的反馈同时在途 |
| pending | 当前尚未登记反馈的外部行动凭据。通行边无需回执 |
| quote(edge,context) | 计费模式的只读报价。remaining 表示扣款前的余额，fee 为检索附加费，charge 为本次总支出，拒绝时两项费用为 0。未开启计费时调用会报错 |
| preview(edge,context) | 允许尝试时的候选视图，计费阻断时返回 null。预算外部管理时继续支持原接口 |
| predict(edge,context,x) | 免费读取已确认关联，未确认返回 null。只能用于观察，真实行动仍须通过资源分配 |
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

### Alpha 5 的组容量与换组权重

- `discovery.slots` 设定一组至多取出的已学构件数，允许 2 至 6 的整数，默认 4。基本操作 A、B 不占用名额。该值影响构件选取、候选、归因及查尽判断。报价中的 `stats.slots` 仍表示剩余的探索机会，与组容量不同。
- `discovery.timingWeight` 默认 null。采用预算换组时，null 使用长短期预测的混合结果。显式传入 0 至 1 之间的数会固定近期组的权重，仅允许与 `timing:'budget'`、`failureGain:0` 一起使用。0 和 1 都有效。该设置既不冻结预测器，也不改变起始组。若要固定从早期开始，请另设 `window:'rotate'`。
- `view.origin` 保留当时的预测，`stats.other` 给出决策时实际使用的对侧权重。若当前在近期组，对侧权重等于 1 减近期权重。首次报价尚未清点付费组，stats 为 null。用 `frame.charges` 确认实际结算。
- 研究脚本中的 `intervene(c,source)` 只用于题间快照。source 默认 0.5，将固定组的副本改用学习权重。传 null 则将学习组的副本固定为 0.5。它拒绝仍有待登记反馈或排队事件的源状态，不会改写原主体。参见 [实现](research/weight.cjs) 和 [示例](examples/weight.cjs)。

### Alpha 4 的检索预算

在 discovery 下设置 budget、switchCost、timing 及 failureGain，约束和示例见 [预算指南](GUIDE-ALPHA4.md)。状态保存在 accounts，paidCues 为累计收费机会数。每个账户的剩余量可由 budget 减 spent 得到。若需新一轮独立搜索，请使用新的情境标识。重放同一情境会继承其余额和排除记录。

- 所有计费线索在仲裁前同时从旧状态报价。记录见 frame.charges，按路径和情境匹配。allowed 表示可付费参与，swap 表示实际更换检索集合。无回执时仅计费，禁止增加排除证据。
- reason 的 open 和 continue 分别为首次检索和继续。periodic、reserve、exhaust 分别为原周期换组、提前留出机会、查尽换组。verify 和 direct 为复核与调用。insufficient 和 depleted 为余额不足或候选查尽。
- 动态判断时 stats 描述决策前已付费的一侧。total 和 left 是不同候选总数与未排除数，other 是对侧权重，slots 是换组并预留复核后用于探索的机会数，deficit 是估计的缺口。换组时 view 描述拟使用的新一侧。完整公式见 [研究记录](RESEARCH.md)。
- 每次有效负回执可在 frame.exhaustions 中产生零到两条记录。相同函数可属于两侧。已查尽一侧的经验只进入以后开户的同需要情境。确认归因仍由 frame.adaptations 单独报告。
- 预算不足不会抹去已付费的在途消息。若回执有延迟，外部环境仍应推进时钟，在其提交后重新报价。未获资格的线索没有动作，无需反馈。真实动作若无观测仍须调用 feedback(token,null)。

## 参数与干预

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
| compose、install | 自动从实际依赖活动提取示例默认关闭，旧版演示显式开启。install 默认开启，关闭时保留候选识别 |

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
| cancel / forget | 分别指定 job 或 skill。撤销教学结构的安装并保留证据。禁止直接删除 @auto/ 结构。依赖该结构的上层功能会暂时不可执行 |
| signal | 指定 need 及 d、a、block 的任意非空子集。用于对照干预，同一字段同刻冲突会报错。直接设定 d 不登记真实成功 |
| appraisal | 字段见示例。judgment 为 possible、impossible、unknown。phase 为 mid 或 final。deadline 为包含当前刻的最后有效时刻。确信和怀疑分别记录 |
| release | 可指定非负 run、goal、overlap、extra，按运行和心理目标两条渠道结算。重叠量不得超过较小项，协同要求两项均正 |

compute 和 lesson 均可设 steps、period、auto、weight、threshold，默认分别为 1、1、.6、0、.5。多步活动只在有足够资源的到期批次前进。未编译队列和已编译结果缓存各至多 128 项。上游失败、被取消或结果被淘汰时，依赖任务会在下一次检查时失败。未知依赖最长等待 128 次调度。持续缺少资源的普通任务可用 cancel 中断。用户任务不使用 @pair/ 前缀，外部教学不使用 seq/ 或 @auto/ 前缀。

## 工程结构

| 文件 | 作用 |
|---|---|
| index.cjs、src/core.cjs | 唯一主体入口、批量提交、动作回执 |
| src/config.cjs、src/state.cjs | 配置校验、事件队列、快照检查 |
| src/dynamics.cjs、src/balance.cjs | 2.1 动力算子、时钟、需要与压抑结算 |
| src/activities.cjs | 活动实例、资源竞争、外部执行选择 |
| src/organization.cjs | 逐需要的检索经验、条件预测、切换及回执归因 |
| src/budget.cjs、src/programs.cjs | 每情境的检索预算、切换判断、查尽记录及候选生成 |
| src/discovery.cjs | 试探、确认、情境关联与证据校验 |
| src/graph.cjs | 证据、适应性评分、有限视界规划 |
| src/appraisal.cjs | 来源评价、希望与绝望、前意识和可见内容 |
| src/coordination.cjs、src/skills.cjs | 组合证据、结构安装、调用与测试 |
| examples、test、research | 示例、回归测试、研究环境和逐组数据 |
| tools/bundle.cjs | 用本地源文件重建独立版，默认写入 dist |

## 复现与核对

~~~sh
node --test
node research/run.cjs > reproduced.json
node research/matched.cjs > matched-reproduced.json
node tools/bundle.cjs
node dist/IDDCD-3.0-alpha.5.cjs
~~~

第一个研究脚本输出应与 research/results.json 一致，第二个应与 research/matched.json 一致。两份 JSON 均为按组统计，单次轨迹可用 research/worlds.cjs 导出的 simulate 复算。若只需快速检查，在第一个研究脚本后加 --quick 可将每格缩减到 16 个种子，结果将与完整表不同。
