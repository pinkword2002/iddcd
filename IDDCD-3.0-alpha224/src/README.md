# IDDCD 3.0 Alpha 220

[简短研究记录](Alpha-220-notes.md) · [三层结构图和数学模型](model220.md) · [原六项设计](IDDCD-core-designs.md) · [六元交互](IDDCD-six-way-interaction.md)

个体在 20 个站点间移动，围绕生理、安全、认可、尊重和满足他人的缺口自主选择行动。它估计哪些需要正逼近严重阈值，比较眼前补给和转往别处的代价，追踪失效经验能否重新使用。执行器只接收当地观察、自身缺口和实际回执。合成环境的真实路线、故障日历和反事实只供评估器使用。

## 离线试跑

原生模式只需标准库和包内代码。测试环境为 Linux、CPython 3.12.14。单文件运行器与两个压缩包均可独立使用。

~~~sh
python3 -BIS IDDCD-3.0-Alpha-220.pyz demo --mode adaptive220 --scene patch --seed 2204621 --until 512
~~~

或解压轻量包、完整包，在本文件所在目录运行

~~~sh
python3 -B run220.py demo --mode adaptive220 --scene patch --seed 2204621 --until 512
python3 -B replay220.py --example tradeoff --steps
python3 -B replay220.py --example changed
python3 -B replay220.py --witness mixed
python3 -B replay220.py --compare
python3 -B replay220.py --cohort longrun --against unprotected220
python3 -B verify220.py --quick
~~~

- 命令行和外部接口 Live220 的默认策略是 shadow。显式指定 adaptive220 启用研究策略。直接构造仿真内核 Kernel220 或 Individual220 时默认 adaptive220。demo 在中点关闭再恢复，输出中点和终点状态。附加 `--trace` 查看逐步决策及回执。
- [样例重跑](replay220.py)从种子再生整场。help、tradeoff、reverse 分别展示保护后最急项和整体同时改善、最急项改善但整体受损、整体改善但最急项受损。admit、wait、changed 分别展示重新参与有利、有害、重新成功但用途改变。预案取首个满足阈值的样本。附加 `--json` 读取结构化数据。`--compare` 重跑一个 patch 世界和 20 种策略，供检查代码，不代表总体。
- `--witness mixed` 在变化范围不定时重演三种警示规则。改用 `isolated` 查看仅一对站点互换时的记录。默认展示第一个种子的首次确认，追加 `--steps` 查看所有触发时刻。不同站点的观察可以有共同成因。
- `--cohort main`、`--cohort longrun` 和 `--cohort extended` 分别读取 1,024、10,000 和 100,000 步的完整组均值与校正区间。默认与 219 比，改用 `--against repair220` 可看仅重验路线的对手，`--against unprotected220` 为去掉紧迫保护。核对摘要后显示，次数类指标按整数复核平局。
- trace220 的 screen 表示本步是否评价了候选。urgent 为各项紧迫度，neutral 和 priority 是保护加分前后的首选，changed 表示首选变化。记忆与既有承诺仍会影响实际动作。alias 记录原动作、重验动作、原预测终点和旧证据年龄。progress220 的 reopened 包括原用途保持、用途改变、此前用途未知三种成功。
- 服务重试的重复失败间隔按 56 步计算，计数上限 4。成功清除该站的失败标记。受限检索、专项核验、三层与六元运行沿用原接口。大模型位置保留，本轮只用本地离线线索及上一版的固定预测先验。

## 继续同一个体

~~~sh
python3 -B run220.py run --dir .runtime/person220 --mode adaptive220 --scene patch --seed 2204621 --until 512
python3 -B run220.py run --dir .runtime/person220 --mode adaptive220 --scene patch --seed 2204621 --until 1024
python3 -B run220.py status --dir .runtime/person220 --mode adaptive220 --scene patch --seed 2204621
~~~

