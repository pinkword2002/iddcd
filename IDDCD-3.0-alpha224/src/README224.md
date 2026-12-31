# IDDCD 3.0 Alpha 224

[简短研究记录](Alpha-224-notes.md) · [完整对照表](comparison224.md) · [结构图](model224.md) · [数学模型](policy224.md) · [模型使用](model-guide224.md) · [追加检验](decisions224.md)

本目录在 Alpha 223 的 `2f27c7b` 上增补。原有 `README.md` 和历史文件作为复现输入保留。研究压缩包内请进入 `experiment`。模型入口是 [iddcd224.py](iddcd224.py)，主体实现从 [mind224.py](mind224.py) 的 `Individual224` 开始。原生运行和结果复算使用 Linux、CPython 3.12 与标准库。本次测试版本为 3.12.14。

## 快速检查

~~~sh
python3 -B iddcd224.py example
python3 -B verify224.py --quick
python3 -B play224.py --out episode.html
~~~

第一行只用开发世界。第二行查验历代定义、预案、控制器、文件摘要、数据覆盖和对照表，不重跑控制器。第三行从独立干预数据生成离线回放。打开 `episode.html` 后可切换世界、节点、搭档与追踪时长。每条线都是从真实模拟状态出发的独立分支。初始选例的规则写在页尾。

| 想检查的内容 | 命令 |
|---|---|
| 固定的程序与试验约定 | `python3 -B verify224.py --core` |
| 本版及 222、223 的单元和回归测试 | `python3 -B verify224.py --tests` |
| 重做主试验首个世界的 pair 情境及 20 种策略 | `python3 -B verify224.py --sample` |
| 重算 76 项主试验区间、核对数值及配套统计 | `python3 -B verify224.py --stats` |
| 按动作复算物理、权限、独立干预和补充试验 | `python3 -B verify224.py --physical --workers 3` |
| 合并测试、统计与上述回放 | `python3 -B verify224.py --all --workers 3` |
| 重跑全部 8,648 条主试验控制器轨迹 | `python3 -B check224.py --all --workers 3 --write --out .runtime/all-controller-check.json` |

`--physical` 和 `--all` 中的常规核对会逐步复算整个主试验的物理结算，并重跑各组首个世界的全部情境和策略。最后一行才是主试验全部控制器重跑。它保留新的核对计数，不覆盖原记录。大规模重跑会占用较长 CPU 时间。控制器不读取未来日历或未选路径。

## 主试验与独立检验

| 问题 | 设计和程序 | 证据 |
|---|---|---|
| 更换整机策略后，实际行动是否改善 | [预案](plan224.md) · [执行](bench224.py) · [统计](stats224.py) | [逐轨迹行动](runs224.jsonl.gz) · [统计量](results224.json) · [76 项比较](comparison224.md) |
| 统计和授权能否独立重建 | [物理与信用](check224.py) · [结构网络](ledger224.py) · [整数计数](integer224.py) | [物理核验](physics224.json) · [结构核验](ledger224.json) · [区间核验](integer224.json) |
| 预测更准是否意味着更值得授权 | [数学反例](theory224.md) · [反向审查](audit224.md) · [压力预案](audit224_plan.md) | [原始轨迹](audit224.jsonl.gz) · [反转结果](audit224.json) · [常量对照](audit224_scope.json) · [首处分歧](audit224_trace.json) |
| 撤权后结果是否依赖抽签顺序 | [事件配对预案](audit224_sync_plan.md) · [结论与反例](audit224_sync.md) · [干预](audit224_sync.py) · [复算](audit224_sync_check.py) | [新轨迹](audit224_sync.jsonl.gz) · [结果](audit224_sync.json) |
| 单时限竞争者能否替代复杂调度 | [对手](rival224.py) · [对照设计](rival224_plan.md) · [时长实验](rival224.md) | [行动](rival224.jsonl.gz) · [结果](rival224.json) · [分歧](rival224_path.json) · [独立逐站核对](rival224_verified.json) |
| 当次信用和 192 步后果是否一致 | [分叉](horizon224.md) · [干预预案](horizon224_plan.md) · [不重叠后段](horizon224_tail_plan.md) | [223 分支](horizon224_v223.jsonl.gz) · [224 分支](horizon224_v224.jsonl.gz) · [224 结果](horizon224_v224.json) · [第 49 至 192 步](horizon224_tail.json) |
| 父结构的发展权与子结构的决策权 | [干预结论](horizon224_growth.md) · [设计](horizon224_growth_plan.md) | [原始干预](horizon224_growth.jsonl.gz) · [结果](horizon224_growth.json) |
| 能否预报新生结构的实际贡献 | [对照预案](birth224_plan.md) · [干预和独立物理复算](birth224.py) | [逐次分叉](birth224.jsonl.gz) · [误差和区间](birth224.json) |
| 相同投票机会下能否选对搭档 | [等量对照](priority224_plan.md) · [执行](priority224.py) | [分支](priority224.jsonl.gz) · [优先级结果](priority224.json) · [精确复算](priority_check224.py) |
| 能否在第一次允许投票前预警伤害 | [预案](prospect224_plan.md) · [独立样本](prospect224.py) | [供受体轨迹](prospect224.jsonl.gz) · [预警指标](prospect224.json) |
| 共同经历后改用教师的定时规则 | [追加预案](handoff224_plan.md) · [程序](handoff224.py) · [独立对照](handoff_check224.py) | [分支](handoff224.jsonl.gz) · [结果](handoff224.json) |
| 计算成本、异常中断与可选组件 | [计时](cost224.py) · [中断](recovery224.py) · [组件对照](sdk224.py) | [CPU](cost224.json) · [恢复记录](recovery224.json) · [接口记录](sdk224.json) |

