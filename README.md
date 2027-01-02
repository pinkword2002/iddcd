# IDDCD · 内在驱动的动态认知发展模型

Intrinsic-Driven Dynamic Cognitive Development Model

个体追求什么，怎样理解反馈，过去的经历又如何改变下一次选择？本仓库用可复现的模拟实验研究需要、情绪、行动与能力发展之间的关系。

## IDDCD 3.0 Alpha 228–239 · 预测更准，行动就更好吗？

**[Alpha 239 研究入口](IDDCD-3.0-alpha239/README.md)** · [简短记录](IDDCD-3.0-alpha239/src/Alpha-239-notes.md) · [十二阶段路线](IDDCD-3.0-alpha239/src/road239.md) · [模型结构](IDDCD-3.0-alpha239/src/mechanisms239.md) · [模型源码](IDDCD-3.0-alpha239/src/mind239.py) · [Alpha 240 交接](IDDCD-3.0-alpha239/src/handoff240.md)

[研究包 ZIP](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha239/downloads/IDDCD-3.0-Alpha-239-research.zip?download=1) · [模型源码 ZIP](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha239/downloads/IDDCD-3.0-Alpha-239-model.zip?download=1) · [单文件程序](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha239/downloads/IDDCD-3.0-Alpha-239.pyz?download=1) · [完整轨迹与还原方法](https://github.com/pinkword2002/iddcd/tree/research/iddcd-3.0-alpha239-data/downloads/IDDCD-3.0-Alpha-239-data)

Alpha 228–236 在同一内核中研究授权、预测、紧迫需要保护、结构分化与他者交互。237–239 检验外部迁移、人类行为资料和整机表现。保留[六项核心设计](IDDCD-3.0-alpha239/src/definitions/IDDCD-core-designs.md)与[六元交互理论](IDDCD-3.0-alpha239/src/definitions/IDDCD-six-way-interaction.md)。

实际行进路线的预测误差下降，但对改道净收益的预测仍弱于恒零预测。主组严重需要缺口时间占比从 227 的 16.121% 降至 239 的 15.951%，差异尚未得到确认。独立压力测试中有 8 项相对竞争策略 `partial` 明确超限。**暂不进入 Beta，日常入口保留 `shadow` 模式。**

## IDDCD 3.0 Alpha 226 · 旧经验何时可以重新参与决策？

**[研究入口与核心复核](IDDCD-3.0-alpha226/README.md)** · [简短记录](IDDCD-3.0-alpha226/src/Alpha-226-notes.md) · [模型结构](IDDCD-3.0-alpha226/src/model226.md) · [核心源码](IDDCD-3.0-alpha226/src/mind226.py) · [对照表](IDDCD-3.0-alpha226/src/comparison226.md) · [下一阶段交接](IDDCD-3.0-alpha226/src/handoff227.md)

[模型源码 ZIP](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha226/downloads/IDDCD-3.0-Alpha-226-model.zip?download=1) · [单文件程序](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha226/downloads/IDDCD-3.0-Alpha-226.pyz?download=1) · [离线交互回放](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha226/downloads/IDDCD-3.0-Alpha-226-replay.html?download=1) · [Alpha 227 交接包](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha226/downloads/IDDCD-3.0-Alpha-227-handoff.zip?download=1)

[Alpha 225](IDDCD-3.0-alpha226/src/Alpha-225-notes.md) 研究规则的长期价值与过期经验隔离。226 用个体亲自获得的反馈预测变化还会持续多久，检验恢复证据，并从限时示范中学习竞争规则。沿用[六项核心设计](IDDCD-3.0-alpha226/src/definitions/IDDCD-core-designs.md)与[六元交互理论](IDDCD-3.0-alpha226/src/definitions/IDDCD-six-way-interaction.md)。

在复杂情境和长程模拟中，相比 225，226 的严重需要缺口时间占比分别下降 0.905 和 0.773 个百分点，仍高于惯常用途规则。在[独立竞争](IDDCD-3.0-alpha226/src/rival226.md)中，226 相比 225 增加 0.734 个百分点。保留研究候选，日常入口继续使用 `shadow`。

使用 CPython 3.12，在仓库根目录运行。第一条可直接演示。第二条从随附交接包校验并补齐三个示例和回放文件。第三条核对精简版本的源码、预案与核心证据。大型逐步轨迹保留在独立研究包，未纳入此分支。

~~~sh
python3 -BES IDDCD-3.0-alpha226/src/iddcd226.py example --compare
python3 -BES IDDCD-3.0-alpha226/prepare226.py
python3 -BES IDDCD-3.0-alpha226/src/verify226.py --core
~~~

## IDDCD 3.0 Alpha 224 · 更准确地估计贡献，能否改善行动？

**[新窗口交接包](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha224/downloads/IDDCD-3.0-Alpha-225-handoff.zip?download=1)** · [启动词](IDDCD-3.0-alpha224/handoff/START-HERE.md) · [交接书与 Alpha 225 建议](IDDCD-3.0-alpha224/handoff/IDDCD-3.0-Handoff-Alpha-225.md) · [研究目录与数据还原](IDDCD-3.0-alpha224/README.md)

[模型源码 ZIP](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha224/downloads/IDDCD-3.0-Alpha-224-model.zip?download=1) · [单文件程序](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha224/downloads/IDDCD-3.0-Alpha-224.pyz?download=1) · [离线回放](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha224/downloads/IDDCD-3.0-Alpha-224-replay.html?download=1) · [结构图](IDDCD-3.0-alpha224/src/model224.md) · [研究记录](IDDCD-3.0-alpha224/src/Alpha-224-notes.md) · [对照表](IDDCD-3.0-alpha224/src/comparison224.md)

Alpha 222 将外部竞争方法转化为内部规则。223 把存在、激活、提案、决策、发展五项权限分开。224 跟踪一次授权能否改变行动、减轻需要负担，以及两条规则联用和产生后代后的效果。保留[六项核心设计](IDDCD-3.0-alpha224/src/definitions/IDDCD-core-designs.md)和[六元交互理论](IDDCD-3.0-alpha224/src/definitions/IDDCD-six-way-interaction.md)。

在 96 个配对模拟世界中，撤去示范后出现严重需要缺口的时间占比为 224 的 17.336% 和 223 的 17.408%。差值的校正区间跨零。信用估计误差下降，整机优势尚未证实。日常策略保持 `shadow`。下一阶段拟分开检验紧迫时暂停外源投票和恢复旧记录的影响。

~~~sh
python3 -BES IDDCD-3.0-alpha224/src/iddcd224.py example
python3 -BES IDDCD-3.0-alpha224/restore224.py
python3 -BES IDDCD-3.0-alpha224/src/verify224.py --quick
~~~

## IDDCD 3.0 Alpha 221 · 旧经验何时应当暂停使用？

**[下载模型源码（ZIP，约 1.6 MB）](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha221/downloads/IDDCD-3.0-Alpha-221-model.zip?download=1)** · [单文件运行包](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha221/downloads/IDDCD-3.0-Alpha-221.pyz?download=1) · [完整研究工程与数据还原](IDDCD-3.0-alpha221/README.md) · [下载本分支全部文件](https://github.com/pinkword2002/iddcd/archive/refs/heads/research/iddcd-3.0-alpha221.zip)

[实测结构图](IDDCD-3.0-alpha221/src/runtime221.png) · [三层结构与公式](IDDCD-3.0-alpha221/src/model221.md) · [简短研究记录](IDDCD-3.0-alpha221/src/Alpha-221-notes.md) · [结果表](IDDCD-3.0-alpha221/src/tables221.md) · [独立反向审查](IDDCD-3.0-alpha221/src/audit221.md)

模拟个体发现补给站改变用途时，需要估计还有哪些站受影响、变化能持续多久，以及是否值得绕路核验。研究保留[六项核心设计](IDDCD-3.0-alpha221/src/definitions/IDDCD-core-designs.md)与[六元交互理论](IDDCD-3.0-alpha221/src/definitions/IDDCD-six-way-interaction.md)。

在八种换位情境中，任一需要缺口达到 0.75 的时间占比从 Alpha 220 的 7.96% 降至 5.85%。改善集中在八站同时换位时。独立审查中，出现多组变化时，简单警示规则表现更好。221 仍为研究候选。数据来自模拟，主试验没有调用在线大模型。

在模型源码包解压目录运行 `python3 -B example221.py`。若下载了本分支，在仓库根目录运行以下命令。原生模式已用 Linux 与 Python 3.12 验证。

~~~sh
python3 -B IDDCD-3.0-alpha221/src/example221.py
python3 -B IDDCD-3.0-alpha221/src/verify221.py --quick
python3 -B IDDCD-3.0-alpha221/restore221.py --zip
~~~

## IDDCD 3.0 Alpha 218 · 何时值得主动核验？

**[源码与运行方法](IDDCD-3.0-alpha218/)** · [简短研究记录](IDDCD-3.0-alpha218/Alpha-218-notes.md) · [三层结构与数学模型](IDDCD-3.0-alpha218/model218.md) · [独立复核](IDDCD-3.0-alpha218/check218.md)

[下载单文件运行包](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha218/downloads/IDDCD-3.0-Alpha-218.pyz?download=1) · [下载完整工程与实验数据](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha218/downloads/IDDCD-3.0-Alpha-218.zip?download=1)

模拟个体预测按原计划行动时，多久能自然获得新证据，再权衡专程核验的收益、绕行代价与放弃的服务。模型保留[六项核心设计](IDDCD-3.0-alpha218/IDDCD-core-designs.md)和[六元交互理论](IDDCD-3.0-alpha218/IDDCD-six-way-interaction.md)。

在 3,079 对故障范围明确的模拟决策中，主动核验使到期判断正确率从 59.47% 提高到 62.49%。在万步试验中，相比 Alpha 217，平均需要缺口未见稳定改善。

在 Linux 下使用 CPython 3.12，从仓库根目录运行演示并核对实验数据。

```sh
python3 -BIS downloads/IDDCD-3.0-Alpha-218.pyz demo --mode adaptive218 --scene patch --seed 2184121 --until 512
cd IDDCD-3.0-alpha218
sha256sum -c SHA256SUMS
python3 -B verify218.py --quick
```

## IDDCD 3.0 Alpha 131 · 最小自主智能体与动力反转实验

**[结构图、公式与运行方法](IDDCD-3.0-alpha131/)** · [研究记录](IDDCD-3.0-alpha131/Alpha-131-notes.md) · [下载离线包](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha131/downloads/IDDCD-3.0-alpha.131.zip?download=1) · [实验演练页](IDDCD-3.0-alpha131/task131.html)

智能体根据五类需要选择目标，尝试两步动作，并用延迟反馈更新经验。96 个模拟环境中，保留经验时平均需要缺口为 0.360，去掉记忆后为 0.631。快慢动力与单速动力在主场景下产生了相同的动作序列。动力反转仍是待检验的预测。

使用 Python 3.12 标准库，在仓库根目录运行。

```sh
python3 -B -S downloads/IDDCD-3.0-alpha.131.zip agent --steps 512 --mode anticipate
python3 -B -S downloads/IDDCD-3.0-alpha.131.zip --check
```

## IDDCD 3.0 Alpha 50 · 当前证据和历史经验如何共同影响选择？

**[Alpha 50 独立复现脚本](downloads/IDDCD-3.0-alpha.50.cjs)** · [Alpha 5 运行核心](IDDCD-3.0-alpha5/) · [Alpha 4 运行核心](IDDCD-3.0-alpha4/)

本分支保留 Alpha 4 和 Alpha 5 的源代码、实验记录与下载包。Alpha 6–50 的探索在内存中进行，没有逐版保存完整工程。Alpha 50 的单文件脚本根据留存的算法、参数和随机种子恢复，覆盖下列简化实验。此前与早期核心联动的 48 个留出情景和全套跨版本回归实验不在脚本复现范围内。

### 运行实验

在仓库根目录使用 Node.js 18.17 或以上版本，无需安装依赖。快速模式用于检查运行环境，完整模式复算两组独立种子。

```sh
node downloads/IDDCD-3.0-alpha.50.cjs --quick
node downloads/IDDCD-3.0-alpha.50.cjs --full
```

每次决策先冻结状态，两条路线读取同一份来源可靠度、情绪与可用资源。系统分别估计当前证据和历史经验预测的成功概率，再用过去预测表现决定权重。只有已选路线的结果会在行动后更新状态。报告条件单独改变读数。

### 复算结果

下表为第一组种子下的路线成功率。每个环境运行 4,096 条配对轨迹，每条轨迹有 96 次选择。固定组使用初始来源可靠度，精简组更新来源可靠度，修订组还引入历史成功率。各组共享相同的环境样本。

| 环境 | 固定组 | 精简组 | 修订组 |
| --- | ---: | ---: | ---: |
| 第一条线索的可靠度反转后恢复 | 58.73% | 65.11% | 64.79% |
| 线索可靠度稳定 | 69.45% | 69.11% | 69.01% |
| 路线基础成功率改变 | 78.04% | 77.57% | 77.72% |
| 纯噪声 | 49.99% | 50.07% | 49.99% |

固定组在稳定环境下略占优势。反转环境中，精简组略高于修订组。当前结果不足以支持用更复杂的模型替换默认策略。脚本中的配对区间按轨迹计算，只反映模拟抽样误差。

在另一项实验中，注意容量限制为两条消息。等到判断时才去重，重复转述会挤掉独立消息，成功率为 65.14%。先识别来源再分配注意，成功率恢复至 68.09%，与无重复消息组一致。这个结果依赖模型能辨认原始来源的假设。

完整模式还检查更新顺序、重复回执、资源不足、报告偏差及 262,144 步长程运行。所有数据均为合成数据，不能用于个人心理评估。

## IDDCD 3.0 Alpha 5 · 经验能改善换组时机吗？

Alpha 5 让两组主体按相同规则停止和复核，一组按经验调整换组权重，另一组固定为 0.5。每题还可从同一份历史重放，观察权重对当题的影响。新增实验比较 2、4、6 层依赖链与每组 3、4、5 个构件的组合。

**[源码与使用说明](IDDCD-3.0-alpha5/)** · **[完整工程](downloads/IDDCD-3.0-alpha.5.zip)** · [离线交互报告](downloads/IDDCD-3.0-alpha.5.html) · [单文件版](downloads/IDDCD-3.0-alpha.5.cjs) · [研究结果与反例](IDDCD-3.0-alpha5/RESEARCH.md)

新种子复核中，混合任务预算 50 时，学习组通过 902 / 1,024 项，固定组通过 874 项。四层链预算 34 时，学习组通过 338 / 1,024 项，固定组通过 365 项。两类条件下的差异方向相反，当前保留原有默认策略。

报告可离线打开。源码和单文件使用 Node.js 18.17 或更高版本，无第三方依赖。解压后可运行以下命令。

~~~sh
cd IDDCD-3.0-alpha5
node examples/weight.cjs
node --test
node research/weight.cjs --quick
~~~

去掉 `--quick` 可运行完整主实验，`node research/recheck.cjs` 可复现新种子的双向单题重放。模拟结果不能直接用于判断个人心理状态。

## IDDCD 3.0 Alpha 4 · 什么时候该换组？

一次只能取出四个已学构件，连续失败后，主体还要在当前组尝试多久？Alpha 4 让主体根据剩余候选和可用预算决定换组时机。它会为复核留出一次机会，分别记录查尽一组和成功确认的经验。

**[源码与运行说明](IDDCD-3.0-alpha4/)** · **[完整工程](downloads/IDDCD-3.0-alpha.4.zip)** · [离线交互报告](downloads/IDDCD-3.0-alpha.4.html) · [单文件版](downloads/IDDCD-3.0-alpha.4.cjs) · [实验结果与反例](IDDCD-3.0-alpha4/RESEARCH.md)

混合任务中，每题预算 50、换组费 2 时，按预算换组通过 440 / 512 项，固定 25 次通过 453 项。预算降为 34 后，两类任务出现相反结果。独立复核中，链式任务上固定 15 次通过 414 / 1,024 项，按预算换组通过 401 项。尚无证据表明学习换组时机能稳定超过简单轮换。

离线报告下载后可直接用浏览器打开。源码和单文件使用 Node.js 18.17 或更高版本，无第三方依赖。解压完整工程后运行以下命令。

~~~sh
cd IDDCD-3.0-alpha4
node examples/budget.cjs
node --test
node research/budget.cjs --quick
~~~

也可直接执行 `node IDDCD-3.0-alpha.4.cjs`。去掉 --quick 可复现主实验，运行 `node research/scarcity.cjs` 可复核低预算结果。实验为合成任务，不能据此判断个人心理状态。

## IDDCD 3.0 Alpha 3 · 经验如何改变下一次检索

面对新任务，主体该先调用早期学会的组合，还是最近形成的组合？Alpha 3 让不同需要共享操作目录，分别积累检索经验，并根据预测误差调整后续选择。

**[源码与使用说明](IDDCD-3.0-alpha3/)** · **[下载完整工程](https://github.com/pinkword2002/iddcd/raw/refs/heads/main/downloads/IDDCD-3.0-alpha.3.zip?download=1)** · [下载单文件版](https://github.com/pinkword2002/iddcd/raw/refs/heads/main/downloads/IDDCD-3.0-alpha.3.cjs?download=1) · [实验记录与反例](IDDCD-3.0-alpha3/RESEARCH.md) · [版本变化](IDDCD-3.0-alpha3/PROVENANCE.md)

在 32 条模拟轨迹的 512 项混合任务中，自适应策略通过 437 项，固定从早期组合开始轮换通过 458 项。学习检索顺序的机制可以运行，本轮实验尚未显示它能稳定超过简单轮换。研究使用合成数据，结果不能直接推断人的心理状态。

使用 Node.js 18.17 或更高版本，无需安装第三方依赖。在仓库根目录或完整工程的解压目录中运行以下命令。

```sh
cd IDDCD-3.0-alpha3
node examples/organization.cjs
node --test
node research/organization.cjs --quick
```

也可直接运行 `node IDDCD-3.0-alpha.3.cjs`。去掉 `--quick` 可运行完整主实验。另见 [Alpha 2 组合形成和连续学习实验](IDDCD-3.0-alpha3/RESEARCH-ALPHA2.md)。

## IDDCD 3.0 Alpha 1 · 统一动态运行核心

主体在一条路径上得到的反馈，能否改变它下一次在岔路口的选择？3.0 把需要、行为动力、心理资源、路径学习和规划接入同一套事件循环。演示还展示了两步运算怎样形成可直接调用的组合规则。

**[查看源码与使用说明](IDDCD-3.0/)** · **[下载完整工程](https://github.com/pinkword2002/iddcd/raw/refs/heads/main/downloads/IDDCD-3.0-alpha.1.zip?download=1)** · [下载独立运行文件](https://github.com/pinkword2002/iddcd/raw/refs/heads/main/downloads/IDDCD-3.0.cjs?download=1) · [实验结果与反例](IDDCD-3.0/RESEARCH.md) · [实现范围](IDDCD-3.0/PROVENANCE.md)

使用 Node.js 18.17 或更高版本，无需安装第三方依赖。在仓库根目录或完整工程的解压目录中运行以下命令。

```sh
cd IDDCD-3.0
node examples/demo.cjs
node --test
```

也可以直接运行 `node IDDCD-3.0.cjs`。本版是单主体研究原型，实验使用人工环境，组合学习受预设操作和规则限制。

## IDDCD 2.0 Alpha 3 · 行为动力实验室

学生得到老师的认可后，为什么还会继续探索一道数学题？IDDCD 把这个问题拆成三个可以分别观察的过程。需要的缺失与激活决定是否产生新动力，已有动力可以持续一段时间，当前心理结构影响它指向哪项活动。程序再根据可用资源和启动条件决定个体是否行动。

**[下载离线实验页](https://github.com/pinkword2002/iddcd/raw/refs/heads/main/IDDCD-2.0-alpha3/IDDCD-2.0-alpha3.html?download=1)** · **[下载完整源码与数据包](https://github.com/pinkword2002/iddcd/raw/refs/heads/main/downloads/IDDCD-2.0-alpha3.zip?download=1)** · [查看代码](IDDCD-2.0-alpha3/) · [阅读版本说明](IDDCD-2.0-alpha3/README.md)

下载 HTML 文件后，用浏览器打开即可离线操作。页面包含动力转向、个体循环和批量检验三个实验。

[![在满足后的第二步，单状态模型的动力为 0.450，快慢双状态模型为 0.468。启动阈值为 0.46 时，两者的行动不同。](docs/images/iddcd-2.0-alpha3.png)](IDDCD-2.0-alpha3/README.md)

### 一分钟实验

保持默认条件，将启动阈值从 **0.46** 调到 **0.44**。两条动力曲线保持原样，但两种模型此时都会启动探索。再把对照模型切换成“等速双状态”，观察两个内部状态如何产生与单状态相同的总量轨迹。

这个例子说明，在给定的计算规则下，相同的行动可能来自不同的内部过程。默认阈值特意选在两条预测之间，以便观察差异。

### 研究范围与复现

| 研究问题 | 实验方法 |
| --- | --- |
| 原来的需要得到满足后，动力还能否转向新活动？ | 停止输入，分别接入新联系、断开联系和清除剩余动力 |
| 不同来源的动力能否相互替代？ | 保持输入总量相同，比较 45 种来源组合，并加入限制用途的对照 |
| 动力能否独立积累，调用时是否发生消耗？ | 比较单次与连续输入，单独开关调用成本 |
| 只观察行为，能否推断动力强度？ | 固定同一段历史，对四种动力公式逐步复放，再改变行动门槛 |

Alpha 3 使用人工环境和模拟数据。实验中的新联系由条件设定，尚未验证个体能自主形成这些联系。模拟结果不能直接推断真实个体的心理状态，也不能用于临床判断。

[理论假设与实现边界](IDDCD-2.0-alpha3/docs/STAGE3.md) · [数学模型](IDDCD-2.0-alpha3/docs/MODEL.md) · [实验设计](IDDCD-2.0-alpha3/docs/PLAN.md) · [实验结果与反例](IDDCD-2.0-alpha3/docs/RESULTS.md) · [验证记录](IDDCD-2.0-alpha3/VERIFICATION.txt)

在仓库根目录或下载包的解压目录中运行以下命令。核心模拟使用 Node.js 20 或更高版本，完整复跑另需 Python 3.10 或更高版本。

```sh
cd IDDCD-2.0-alpha3
node run.js probe mixed 1 redirect
node --test tests/*.test.js
python3 reproduce.py
```

## 早期版本的数学模型

**[阅读数学模型与设计原理](docs/mathematical-models.zh-CN.md)**

从需要激活、压抑和记忆的计算开始，查看意识、三我状态、自我实现与自我超越的建模思路。文中标明了各公式的实现范围，并提供[可复算的双目标示例](docs/mathematical-models.zh-CN.md#check)。

## 研究版本

| 版本 | 研究内容 | 复现入口 |
| --- | --- | --- |
| [IDDCD 1.0](IDDCD-1.0/README.md) | M1 和 P01–P19，反馈、选择、练习与迁移 | 在该目录运行 `python3 reproduce.py --check` |
| [IDDCD 1.1 B](IDDCD-1.1-B/README.md) | 需要激活、跨目标反馈、共享存量与历史记忆的对照 | 在该目录运行 `python3 run.py` |
| [IDDCD 1.2](IDDCD-1.2/README.md) | 自愿启动、主动学习、迁移与人类活动选择预测，含 1.1 D 对照 | 在该目录运行 `python3 run.py` 和 `python3 run.py test` |
| [IDDCD 2.0 Alpha 3](IDDCD-2.0-alpha3/README.md) | 动力持续、方向变化、资源分配与行动门槛 | 在该目录运行 `node run.js probe` 或 `python3 reproduce.py` |
| [IDDCD 3.0 Alpha 1](IDDCD-3.0/README.md) | 统一事件循环、路径学习与规划、协调结构形成 | 在该目录运行 `node --test` 和 `node research/run.cjs` |
| [IDDCD 3.0 Alpha 3](IDDCD-3.0-alpha3/README.md) | 逐需要的检索经验、预测误差调节与多策略对照 | 在该目录运行 `node --test` 和 `node research/organization.cjs` |
| [IDDCD 3.0 Alpha 4](IDDCD-3.0-alpha4/README.md) | 预算约束下的换组时机、查尽记录和链式任务 | 在该目录运行 `node --test` 和 `node research/budget.cjs` |
| [IDDCD 3.0 Alpha 5](IDDCD-3.0-alpha5/README.md) | 换组权重、单题重放与不同容量下的多层依赖 | 在该目录运行 `node --test` 和 `node research/weight.cjs` |

各版本的环境和安装方式见对应说明。也可以下载 [1.1 B 离线交互页](IDDCD-1.1-B/IDDCD-1.1-B.html)，在浏览器中改变激活与接受程度，观察下一轮的状态。

## IDDCD 1.2 研究候选版

先读[模型说明](IDDCD-1.2/docs/MODEL.md)和[实验结果](IDDCD-1.2/docs/RESEARCH.md)。下载[交互报告](IDDCD-1.2/IDDCD-1.2.html)或[自愿启动实验](IDDCD-1.2/pilot/IDDCD-Start.html)后，可以用浏览器离线打开。

1.2 将机制模拟与[公开人类活动选择数据](https://doi.org/10.1038/s41467-021-26196-w)的再分析分开报告。人类数据用于检验下一项活动的预测，尚不足以判断自主发展动力或主观体验。卡片实验目前只完成合成数据测试。
