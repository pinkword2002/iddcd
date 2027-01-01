# IDDCD 3.0 Alpha 219

[简短研究记录](Alpha-219-notes.md) · [三层结构与数学模型](model219.md) · [六项核心设计](IDDCD-core-designs.md) · [六元交互理论](IDDCD-six-way-interaction.md)

在有 20 个站点的合成世界中，个体围绕生理、安全、认可、尊重和满足他人五类需要，自主找路、尝试服务、调用记忆和核验。原站两次尝试都落空时，先比较普通路线与至多两个异站目标，再决定是否专程前往。提前收到线索、后续行为改变、需要得到缓解均单独计量。运行时只接收所选路径上的局部观察、身体读数和行动回执。

## 先跑一次

建议 Linux 和 CPython 3.12。原生版只用标准库和包内代码，无须联网、密钥或重新训练。单文件版可直接运行

~~~sh
python3 -BIS IDDCD-3.0-Alpha-219.pyz demo --mode adaptive219 --scene patch --seed 2194621 --until 512
~~~

解压完整包，在包含本文件的目录执行

~~~sh
python3 -B run219.py demo --mode adaptive219 --scene patch --seed 2194621 --until 512
python3 -B replay219.py --example harm
python3 -B replay219.py --compare
python3 -B inspect219.py --example harm
python3 -B inspect219.py --example help
python3 -B inspect219.py --example tradeoff
python3 -B inspect219.py --example unchanged
python3 -B verify219.py --quick
~~~

- 命令行和 Live219 外部接口默认运行 shadow。指定 `--mode adaptive219` 启用研究策略。直接构造仿真类 Kernel219 或研究个体 Individual219 时，类的默认模式是 adaptive219。
- demo 使用临时目录，在一半进度关闭和恢复，输出两行 JSON。另加 `--trace` 可逐步查看决策和回执。trace218.timing 存放事前获证时间分布和期限，trace219.decision 给出候选站、后续动作差异概率 p_change、预计平均缺口收益 gain、综合评分 score、核验概率 p 与本次选择 chosen。没有邀约的步骤里该字段为空。
- trace219.last 是决策前已收到的上一拍结算。此处 score 表示依据实际选择和已知概率估算的收益 Γ，与 decision.score 的用途不同。progress219 的 pending 为未走满 12 步的邀约数。计时包含发起当步。
- [replay219](replay219.py) 从头重新仿真，检查原始世界摘要，再展示一组分支或一个世界的 14 策略比较。需要更小的源码包时，运行 `python3 -B build_replay219.py --test`，会在父目录生成轻量包并自动重跑示例。
- inspect219 根据原始动作还原两条路径。可用 `--seed 数字 --scene 场景 --tick 起点` 替换示例名，另加 `--json` 导出。站点编号指行动前位置。“双键落空”也是一条证据。举例按[预案](plan219.md)顺序取首个符合条件的记录。

### 复算路线评分时的细节

[路线公式](model219.md)里的站点失败次数 k 按 [站点结案规则](mind217.py)累计，最高记 4。同站再次双键落空距上次超过 56 步时，本次计为 1。成功补入时删除该站失败记录。相隔很久且未再次结案时，原记录仍在，降权随时间衰减。

## 延续同一个体

~~~sh
python3 -B run219.py run --dir .runtime/person219 --mode adaptive219 --scene patch --seed 2194621 --until 512
python3 -B run219.py run --dir .runtime/person219 --mode adaptive219 --scene patch --seed 2194621 --until 1024
python3 -B run219.py status --dir .runtime/person219 --mode adaptive219 --scene patch --seed 2194621
~~~

`--until` 是绝对步数。保留同一个目录、版本、模型权重、模式和环境参数。持续运行可改用 `--continuous`，用 Ctrl+C 在步骤边界停止。账本格式为 219.1，建议为本版新建目录并保留旧版账本。外部接口见 [live 协议](external215.py)及[中断测试](test_runtime219.py)。真实外部执行需由宿主按执行键去重并确认回执。

## 研究入口

| 问题 | 脚本 | 预案及结果 |
|---|---|---|
| 普通路线、预测和授权 | [路线](routing219.py) · [候选](offer219.py) · [预测](predict219.py) · [调度](mind219.py) | [模型](model219.md) · [路线选择](tune_route219.json) · [调度选择](tune219.json) |
| 如何获得先验 | [离线开发](develop219.py) · [拟合](fit219.py) | [原始样本](develop219.jsonl.gz) · [权重](prior219.json) |
| 一次核验改变什么 | [同史分叉](paired219.py) · [按步查看](inspect219.py) | [主预案](plan219.md) · [配对结果](paired219.json) |
| 最紧缺项是否同步缓解 | [需要保护](focus219.py) | [事后补充预案](focus_plan219.md) · [结果](focus219.json) |
| 不同停供条件下路线的适用范围 | [新样本与受控停供](regimes219.py) | [事后补充预案](regimes_plan219.md) · [结果](regimes219.json) |
| 只看到本人实际回执时能检验什么 | [单条经历](factual219.py) | [预案](factual_plan219.md) · [结果](factual219.json) |
| 长期收益和风险 | [竞争](bench219.py) · [独立账本](census219.py) · [独立规则](rival219.py) | [主试](main219.json) · [万步](longrun219.json) · [竞争设计](rival219.md) |
| 普通路线和核验各贡献多少 | [分解](factors219.py) | [预案](factors_plan219.md) · [结果](factors219.json) |
| 获证后改变判断的独立贡献 | [六分支干预](logic219.py) | [预案](logic_plan219.md) · [解读](logic219.md) · [结果](logic219.json) |
| 选择第二目标、调整概率是否有用 | [四分支选站](targets219.py) · [调节对照](gate219.py) | [选站预案](targets_plan219.md) · [选站结果](targets219.json) · [概率预案](gate_plan219.md) · [概率结果](gate219.json) |
| 仅用实际经历训练能否竞争 | [两种训练](train_one219.py) · [独立万步比较](access219.py) | [预案](access_plan219.md) · [结果](access219.json) |
| 同历史不同未来、换抽签方式 | [反向审查](audit219.py) · [随机流检验](couple219.py) | [压力预案](audit_plan219.md) · [审查](audit219.md) · [耦合预案](couple_plan219.md) · [结果](couple219.md) |
| 可见性、恢复和开销 | [信息隔离检查](guard219.py) · [恢复](continuity219.py) · [万步运行](long219.py) | [防泄漏](guard219.json) · [CPU 与内存](cost219.json) · [原生恢复](continuity_native219.json) |

