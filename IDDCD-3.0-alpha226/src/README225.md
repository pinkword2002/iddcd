# IDDCD 3.0 Alpha 225

[简短研究记录](Alpha-225-notes.md) · [模型结构](model225.md) · [运行方法](model-guide225.md) · [对照数值](comparison225.md) · [交接下一阶段](handoff226.md)

本版在 Alpha 224 的 `b91a15b` 上独立开发。源目录中的 `README.md` 等历史资料保留为复核输入。Linux 与 CPython 3.12 下的原生运行和统计只依赖标准库。研究包与交接包内均先进入 `src`。

## 快速开始

~~~sh
python3 -BES verify225.py --core
python3 -BES iddcd225.py example
python3 -BES play225.py --out episode225.html
~~~

这三条命令在完整包与交接精简包均可执行。`--core` 检查旧版基线、原始定义、225 核心、十份研究约定和演示日历。回放页从预测轨迹重建，断网可用。源码模型包另有独立入口与使用说明。

## 研究与证据

| 研究 | 问题 | 入口和复核 |
|---|---|---|
| 理论 | 如何出现短长反转、正交互但联合亏损、低误差却损失上升 | [精确反例](theory225.md) · [有理数计算](theory225.py) |
| 同史干预 | 暂停新票和解冻旧记录能否分离 | [预案](factor225_plan.md) · [试验](factor225.py) · [独立重建](factor_verify225.py) · [补充诊断](factor_path225.md) |
| 整机 | 从示范撤去到长期运行的收益与风险 | [预案](plan225.md) · [动态规则](policy225.md) · [主试验](bench225.py) · [统计](stats225.py) · [恢复口径](recovery225_plan.md) · [物理复核](check225.py) |
| 预测 | 长期预测是否优于恒零，改变授权能否改善行动 | [预案](forecast225_plan.md) · [同史分支](forecast225.py) · [计分](forecast_stats225.py) · [独立核算](forecast_cross225.py) |
| 追加复验 | 单候选后续抽签的影响，长短期同向才调整有无帮助 | [追加预案](future225_plan.md) · [干预](future225.py) · [统计](future_stats225.py) |
| 继承 | 同一组表达式加关联有无收益，接收者能否提前报警 | [预案](transfer225_plan.md) · [接收者](transfer225.py) · [计分](transfer_stats225.py) |
| 反向审查 | 旧记录早已恢复时，隔离会不会有害 | [预案](audit225_plan.md) · [试验](audit225.py) · [反向审查](audit225.md) |
| 追加放行检验 | 亲验同站用途 A→B→A 后，有无提前解除隔离的根据 | [线索定位](signal225.py) · [追加预案](reopen225_plan.md) · [试验](reopen225.py) · [复算](reopen_stats225.py) |
| 竞争策略 | 完全或部分恢复时，简单定时与局部判断能否替代 | [预案](rival225_plan.md) · [独立策略](rival225.py) · [压力试验](rival225.md) |

整机与继承的[交叉验算器](cross225.py)只用标准库从原始行动记录重新计分。[追加试验复算](supplement_check225.py)从两份原始档案重算 30 项差值和区间。抽签分支的计分用有理数，回归放行的重放沿用独立反向审查的环境日历和物理规则。[独立重记](observer225.py)重跑个体，单独计算事前历史、信用、风险与执行许可，使用主体已经提取的候选及特征。独立验证的范围因而有限。主要研究以整个世界或供体配对为单位，不能把时间步或同史分支当成独立样本。

### 许可概率为何会改写后续行动

[事后路径诊断](feedback225.py)从首批预测档案中穷举两种策略本次抽到相同许可组合、随后命令不同的记录。在独立副本中，仅把第一次行动后留给结算的授权概率换成另一策略的概率。保留实际抽签、状态、后续随机数与真实行动回执。人工改写的记录只用于定位程序中的因果路径，不得充当有效策略估计或交给在线主体训练。

[逐例记录](feedback225.json)的 at 是授权前已完成的总步数。first_action 等位置从分支第一步起按 1 计数。same_observations 指压缩日志内的命令、计费、行动与回执标记、规划屏蔽逐步相同。same_later_ballots 指后续投票的时点、候选、概率和许可结果相同。仍应按全部合格世界报告净效应。

