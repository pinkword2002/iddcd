# IDDCD 3.0 Alpha 223

[简短研究记录](Alpha-223-notes.md) · [对照结果表](comparison223.md) · [结构图与功能](model223.md) · [运行与接入](model-guide223.md) · [数学规则](policy223.md) · [理论反例](theory223.md)

从 [mind223.py](mind223.py) 中的 `Individual223` 进入主体。[rights223.py](rights223.py) 管理五项权限，[kernel223.py](kernel223.py) 管理持久化。研究目录继承 Alpha 222 的 `5ada70c`。`README.md` 和旧版封存文件按原摘要保留。源码和文档在同一目录，研究包内为 `experiment`。

## 快速使用

以 Linux、CPython 3.12 和标准库复现，测试环境为 3.12.14。原生路径无需联网、API 或安装第三方包。

~~~sh
python3 -B example223.py
python3 -B play223.py --out playback.html
python3 -B iddcd223.py demo --mode adaptive223 --scene wide48 --seed 32300012 --until 1220
python3 -B verify223.py --quick
~~~

如仅查看示例，单文件程序可直接运行 `python3 IDDCD-3.0-Alpha-223.pyz example`。复验实验请使用研究包。命令行默认是历史 `shadow`，需显式指定 `--mode adaptive223`。所有结论限于模拟。外源教师是可撤除的本地程序。三层意识、需要、六元、心理发展均依照[原始定义](definitions/IDDCD-core-designs.md)和[六元理论](definitions/IDDCD-six-way-interaction.md)处理，程序检查可运行的部分。

## 各项研究与原始数据

| 调查 | 独立世界种子数 | 轨迹或结算量 | 设计与实现 | 可核对结果 |
|---|---:|---:|---|---|
| 主试验 | 116 | 3,376 条，8,326,400 步 | [预案](plan223.md) · [运行](bench223.py) | [汇总](results223.json) · [动作与授权](runs223.jsonl.gz) |
| 独立竞争者 | 14 | 376,320 步 | [八格选择器](rival223.py) · [预案](rival223_plan.md) | [结果](rival223.md) · [动作](rival223.jsonl.gz) |
| 独立反向审查 | 56 | 989,184 步 | [预案](audit_plan223.md) · [两权干预](audit223.py) | [结果](audit223.md) · [动作](audit223.jsonl.gz) |
| 反转复验 | 128 | 860,160 步 | [追加预案](repeat223_plan.md) · [运行](repeat223.py) | [结果](repeat223.md) · [动作](repeat223.jsonl.gz) |
| 发展权暂停复验 | 96 | 2,580,480 步 | [追加预案](growth223_plan.md) · [运行](growth223.py) | [结果](growth223.md) · [动作](growth223.jsonl.gz) |
| 连续运行补查 | 12 | 403,200 步 | [诊断方案](duration_plan223.md) · [运行](duration223.py) | [结果](duration223.md) · [动作](duration223.jsonl.gz) |
| 同史短期干预 | 32 | 143,360 步原轨迹，另有 2,270 个 12 步分支 | [预案](fork_plan223.md) · [运行](fork223.py) | [结果](fork223.md) · [分支](fork223.jsonl.gz) |
| 预测基线 | 32 | 573,440 步 | [追加预案](forecast_plan223.md) · [运行](forecast_study223.py) | [结果](forecast223.md) · [动作](forecast223.jsonl.gz) |

移植的 40 个新接收世界与 40 个已试验供体一一配对。统计按供体与其接收情境成组。分叉样本复用于估计方差，不能与整条路径的独立世界数相加。反转复验因首审差异集中于极少世界而追加。发展权复验针对关系组 11 项机制比较中唯一通过的结果。两次复验都用新样本，不与原样本合并。各预案分别控制区间，不能将各组结算当作独立观测或将某一显著比较推广到全系统。

[负迁移诊断](risk_plan223.md)直接从接收者的行动记录统计筛选避免和新增的损害，见[程序](risk223.py)和[逐对结果](risk223.json)。该补充分析与原移植组使用同一批模拟数据。

[发展分复查](lineage223.py)重建关系组 160 条完整 223 轨迹的权限，区分子规则的预测、提案资格和投票权。见[分项结果](lineage223.json)与[证据限制](limits223.md)。这是查看主比较后的解释性分析。

原持续场的 12 个世界都未触发外源授权。连续运行补查采用更频繁的环境变动，每个主体连续经历五段关系情境，段间不重新初始化。只用于检查授权是否持续和行为是否分叉。

## 验证保存的研究包

~~~sh
python3 -B verify223.py --tests
python3 -B verify223.py --stats
python3 -B verify223.py --physical --workers 3
python3 -B portable223.py
~~~