### 三种核验比较的含义

- paired219 的 G 比较同一目标、同一时点主动前往或暂缓，之后恢复原策略。后续第 2–12 步动作是否有变化，依赖两条路径如何共用未来抽签。它不能单独辨识消息的影响。
- paired219 的 timing 按实际出现的机会加权，在事后固定的机会集合上比较调度。场内平均概率用到了后续机会，仅作回顾性统计。factual219 和 focus219 另用事前确定的开发授权率，gate219 则让不同的授权规则从头到尾各自演进。
- passive219 关闭专项跨站核验后，个体可以在原本会提出邀约的时点调用经历检索。与它比较衡量移除整个模块的总效果。暂缓一次核验、改变授权概率、删除整个模块回答不同的问题。

## 复核与重跑

~~~sh
python3 -B verify219.py --quick
python3 -B verify219.py --tests
python3 -B verify219.py --sample
python3 -B verify219.py --stats --jobs 3
python3 -B verify219.py --physical --jobs 3
python3 -B verify219.py --replay --jobs 3
~~~

默认 quick 校验源码锁、结果摘要、开发选择、决策判据、典型实例和四种后端的恢复签名。tests 运行回归测试。sample 不使用本地缓存，分别重跑各项试验首个 patch 世界及两种停供条件的首个种子。stats 从逐场存档重算统计和区间，含独立审查、候选站及训练条件对照。physical 依动作、令牌和环境种子重建主试、万步、授权概率对照的生理账本。replay 在临时目录重新仿真原生试验，需数小时和较多磁盘空间，按机器条件调整并行度。重新拟合权重和第三方集成需另外指定选项。直接运行单个研究脚本可能覆盖同名数据，建议优先使用验证入口。

- [主锁](frozen219.json)对应本地提交 9d3d2b8，[补充清单](supplements219.json)与[独立扩展](extension219.json)分开留存。停供和需要保护两项在发现相应现象后追加，分别使用新种子和独立于发现样本的预定轨迹，单列于 verify219 中。开发和各组正式仿真分开用种子。清单用于本地检查，未作第三方时间认证。[归档摘要](results219.json)可核对 219 结果文件。完整包另含 SHA256SUMS。
- 主试、万步、授权及训练条件对照的 .jsonl.gz 每行保存一个世界的多策略结果。ledger 经 Base64 和 zlib 解码后，依次为动作、令牌低字节、调用及严重状态、站点及服务标志。见 [Observer](bench219.py) 和 [rebuild](census219.py)。配对、选站、通道和单轨迹试验对应各自的压缩明细。有效统计单位为环境种子，重叠窗口保留在同一组。
- 本版接续 Alpha 218 本地提交 eac3f13。旧版脚本用于基线、独立物理模型与回归测试，旧版完整结果留在原工程。旧版锁定基准的兼容方式见 [reference218](reference218/README.md)。本版入口为 run219、verify219 和 build219。

## 可选依赖

只有重新拟合三套预测器才需 [训练依赖](fit-py312.txt)。当前记录使用 CPython 3.12.14。建议与 SDK 分开安装。

~~~sh
python3 -m venv .runtime/fit
.runtime/fit/bin/python -m pip install -r fit-py312.txt
.runtime/fit/bin/python -B verify219.py --refit
~~~

可选后端 graph 使用 LangGraph 和 SQLite 检查点。sdk 增加 [Letta Code 本地编译](vendor/letta215/ORIGIN.md)、Mem0 SDK 和本地 Qdrant。rolling 每 512 步轮换索引。原生版包含 [Mem0 排序代码](vendor/mem0/ORIGIN.md)。使用本地结构化记忆、站点编码和固定短句回放。本轮未调用在线大模型，未启用 spaCy 或 fastembed 的可选检索功能。首次安装第三方依赖需要网络、Git、Node 24 和 npm。

~~~sh
python3 -m venv .venv
.venv/bin/python -m pip install -r sdk/lock-py312.txt
mkdir -p .runtime
cp sdk/package.json sdk/package-lock.json .runtime/
npm ci --prefix .runtime --ignore-scripts --no-audit --no-fund
export MEM0_TELEMETRY=false
.venv/bin/python -B run219.py demo --mode adaptive219 --backend sdk --until 128
.venv/bin/python -B verify219.py --sdk
~~~

`--sdk` 重放四种后端的强制退出及两条万步 SDK 轨迹。对照动作、回执、六元视角、完整状态及预测记录，机器时间和磁盘占用会因环境而变。运行 `python3 -B build219.py --bundle` 可在父目录重建单文件运行器和完整包。交付包排除个人运行目录、缓存、日志和虚拟环境。