## 在完整研究包内复核

| 命令参数 | 检查内容 |
|---|---|
| `python3 -BES verify225.py --quick` | 归档摘要、样本量、比较族、决策记录、理论计算与表格 |
| `python3 -BES verify225.py --tests` | 225 的单元测试及旧版回归 |
| `python3 -BES verify225.py --sample` | 不共享前缀重跑 70 条整机轨迹，另复跑其他试验首批世界及五处中断 |
| `python3 -BES verify225.py --stats` | 从档案重新计算统计量、配对区间和独立对照 |
| `python3 -BES verify225.py --physical --workers 2` | 物理与资源重放，并重建全部预测世界、详细整机样本和接收者观察期的评分 |
| `python3 -BES verify225.py --all --workers 2` | 依次运行上述各项，耗时较长 |

原始记录采用 Gzip 压缩的逐行 JSON。每步保存动作、资源计量、信息获取标记、缺口是否严重、实际补给和站点屏蔽。验证器用另一份环境日历逐项比对。内部计量单位与实测 CPU 时间分开报告。[计时脚本](cost225.py)在开发世界交错安排顺序，测量决定与接收回执的进程时间。重测可用 `python3 -BES cost225.py --run --out .runtime/new-cost.json`，时间受设备和系统负载影响。

## 重新生成轨迹

使用新解压的工作副本，与保留档案分开。运行器校验预案与源文件摘要，`.runtime` 中的分片可供同一试验续算。完整试验使用不同的随机流。先生成整机档案才有正式供体。下面的命令保留原始算法和预案。独立审查器若已发现其完整档案，会直接复核。在另一个空白工作副本中，审查器也可从分片开始。

~~~sh
python3 -BES factor225.py run --workers 3
python3 -BES factor_path225.py --write
python3 -BES bench225.py run --workers 3
python3 -BES forecast225.py run --workers 2
python3 -BES future225.py run --workers 2
python3 -BES transfer225.py run --workers 2
python3 -BES rival225_study.py controls
python3 -BES rival225_study.py run
python3 -BES audit225.py --run
python3 -BES audit225_path.py --write
python3 -BES signal225.py --write
python3 -BES reopen225.py run --workers 2
python3 -BES verify225.py --stats
~~~

重算摘要依次运行 `stats225.py`、`check225.py`、`forecast_stats225.py`、`forecast_cross225.py`、`feedback225.py`、`future_stats225.py`、`transfer_stats225.py`、`reopen_stats225.py`、`supplement_check225.py`，各加 `--write`。另用 `check225.py --sample --write` 和 `observer225.py` 的 `detailed`、`forecast`、`receivers` 子命令加 `--write` 生成回放记录。原始核验记录会与输出做精确比较，勿将修改后的研究输出覆盖旧版后沿用其结论。

## 运行中断与可选组件

[中断脚本](recovery225.py)在 12、48、192 步结算并存时检查五种中断。主研究使用本地原生版本。额外用 [SDK 脚本](sdk225.py) 对比 LangGraph 调度、Mem0 本地检索、Letta Code 记忆视图。使用了 [Python 版本清单](sdk/lock-py312.txt) 与 [Node 锁定文件](sdk/package-lock.json)。默认 `python3 -BES sdk225.py` 只核验已存结果。

要重新运行可选接口测试，在隔离环境中按版本清单配置 Python 3.12 与 Node 24，把 Letta Code 依锁定文件安装至 `.runtime/node_modules` 后执行 `python3 -B sdk225.py --run --output .runtime/new-sdk.json`。接口测试关闭语言推理与遥测，使用本地确定性特征。未启用 spaCy 词形处理与 fastembed 关键词通道。完整研究无需安装这些可选依赖。

## 发布包

[打包脚本](build225.py)提供 `app`、`model`、`research`、`handoff` 四种目标。用 `python3 -BES build225.py all --out .runtime/dist225` 在本地生成。程序独立重试导入和导出，模型包解压后还在移除教师模块的副本上试运行。研究包内的 `SHA256SUMS225` 索引全部随包文件，`indexes225.sha256` 标记本阶段研究输入及证据。精简包保留 220、221 核心校验所需的三份数据、223 权限和 224 反事实轨迹，以及 225 的首批预测轨迹。研究包保存其余原始轨迹。