`--until` 为绝对步数。复用相同目录、代码、权重、模式和环境参数。账本格式沿用 219.1，本版身份为 220.1。请为 220 新建目录，旧版账本保持原样。外部接入见[协议](external215.py)和[故障测试](test_runtime220.py)，真实执行方负责按执行键去重并回传回执。

## 核对证据

轻量包保留脚本、结果摘要以及换位审查和归因复核的逐步账本。完整包还包含其他原始动作账本和上一版的研究资料。下列命令按需单独运行。建议先核对随包的 SHA256SUMS。

~~~sh
python3 -B verify220.py --sample --tests
python3 -B verify220.py --native
python3 -B verify220.py --stats
python3 -B verify220.py --physical --jobs 3
python3 -B verify220.py --replay .runtime/new-study --jobs 4
~~~

`--sample` 重跑案例与一个完整对照世界。`--tests` 只运行本版测试，缺少原始资料时跳过相应存档测试。`--native` 重做原生故障实验。只有 `--stats` 和 `--physical` 需要完整包中的逐步数据，分别重算区间与物理账本。`--replay` 可从任一包在新空目录再生本轮各项策略实验，需数小时。比较文件摘要时建议使用同版 CPython 和 zlib。查看单个实验的参数可用 `python3 -B 脚本名 --help`，重跑时另设输出目录以保护原始数据。

| 研究问题 | 方案与脚本 | 结果 |
|---|---|---|
| 需要优先级、旧经验恢复 | [参数选择](tune_plan220.md) · [控制器](mind220.py) · [更新](recovery220.py) | [开发集](tune220.json) · [冻结清单](frozen220.json) |
| 竞争、消融、长期稳定性 | [主预案](plan220.md) · [实验](bench220.py) · [物理复核](census220.py) · [统计复核](statistics_check220.py) | [主试](main220.json) · [万步](longrun220.json) · [十万步](extended220.json) · [三项贡献](factors220.json) |
| 局部与全局冲突 | [单拍干预](conflict_plan220.md) · [脚本](conflict220.py) | [独立分析](conflict220.md) · [区间](conflict220.json) |
| 恢复后用途改变 | [换位审查](audit_plan220.md) · [脚本](audit220.py) | [独立审查](audit220.md) · [结果](audit220.json) |
| 用途未知的代价 | [同历史等待下界](bounds220.py) · [推导](model220.md) | [等待分解](bounds220.json) · [独立最短路复算](bounds_check220.py) |
| 换位后失效定位与实验性警示 | [消融定位](attribution_plan220.md) · [观察到矛盾后再警示](warning_plan220.md) | [独立定位](attribution220.md) · [探索结果](warning220.json) |
| 多站证据与撤权范围 | [两站证据预案](confirm_plan220.md) · [脚本](confirm220.py) | [独立新样本](confirm220.json) · [独立复算](guard_check220.py) |
| 变更总量相同的万步挑战 | [迁移预案](transfer_plan220.md) · [脚本](transfer220.py) | [反向检验](transfer220.md) · [结果](transfer220.json) |
| 固定规则的竞争优势 | [简化对手](rival220.py) · [停供周期](cadence_plan220.md) | [对手](rival220.md) · [时序复验](cadence220.md) |
| 恢复与重验的边界 | [候选恢复](reopen_plan220.md) · [真实重合路线](topology_plan220.md) | [重入实验](reopen220.json) · [路线实验](topology220.json) |
| 严重时间能否立即挽回 | [两层下界](risk_plan220.md) · [计算](risk220.py) · [改换评分线](threshold_plan220.md) | [风险与最差十分之一](risk220.json) · [阈值检验](threshold220.json) |
| 运行效率和持久化 | [成本](cost220.py) · [故障注入](continuity220.py) · [长程](long220.py) | [开销](cost220.json) · [原生](continuity_native220.json) · [图](continuity_graph220.json) · [SDK](long_sdk220.json) · [轮换](long_rolling220.json) |