- `--core` 检验历史定义与锁，`--quick` 另检验研究包清单、结果摘要、配对、移植包、版本号及种子独立性，不会重新做同等规模的决策。
- `--tests` 跑 222 回归、223 新测试和独立复验单测。`--stats` 重算已封存统计、理论反例和补充分叉的测量。[第二套计算](integer223.py)直接从动作码重建严重步数和最长持续，使用有理数重算 67 个主试验比较的百分位。
- `--physical` 从独立日历、行动指令和真实费用重演物理过程，核对授权、随机抽签、预算和结算。主试验每组首种子各场共 10 行会逐字节重做全部策略。独立审查、竞争者、复验、同史分叉和预测基线各有单独复核。[权限复算](audit_rights223.py)沿用 221 物理过程和 222 的规则学习，从行动码独立重建主候选、筛选接收者、置乱供体与分叉事实轨迹的权限、提名、概率和导出。它不复算全部消融臂。`--all` 串行组合以上检查。
- 要核对所有 3,376 条主试验策略生成过程，另行执行 `python3 -B check223.py --workers 4 --policy all`。该命令比逐步物理重放耗时更长。`--partial` 和 `--cache` 仅用于生成期间的阶段性自查，正式包可完全脱离缓存复算。
- `portable223.py` 在临时目录从源码重建程序和模型包，复制同一份尚无事件的空账本，在撤源前后交替启动单文件程序与源码。比较 1,220 步事件、最终状态、同一结算终点的重发以及规则导出和冷启动。不同空账本带有独立标识，跨次运行无需比较标识本身。

## 完整重跑，保留原始结果

在新的输出目录执行以下命令。`main-parts`、`fork-parts`、`forecast-parts` 每个文件是一整组配对结果，中断时可从已完成组继续。重新独立生成须用另一空目录。封存摘要无需重新创建。

~~~sh
mkdir rerun223
python3 -B bench223.py run --workers 4 --folder rerun223/main-parts --out rerun223/runs223.jsonl.gz
python3 -B check223.py --workers 3 --data rerun223/runs223.jsonl.gz --save rerun223/replay223.json
python3 -B stats223.py --data rerun223/runs223.jsonl.gz --save rerun223/results223.json
python3 -B integer223.py --root rerun223 --save rerun223/integer223.json
python3 -B risk223.py --root rerun223 --save rerun223/risk223.json
python3 -B table223.py --root rerun223 --write
python3 -B lineage223.py --workers 3 --data rerun223/runs223.jsonl.gz --save rerun223/lineage223.json
python3 -B fork223.py run --workers 2 --folder rerun223/fork-parts --out rerun223/fork223.jsonl.gz
python3 -B fork_check223.py --data rerun223/fork223.jsonl.gz --save rerun223/fork223.json
python3 -B audit_rights223.py --workers 3 --data rerun223/runs223.jsonl.gz --save rerun223/audit_rights223.json
python3 -B forecast_study223.py run --workers 2 --folder rerun223/forecast-parts --out rerun223/forecast223.jsonl.gz
python3 -B forecast_check223.py --policy --data rerun223/forecast223.jsonl.gz --save rerun223/forecast223.json
python3 -B rival223_study.py run --out rerun223
python3 -B rival223_trace.py --out rerun223 --save
python3 -B audit223.py --run --root rerun223
python3 -B audit_check223.py --root rerun223
python3 -B audit_value223.py --root rerun223 --write
python3 -B audit_support223.py --root rerun223 --write
python3 -B repeat223.py --run --workers 2 --root rerun223
python3 -B repeat223_check.py --root rerun223
python3 -B growth223.py --run --workers 3 --root rerun223
python3 -B growth223_check.py --write --workers 3 --root rerun223
python3 -B duration223.py --run --workers 2 --root rerun223
python3 -B survival223.py --write --root rerun223
python3 -B cost223.py --run --out rerun223/cost223.json
~~~

预测基线的精度部分和权限复算的分叉部分固定读取封存的短分叉数据，反转复验的原样本比较固定读取首审。重新生成时可用 `cmp rerun223/fork223.jsonl.gz fork223.jsonl.gz` 和 `cmp rerun223/audit223.jsonl.gz audit223.jsonl.gz` 分别核对。CPU 记录随机器负载变化，未作为策略成功标准。换 Python、压缩库版本可能影响文件级摘要。

## 读懂记录

- 每个 `.jsonl.gz` 按 gzip 解压，每行 JSON 为一组。主试验的 `actions` 是 base64 编码的 zlib 字节，每步三字节。首两个字节按小端读出，最低三位是动作。第三字节第 4 位指示当步严重缺口，第 5 位为成功补入，最低位编号为 0。`masks` 记录同一步临时暂停引用的 20 个站点。`post` 为撤源后结果，移植计全程。
- 为保留冻结的原数据，`windows` 按记录类型解释。带 `summary` 的 223 主体记录使用授权列表，依次为起始步、候选编号、分组、改动位、授权概率、抽签、结算。其余主体沿用历史环境冲击次数。独立校验器 [check223.py](check223.py) 用日历和同组旧版记录核对冲击次数，未结算窗口的末字段为空。改动位按过滤临时视图和新近记录后剩余的个人记录顺序编号，与全局站号的位图不同。两类窗口不能直接求和。
- `rights` 是每步权限记录的摘要。用 `example223.py --graph` 查看最终结构和最近记录。逐步权限可用 `play223.py` 回看，也可在模拟器中随行动读取 `trace223`。移植只接受条件和方向，不能授予信用。`trace223` 属于待结算行动发出时的状态，结算后规则可能被移除。
- 结构、规划和学习的来源边界见 [policy223.md](policy223.md)。分支内的实际后果由模拟器和独立日历核算，学习器从未收到未走路径的结果。首审的“允许发展”仅控制撤源后未来分化融合，不能逆推出训练期没有这些机制时会发生什么。
