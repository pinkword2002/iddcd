# IDDCD · 内在驱动的动态认知发展模型

Intrinsic-Driven Dynamic Cognitive Development Model

个体追求什么，怎样理解反馈，过去的经历又如何改变下一次选择？本仓库用可复现的模拟实验研究需要、情绪、行动与能力发展之间的关系。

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