## 如何理解失效经验的恢复

1. **允许参与、重新成功、用途保持**分别计数。[17,116 对同历史干预](reopen220.json)中，仅开放本站本步参选资格，24 步平均缺口降低 0.00613，严重时间缩短 1.11 个百分点。在原规则仍暂停的 1,345 对中，两项均未确认改善。对全部 68,546 次合格机会，评估器另试两种按键顺序。学习后的恢复分数使 Brier 损失下降 0.03872。69,298 次成功中有 14,557 次用途变了。按键试算没有回写给个体。
2. **路线冲突**可能源于地图过期，也可能真的有两路可到同一站。[独立地图对照](topology220.json)中，重验旧动作在两类固定地图上都没有改变严重时间。变换出口标签时减少 4.17 个百分点，允许部分真实重合的变动地图减少 20.58 个百分点。后一条件同时减少捷径，不能把全部差异归因于重合。
3. **如何扩大撤权范围**。[一站警示](warning220.json)遇到单对换位会多出 1.07 个百分点的严重时间。[两站确认](confirm220.json)要求两个不同站点的回执相隔 1 至 12 步且用途变化方向相同。第二次回执后的第 1 至第 12 步临时遮蔽早于首份证据的旧用途。masked_ticks 计有遮蔽的步数，部分步骤无需比较候选。更新过的邻域索引与后续经历可能使影响延续更久。单项 passed 指区间上界低于零，工程容忍度见 conditions 和 candidate。两项实验各用独立队列，直接比较两种警示须使用第二项的同一批种子。

## 复核注意事项

- [计算开销](cost220.json)为 30 场每步决策与接收回执的 CPU 时间中位数，220 为 250.0 微秒，219 为 224.5 微秒。已排除仿真、可选 SDK 和磁盘写入。
- [230 组整数方向核对](precision220.json)发现三个平局在原始浮点汇总中被计为一方获胜。按下降、持平、上升排列，主试路线对 S 的贡献为 119、1、8。万步相对关闭预测的封顶时间为 57、1、70，相对关闭保护的满足他人严重时间为 80、1、47。原始统计保留，复核只修正方向计数，效应均值与检验结论不变。
- 路线补充实验首次复核时，Python 3.12 的浮点求和顺序使 1,024 条累计值中的 18 条超出原检查器的绝对容差。已保留[原检查器版本](reference220/topology220.initial)。[现行检查器](topology220.py)先按原顺序逐位核对，再按逐步均值核对，最大均值差为 1.78×10⁻¹⁵。策略、模拟结果和统计阈值不变。更换哈希种子重跑，压缩数据与汇总逐字节一致。平局复核使用[整数计数](precision220.py)，另见[停供时序的平局说明](cadence220.md)。

## 可选本地后端

graph 使用 LangGraph 和 SQLite，sdk 加入 [Letta Code 本地编译](vendor/letta215/ORIGIN.md)、Mem0 SDK 和本地 Qdrant，rolling 每 512 步轮换索引。原生版使用[随附 Mem0 排序代码](vendor/mem0/ORIGIN.md)。安装这些可选依赖需要网络、Git、Node 24 和 npm，仿真实验不请求在线推理。

~~~sh
python3 -m venv .venv
.venv/bin/python -m pip install -r sdk/lock-py312.txt
mkdir -p .runtime
cp sdk/package.json sdk/package-lock.json .runtime/
npm ci --prefix .runtime --ignore-scripts --no-audit --no-fund
export MEM0_TELEMETRY=false
.venv/bin/python -B verify220.py --sdk
~~~

`--sdk` 重放四种后端的强制退出及两条万步 SDK 轨迹。耗时与磁盘占用因机器而异。使用 `python3 -B build220.py --light --full --test` 可从完整包重建单文件运行器和两份压缩包，在新目录验证。打包排除用户会话、缓存和运行环境。上一版入口保存在 [README219.md](README219.md)。