[补充统计核验](cross224.py)直接从行动和分叉日志重算预警的排序、误判、干预收益与后代首次授权的边际效果，并独立复算两项试验的 8 个区间。

受试策略、环境、样本和判据由各自的文件摘要锁定。后立的追加诊断与先前结果分开解释。不同显著性检验按各自预案校正，未进行覆盖所有实验的单一校正。同一环境中的不同策略、同窗的两名候选和重放轨迹均不增加独立样本量。试验都是合成环境中的程序研究。

### 重做主试验

从未使用过的输出目录开始。原始日志采用 gzip 压缩的逐行 JSON，相同脚本和输入可确定性生成。中途停止后可用同一目录再次执行第一条命令，已完成记录会先检查封存标识和条件。

~~~sh
python3 -B bench224.py run --folder .runtime/replicate/rows --out .runtime/replicate/runs224.jsonl.gz --workers 3
python3 -B stats224.py --data .runtime/replicate/runs224.jsonl.gz --save .runtime/replicate/results224.json
python3 -B integer224.py --root .runtime/replicate --save .runtime/replicate/integer224.json
python3 -B check224.py --data .runtime/replicate/runs224.jsonl.gz --workers 3 --write --out .runtime/replicate/physics224.json
python3 -B ledger224.py --data .runtime/replicate/runs224.jsonl.gz --workers 3 --save .runtime/replicate/ledger224.json
cmp runs224.jsonl.gz .runtime/replicate/runs224.jsonl.gz
cmp results224.json .runtime/replicate/results224.json
~~~

`runs224.jsonl.gz` 每行是一种世界与情境。`arms` 保存各臂。`actions` 是 Base64 包裹的 zlib 流，每步三个字节，按 `physical221.decode` 和 `SHORT` 读出。`windows` 按开始步、节点、类别、涉及站点、事前概率、许可结果、12 步结算排列。`value224` 按相同顺序存放起始负担、两项事前基线、名单、风险、谱系记录、证据和 48 步结算。空值表示尚未结算或无适用项。`post` 为该轨迹评估段结果。`packets` 保留移植的表达式。具体格式见 [bench224.py](bench224.py) 与 [check224.py](check224.py)。

`results224.json` 中每条对照的 `differences` 是对应世界的合计差值，除以该行 `unit` 得到与 `mean` 一致的单位。S 和 C 原值为比例。`mean`、`interval` 均为前者减后者。`priority224.json` 单独按对照负担减原策略负担计算，正值表示等量机会下原排序带来减负。

### 独立复算与可选接入

[分叉说明](horizon224.md)、[反向审查](audit224.md)和[竞争实验](rival224.md)含对应命令。生成新的大规模数据时，建议先解压到另一个目录。重建供体筛选追踪可用 `python3 -B export_check224.py`。以下命令可以在自己的新子目录生成四项追加试验。

~~~sh
python3 -B handoff224.py run --folder .runtime/handoff/rows --source .runtime/handoff/paths.gz --out .runtime/handoff/summary.json
python3 -B birth224.py run --folder .runtime/child/rows --source .runtime/child/paths.gz --out .runtime/child/summary.json
python3 -B priority224.py run --folder .runtime/rank/rows --source .runtime/rank/paths.gz --out .runtime/rank/summary.json
python3 -B prospect224.py run --folder .runtime/alert/rows --data .runtime/alert/paths.gz --report .runtime/alert/summary.json
python3 -B prospect224.py check --data .runtime/alert/paths.gz --report .runtime/alert/summary.json
~~~

主试验使用原生程序。第三方接口另用同一条开发轨迹验证，兼容性记录不进入任何性能检验。`python3 -B sdk224.py` 只核对已存记录。重新运行此项可选测试时，使用 [SDK Python 版本清单](sdk/lock-py312.txt) 的独立环境及 Node.js 24，在 `.runtime/node_modules` 安装 [npm 锁定的 Letta Code](sdk/package-lock.json)。用 `python3 -B sdk224.py --run --output .runtime/integration.json` 生成新记录。Mem0 使用本地存储与确定性特征，关闭遥测和语言推理。Letta Code 校验并编译 MemFS 视图。LangGraph 负责调度，主账本保留在 IDDCD。没有调用托管模型或外部行动服务。

### 重新打包

~~~sh
python3 -B build224.py all --out .runtime/dist224
~~~

脚本分别生成原生单文件程序、模型源码和研究包。模型包会在移走教师模块的临时副本中重新导入规则。研究包生成时按相对路径写入 `SHA256SUMS224` 并重新解压检查。源目录下的 `indexes224.sha256` 标识本版文件，摘要用于复核内容一致性。
