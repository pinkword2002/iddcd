# IDDCD 3.0 Alpha 221

[简短研究记录](Alpha-221-notes.md) · [主要数据表](tables221.md) · [三层结构图与公式](model221.md) · [独立反向审查](audit221.md) · [多核加速](parallel221.md) · [机器可读核对结果](results221.json)

在一个有 20 个补给站的模拟世界，个体根据生理、安全、认可、尊重和满足他人五类缺口自行选择行动。如果某站今天提供了意外的补给，它要判断还有哪些站可能也变了、等自己赶到是否仍有变化、要不要先绕路核验。**过去实测到的事实、规划时临时相信的用途、最终获得的补给分开记录。** 需要越紧迫，选错一次的后果也可能越重。

研究沿用[六项核心设计](definitions/IDDCD-core-designs.md)与[六元交互理论](definitions/IDDCD-six-way-interaction.md)，保留自我实现与自我超越的原定义。主体不接收真实变化范围、时长、未访问地图或反事实。研究只使用本地模拟、固定离线线索和已有预测先验，不请求在线大模型。模拟中的高危、触顶与压力没有临床含义。

## 先跑一遍

原生版在 Linux、CPython 3.12.14 下验证，只需标准库和包内代码。在可写目录运行单文件版

~~~sh
python3 -BIS IDDCD-3.0-Alpha-221.pyz demo --mode adaptive221 --scene wide48 --seed 32100055 --until 376
~~~

也可解压任一源码包，在 `README221.md` 所在目录运行

~~~sh
python3 -B run221.py demo --mode adaptive221 --scene wide48 --seed 32100055 --until 376
python3 -B replay221.py --case probe --side worst --rows 12
python3 -B replay221.py --case probe --side best --rows 12
python3 -B replay221.py --case brake --side worst --rows 4
python3 -B replay221.py --case view --side best --rows 4
python3 -B replay221.py --study matrix --seed 32110060 --scene wide48
~~~

- 命令行和 `Live221` 默认 `shadow`。直接构造仿真类 `Kernel221` 和 `Individual221` 默认 `adaptive221`。比较上版可显式传 `--mode adaptive220`。研究策略不会自动接手旧个体。
- `demo` 运行到中点，关闭后恢复，显示两行 JSON。上例终点 `settled=376`，`progress221.changes=12`、`offers=2`、`started=0`。有些发现是同一事件里的重复证据。邀请可以被否决。加 `--trace` 逐步查看来源与临时视图 `trace221.source / lens`、折减 `brake`、核验 `probe`、六元记录 `six` 和实际回执 `receipt`。
- `replay221.py` 重新生成当时的完整决策状态。`probe` 强制本次接受或暂缓，`brake` 比较当步是否折减紧迫加分，`view` 当步保留或关闭临时视图。其后两路各自正常行动。最好和最坏个案按 12 步平均缺口差选出，不能代替总体估计。`--rows` 仅限制显示，均核对 32 步摘要。
- `--study` 读取试验专用授权流并从头重跑，`--arm all` 重放该场全体策略。普通 `demo` 的随机授权流与正式试验不同，相同环境种子不保证轨迹相同。

## 新手入口

运行 `python3 -B example221.py` 观察中文的逐步动作与实际补入。加 `--steps 12 --all` 可打印最初 12 步。导入 `from example221 import run_demo` 后可传入 `on_step` 回调读取每一步的公开事件。

## 哪些组件实际参与了决策

[运行结构图 PNG](runtime221.png) · [矢量图 SVG](runtime221.svg) · [Mermaid 源码](runtime221.mmd) · [调用计数](usage221.json)

主试验经 [bench221.py](bench221.py) 直接调用各策略的决策与反馈函数。每步由模拟器结算。三层描述心理功能的归属，程序在同一个主体内共享记录，六元视角按需计算。层间连线不表示每一步都经过所有层。内核联调、语言接口检查及大规模策略比较的统计单位不同。

| 部件 | 候选策略的主路径 | 另行检验的范围 |
|---|---|---|
| 文本理解 | 规则与已保存的 1.5B 文本线索 | 测过更换回放表和关闭线索。未做实时生成 |
| 世界模型 | 从回执学习，比较失败风险、移动延迟与预期补入，估算变化的范围和持续时间 | 没有预训练的外部世界模型 |
| 记忆与 Mem0 | 原生记忆，按需调用随包附带的开源排序函数 | 另测 Mem0 SDK 和本地 Qdrant |
| 注意与 Letta | 原生的双焦点选择 | 另测 Letta Code 本地上下文编译 |
| 调度与 LangGraph | 主试验直接执行决策、行动和更新 | 另测 LangGraph 与 SQLite 的中断恢复 |
| 检索增强生成 RAG | 检索结果作为估计风险的依据 | 未接通检索后由大模型生成回答的流程 |

