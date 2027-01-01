# IDDCD 3.0 Alpha 226 · 旧经验的恢复与竞争规则内化

**[简短研究记录](src/Alpha-226-notes.md)** · [三层结构图](src/model226.md) · [数学模型](src/policy226.md) · [对照结果](src/comparison226.md) · [接续 Alpha 227](src/handoff227.md)

[模型源码 ZIP](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha226/downloads/IDDCD-3.0-Alpha-226-model.zip?download=1) · [单文件程序](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha226/downloads/IDDCD-3.0-Alpha-226.pyz?download=1) · [离线交互回放](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha226/downloads/IDDCD-3.0-Alpha-226-replay.html?download=1) · [Alpha 227 交接包](https://github.com/pinkword2002/iddcd/raw/refs/heads/research/iddcd-3.0-alpha226/downloads/IDDCD-3.0-Alpha-227-handoff.zip?download=1)

一个补给站恢复了原来的用途，其他站点也恢复了吗？把旧经验重新交给规划系统，个体的需要能否更快得到满足？本版分别检验恢复证据、规则学习、接管决策与实际行为后果。研究继承 [Alpha 225](src/Alpha-225-notes.md)，保留[六项核心设计](src/definitions/IDDCD-core-designs.md)与[六元交互理论](src/definitions/IDDCD-six-way-interaction.md)。

## 先运行一个个体

在本目录使用 Linux 和 CPython 3.12。原生示例只依赖标准库。下载单文件版后也可以直接运行 `python3 -BES IDDCD-3.0-Alpha-226.pyz example --compare`。

~~~sh
python3 -BES src/iddcd226.py example --compare
~~~

[个体](src/mind226.py)在示范期间学习时间规则。示范撤去后，它依据实际反馈决定是否继续使用。可分别查看[时长与恢复证据](src/recovery226.py)、[规则归纳](src/induce226.py)、[决策权限](src/rights226.py)和[运行内核](src/kernel226.py)。示例使用研究候选 `adaptive226`，常规命令 `demo`、`run` 和外部接入 `Live226` 默认保持 `shadow`。详见[使用说明](src/model-guide226.md)。

## 主要证据

8 组试验覆盖 1,152 个不同的合成世界。下表只列[主试验](src/plan226.md)中的两组。指标是撤源后任一需要缺口达到 0.75 的时间占比，越低越好。

| 情境 | Alpha 225 | Alpha 226 | 直接定时 | 惯常用途规则 |
|---|---:|---:|---:|---:|
| 复杂环境，192 个世界 | 17.187% | 16.282% | 16.162% | 15.759% |
| 长程，64 个世界 | 16.692% | 15.919% | 15.930% | 15.366% |

- [时长与恢复](src/duration226_plan.md)平均预测误差优于固定先验，仍低估长期变化。[可辨识性反例](src/theory226.md)显示，个人回执完全相同时，两种环境中的正确选择可能不同。
- [规则接管试验](src/bridge226_plan.md)中，将学得的规则连同时钟接入相同接口，128 个世界的轨迹都与定时器一致。但在[独立竞争](src/rival226.md)中，226 的严重时间占比为 9.389%，高于 225 的 8.655%。另见[反向审查](src/audit226.md)。
- [反复冲击的风险复核](src/pulse226.json)发现一项临界结果。需要缺口触顶率增量的区间上界从原登记重抽的 0.4982 个百分点变为精确计算的 0.5047 个百分点，无法排除超出 0.5 个百分点容差的风险。
- [同刻预报的顺序勘误](src/order226.md)保留了全部原始记录。单独复核时长时使用 `python3 -BES src/duration_order226.py`。

试验使用本地简化世界模型与合成回执。未调用云端大模型，结果不能直接推断人的心理规律或 AGI 能力。

## 复核与交接

本分支提供精简交接版。包含模型、试验脚本、预案、结果汇总、独立审查和回放。大规模原始轨迹保存在单独的完整研究包中。这里可以运行个体、查看回放、检查核心和复核预案。要逐步重算已封存的全部行动，请使用完整研究包和[复核指引](src/README226.md)。

在本目录执行以下命令。准备脚本从仓库的 `../downloads` 读取交接包，只补齐 `src` 中的三份小型数据。遇到内容不同的文件会保留原件。

~~~sh
python3 -BES prepare226.py
python3 -BES src/verify226.py --core
~~~

如果单独下载交接包，解压后即可进入包内的 `src` 目录运行 `python3 -BES verify226.py --core`。后续工作先读[交接说明](src/handoff227.md)和[需要保留的定义](src/definitions/IDDCD-core-designs.md)。Alpha 227 仍是建议的下一阶段。

要验证四份下载文件，可在仓库根目录执行 `cd downloads && sha256sum -c IDDCD-3.0-Alpha-226.sha256`。见[下载校验清单](../downloads/IDDCD-3.0-Alpha-226.sha256)。单独留存的完整研究包 `IDDCD-3.0-Alpha-226-research.zip` 的 SHA-256 为 `0edc0f5f4fc2f1bca999908d0a90c9e6d5c6430812dd07cf485e0c27b7139ffe`。
