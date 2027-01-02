# IDDCD 3.0 Alpha 227 · 使用和复核

先读[简短记录](Alpha-227-notes.md)或[按问题查看对照](comparison227.md)。[模型主体](mind227.py)在 Individual227，[入口](iddcd227.py)在同名脚本。这里是模拟研究版。进入下一轮请读[交接书](handoff228.md)。

## 先跑一个例子

Linux 与 CPython 3.12。研究包和交接包先进入 src。下面的原生运行只使用标准库，不需要账号、外部密钥或联网。小型模型包请使用[模型说明](model-guide227.md)。单文件程序可直接执行 `python3 -BES IDDCD-3.0-Alpha-227.pyz example --compare`。

~~~sh
python3 -BES verify227.py --core
python3 -BES iddcd227.py example --compare
python3 -BES replay227.py --dest .
~~~

第三条生成 IDDCD-3.0-Alpha-227-replay.html。打开后选第 1,057 步，保持 5 号站用途不变，只改变后来一次供给，即可比较 12、48、192 步的路径。数据来自一个开发世界。它展示了两种可能的后果，不能估计总体出现频率。页面不访问外部资源。

## 复跑一个指定的正式世界

精简交接包也保留[逐轨迹校验值](fingerprints227.json)。下面的[独立启动脚本](case227.py)从出生运行本人控制器与所选对照，分别核对示范期、后续每条命令、费用及归档字段。每次只运行指定的策略，不需要把整项研究重做一遍。

~~~sh
python3 -BES case227.py --seed 32710000 --scene pair --vs adaptive226
python3 -BES case227.py --seed 32710000 --scene relay --vs anchor --json
python3 -BES case227.py --seed 32713000 --vs witness
python3 -BES case227.py --seed 32711000 --vs adaptive225
~~~

可改为[主试验清单](plan227.md)内的其他世界、情境和策略。主组默认 pair，长程和反复冲击自动选对应的情境。只运行一个世界不能复原世界间区间。日常命令 demo、run 和接口 Live227 默认 shadow。直接使用 Individual227、Kernel227 及 example 默认选择 adaptive227。调用预测接口时建议用 [read227.py](read227.py)，避免可丢弃的计算缓存改变快照字节。

## 提出的问题和证据来源

从 [226 交接](handoff227.md)出发，保留[原六项定义](definitions/IDDCD-core-designs.md)及[六元交互](definitions/IDDCD-six-way-interaction.md)。[三层模型图](model227.md)按功能归属说明核心。[数学规则](policy227.md)记录权限、学习和边界。理论部分包括[有限反例及识别范围](theory227.md)和[在 227 上重现的反例](contrast227.md)。

| 试验 | 新世界数 | 主要问题 | 数据与复核 |
|---|---:|---|---|
| [整机试验](plan227.md) | 656 | 19 种主组策略、长程、反复冲击和保护条件 | [估计](stats227.json) · [回放](check227.json) · [独立数值核对](cross227.md) |
| [同史许可](fork_plan227.md) | 256 | 一次许可和一笔后续学习分别改变什么 | [干预结果与读回说明](fork227.md) · [兼容入口](fork_io227.py) |
| [同史示范](school_plan227.md) | 160 | 八种不同的示范条件如何改变规则 | [结果与误差界](school227.md) · [独立归纳核查](school_proof227.py) |
| [预报校准](calibration227_plan.md) | 192 | 首次恢复、连续正确与个人复验可否相互替代 | [校准](calibration227.md) · [去歧义入口](calibration227_view.py) |
| [独立竞争](rival227_plan.md) | 160 | 同对、第三用途和压力改变时，直接机制能否胜过完整模型 | [竞争分析](rival227.md) · [重算器](rival227_cross.py) |
| [反向审查](audit227_plan.md) | 120 | 相同历史下，恢复、复发与不恢复是否推翻结论 | [审查](audit227.md) · [独立计算](audit227_cross.py) |

合计 1,544 个互不重叠的合成世界编号。每组单独分析。各对照模型在各自的后续经历中学习。同一世界多条轨迹之间可以共享前史，按世界聚类。所有试验均由项目内并行研究分支完成，独立性限于代码、审查分工或样本，不构成外部机构复现。本地封存用于复核时间顺序和代码摘要，没有外部预注册。

- [同史双未来的损失界限](regret227.md)在反向审查完成后用既有轨迹推导，区分按窗口做出更好选择的空间和预知后续分支的价值。它没有改变升级判据。
- [同史许可的原回放器](fork_check227.py)在读回 JSON 后按字符串重新排序数字键，会报告误差。请用 [fork_io227.py](fork_io227.py) 复算。它另行检查原文件字节与全部字段。
- [单路估值](value_plan227.md)在获取主要收益统计之前锁定，复用整机试验与同史分支。结果见 [value227.json](value227.json)。
- [紧迫放行](urgent227_plan.md)由独立预报校准中的异常比例引出。校准组属于事后核对。先看[校准组逐次禁止](urgent227.md)。主组和长程组在各自轨迹生成前登记补充观察。不增加独立世界数，不改变升级门槛。
- [校准原表](calibration227.json)的描述性 missing 混合了用途对未知和未复验。二者有交集，分析请用 calibration227_view.read()。原始数据与封存程序不变，20 项预定比较独立于该混合字段。
- [对照数字表](contrasts227.csv)中的比例未乘 100，normalizer 是每个世界加总后使用的单位分母。严格判据检查上界小于零，保护条件检查上界不大于容差。未通过保护和已超容差分别读取 passed 与 excess。各比较族和正负号说明见[表格正文](comparison227.md)。