`python3 -B usage221.py --check` 只用一个开发种子，在 `wide48`、`patch` 各执行 10,000 步，并对照未启用调用计数时的完整输出。两场合计，世界模型风险预测 29,784 次，Mem0 排序 169 次，离线文本命中 1,044 次。早期的本地语言推理、外部记忆检索、Letta 编译和图调度入口均未调用。这里的计数只描述这两条样例。每步可以比较多个地点。当前的行动后果由 [mind216.py](mind216.py) 等直接计算，本次没有调用旧的 `Workspace213.simulate` 函数。

[固定索引](long_sdk221.json)和[轮换索引](long_rolling221.json)各 10,000 步，分别编译上下文 313 次，执行 5 次 SDK 检索。联调验证接口和恢复一致性，无法据此判断工具是否提高决策收益。

## 语言和世界模型的替换边界

运行 `python3 -B interfaces221.py` 可复算[接口检查](interfaces221.json)。三种配置各从同一环境种子开始，376 步时做快照，再比较原个体和恢复个体后续 32 步的行为、回执和状态。脚本不修改正式候选。

- 当前决策层经过 `EvidencePort213` 读取 `REPLAY212` 的 1.5B 或 0.5B 记录，或传入 `bank=None` 关闭模型线索。每表 31 条精确文本，调用数是查表次数。早期 `Local177/178` 支持本地权重，但 221 的正常入口未连接实时生成后端。
- `World213` 保存经验，`Workspace213` 模拟行动，`Competition214` 在内部假设之间分配权重。当前环境切换会重建同类型账本和假设池。替换整套预测后端还需约定状态、真实回执、预测及快照的接口。`World221` 在这里属于外部模拟环境。

## 恢复同一个体

~~~sh
python3 -B run221.py run --dir .runtime/demo-A --mode adaptive221 --scene renewal --seed 32100055 --until 256
python3 -B run221.py run --dir .runtime/demo-A --mode adaptive221 --scene renewal --seed 32100055 --until 512
python3 -B run221.py status --dir .runtime/demo-A --mode adaptive221 --scene renewal --seed 32100055
~~~

同一个主体、时期和版本使用同一个专用目录。`--until` 为绝对目标，重发不会重复行动。切换模式或版本请另用新目录。`run --continuous` 持续运行至正常中断。`live` 仅通过本地标准输入输出交换初始观察、动作请求与匹配的执行回执，对端须自行保证同一键只产生一次实际效果。

## 怎样复核

| 命令或文件 | 检查范围 |
|---|---|
| `python3 -B verify221.py --quick` | 检查包内摘要、原始定义、开发选择、正式判据、故障恢复一致性和数据表。无需重跑全部行动 |
| `python3 -B verify221.py --tests` | 运行本版单元测试和反例测试 |
| `python3 -B verify221.py --stats` | 从逐种子记录重算主比较，另用独立实现复核，再重算机制、审查与对手结果 |
| `python3 -B verify221.py --replays --jobs 2` | 重跑四个指定世界、各类分支及独立对照样例 |
| `python3 -B verify221.py --physical --jobs 2` | 从全部主试验行动重建环境和结算，另查独立审查及追加比较。需完整包内的三份逐步记录 |
| `python3 -B verify221.py --native` | 在临时目录重做原生进程中断和恢复 |
| [主预案](plan221.md) · [开发选择](tune_plan221.md) · [冻结摘要](frozen221.json) | 各组种子、费用和预算、统计单位、预先设定的比较与失败条件 |
| [独立统计复算说明](independent_stats221.md) · [复算结果](independent_stats221.json) | 重新构造 455 个成对比较，含 431 项判据和 24 项诊断 |
| [精确反例](theory221.md) · [简单策略](rival221.md) · [对手边界](rival_bound221.md) | 比较在不同信息下最优动作是否可辨识，明确简单策略可胜出的条件 |
| [机制预案](mechanism_plan221.md) · [紧迫加分诊断](urgency_plan221.md) | 预测、一次决策干预、同史环境干预和三个排序阶段的核对。最后一项复用决策干预组 |
| [核验时机配平](timing_plan221.md) · [结果](timing221.json) | 同一批邀请下配平当次预期核验数，比较原分配、仅用当步分数、均匀分配 |
| [逐站位置和存续](location_plan221.md) · [结果](location221.json) | 在看到总变化量不足以判断位置后，另取 96 个种子比较同一站的两种外部状态 |
| [警示与三因素分解](attribution_plan221.md) · [结果](attribution221.json) | 盲审后追加。比较多个警示是否同时生效，另按三因素全部顺序分解策略差异 |
| [并行警示在原候选中的直接检验](alerts_plan221.md) · [结果](alerts221.json) | 另取 64 个新种子，比较只保留最新警示、并行保留、原候选和简单规则 |
| [证据联系](sources221.md) · [追加行动试验](calibrate_plan221.md) | 关联误差分解、条件表和合并表的新种子检验，单独报告 |
| [运行成本](cost221.json) · [故障实验](continuity221.py) · [长程适配](long221.py) | 真实 CPU 时间、进程故障与两个本地 SDK 后端的长程状态 |

两种源码包都可从种子重跑。回放包只省略 `matrix221.jsonl.gz`、`retention221.jsonl.gz`、`sustained221.jsonl.gz`，保留每条正式轨迹的指标、行动摘要及全部比较代码。`SHA256SUMS221` 为本包清单。`README.md`、`LIGHTWEIGHT` 和 `SHA256SUMS` 是导入的 220 原件，仅适用于当时的版本。

## 整组重放入口修正

早期源码快照中的 `replay221.py --suite` 把模拟器的五项参数直接传给了需要六项参数的核对器，整组重放会在结果比较前停止。正式包按独立清单查找同一任务，同时检查种子、场景、授权流、时长、策略集合与冻结版本。增加了完整任务清单检查和两策略实际重放测试，故意替换授权流时必须拒绝。修正只涉及重放入口，原策略、试验数据和统计判据均保持不变。

## 从空目录重做三组主试验

加速执行、用户询问时的进度快照及多机分片方法见[运行与调度记录](parallel221.md)。[复用一致性](signals221.json)及[分片清单](parallel_summary221.json)与科学结果分开。以下给出不启用加速的原始命令。

复算全部行动需要数小时以上，建议先按上文重跑单个策略。以下使用一个新的输出目录，保留原始数据。`bench221.py` 在同目录重启可复用与冻结版本一致的完整分片。更换 Python 版本和压缩库可能改变字节摘要。

~~~sh
out=$(mktemp -d)
for stage in matrix retention sustained
do
    python3 -B bench221.py "$stage" --jobs 4 --out "$out" || exit 1
    python3 -B statistics221.py "$stage" --data "$out" --out "$out" --jobs 2 || exit 1
    python3 -B physical221.py "$stage" --data "$out" --out "$out" --jobs 2 || exit 1
    cmp "$out/${stage}_physical221.json" "${stage}_physical221.json" || exit 1
    cmp "$out/${stage}_stats221.json" "${stage}_stats221.json" || exit 1
done
python3 -B -IS independent_stats221.py all --data "$out" --out "$out/independent_stats221.json"
cmp independent_stats221.json "$out/independent_stats221.json"
~~~

## 可选的本地组件

`graph` 走 LangGraph 和 SQLite。`sdk` 另用 [Letta Code 的本地上下文编译](vendor/letta215/ORIGIN.md)、Mem0 SDK 及本地 Qdrant。`rolling` 每 512 步轮换索引。原生模式随包附带 [Mem0 排序代码](vendor/mem0/ORIGIN.md)。SDK 模式使用确定性本地向量和检索，未启用可选 BM25 或 spaCy 全模型。可选依赖安装需要网络、Git、Node 24 与 npm。运行时无需远程模型密钥。

~~~sh
python3 -m venv .venv
.venv/bin/python -m pip install -r sdk/lock-py312.txt
mkdir -p .runtime
cp sdk/package.json sdk/package-lock.json .runtime/
npm ci --prefix .runtime --ignore-scripts --no-audit --no-fund
MEM0_TELEMETRY=false .venv/bin/python -B verify221.py --sdk
~~~

使用 `python3 -B pack_model221.py --out ../distribution` 另行导出可直接编辑的模型源码包，含中文入口、接口检查、模型示意图和简短研究记录。

从完整源码包使用 `python3 -B build221.py all --out ../distribution` 可重新构建并在新目录自检两种压缩包和原生单文件版。