## 完整研究包如何复核

~~~sh
python3 -BES verify227.py --quick
python3 -BES verify227.py --tests
python3 -BES verify227.py --restart
python3 -BES verify227.py --sample
python3 -BES verify227.py --physical --workers 2
python3 -BES verify227.py --stats
~~~

- core 核对历代必要依赖、原始定义、十份设计和计算摘要、理论反例、开发回放、核心接口和当前包的文件清单。quick 另核对完整归档、样本量、统计分组、升级判据、说明链接和自动生成的对照表。
- tests 运行 227 与沿用的回归测试。restart 重做中断恢复、撤除教师代码、通路及反例。sample 从初始状态重做指定样本。physical 从命令重放物理过程，并将结果与归档逐项核对。stats 重算配对区间与分派记录。全部重跑可能耗时数小时，先用单例或快速核对就能定位多数问题。
- 独立检查校准分档可用 `python3 -BES calibration227_view.py --check`。检查所有整机校验值可用 `python3 -BES case227.py --index`。补充数值核对见[计算细节](cross227.md)。可选页面测试 [test_player227.py](test_player227.py) 使用 Playwright 和 Chromium，不在原生依赖范围内。

### 重新生成原始数据

请在复制出的研究包内运行，保留最初下载的原件。各脚本在本地 .runtime 保存中间进度。若要完全从零运行，请在新副本中先移出下表对应的已有压缩数据和同名结果。所有锁保持原样。动作重算是耗时最长的环节。可将 workers 按本机核心数调整。

| 压缩数据 | 生成命令 |
|---|---|
| trials227.jsonl.gz | `python3 -BES bench227.py run --workers 4` 后执行 `python3 -BES bench227.py assemble` |
| twins227.jsonl.gz | `python3 -BES fork227.py run --workers 2` |
| school227.jsonl.gz | `python3 -BES school227.py run --workers 2` |
| calibration227.jsonl.gz | `python3 -BES calibration227.py run --workers 2` |
| rival227.jsonl.gz | `python3 -BES rival227_study.py run` |
| audit227.jsonl.gz | `python3 -BES audit227.py --run` |

请按下列依赖顺序重算。首次生成整机校验索引时，轨迹摘要已经写出，但同时运行的统计尚未结束，最终目录核对因找不到 stats227.json 中止。统计就绪后重跑，1,456 个情境全部通过，索引摘要保持不变。

~~~sh
python3 -BES stats227.py --write
python3 -BES check227.py --workers 2 --write
python3 -BES check227.py --sample --write
python3 -BES fork_io227.py --sample --write
python3 -BES school227.py check --sample --write
python3 -BES teacher_bound227.py --write
python3 -BES calibration227_stats.py --write
python3 -BES value227.py check --write
python3 -BES rival227_trace.py run
python3 -BES audit227_cross.py --write
python3 -BES regret227.py --write
python3 -BES cross227.py --write
python3 -BES fee227.py --write
python3 -BES urgent227.py run calibration
python3 -BES urgent227.py run trials
python3 -BES case227.py --index --write
python3 -BES table227.py --write
~~~

完整归档中的 SHA256SUMS227 及 [增量索引](indexes227.sha256) 用于对照重算前后的文件。精简交接包另有自己的文件清单，保留脚本、结果、逐轨迹摘要和必要的历史证据，不含六组大型原始轨迹。重建发行包可从完整研究包运行 `python3 -BES build227.py all --out ../rebuild`。HTML 由 replay227.py 单独生成。

## 开发过程与兼容边界

[开发期分叉](pilot227.py)可以用 development227 下的旧候选独立重演。第一次八世界探索结果见 [dev227_initial.json](dev227_initial.json)，没有保存该临时候选的完整独立快照，只作开发记录。后八个世界用冻结内核，[复跑脚本](dev227.py)的参数是 `12 --n 8 --workers 1`。开发组、计时组、演示和重复回放均不计入新世界数。

[中断恢复](journal227.json)覆盖 12 次中断与 5 个时点类型。[撤源验证](detach227.json)在另一个进程中移除教师和环境脚本，核对 1,216 次后续决定和最终状态。[六元检查](flow227.json)验证可访问字段、残留影响及三组双向通路。[固定路线的费用核对](fee227.md)分离计算令牌直接引起的生理消耗。主机 CPU 开销详见[配对计时](cost227.json)，它与环境内的计费量单位不同，计时不具逐字节可复现性。

[可选本地兼容性检查](sdk227.json)单独测试 LangGraph、Mem0 和 Letta Code。每种配置 1,288 步，3,864 次调度访问，41 次上下文操作，仅 1 次实际记忆查询。滚动配置另有两次分区轮换。按 [Python 依赖锁](sdk/lock-py312.txt)和 [Node 依赖锁](sdk/package-lock.json)准备隔离环境与 .runtime/node_modules，用 Node 24 与该环境的 Python 执行 `python3 -B sdk227.py --run --output .runtime/new-sdk227.json`。使用本地确定性特征，未启用 spaCy 和 fastembed 关键词搜索。该检查不说明记忆检索效果或大模型能力。正式试验采用原生内核，没有接入在线大模型、外部世界模型或检索服务。
