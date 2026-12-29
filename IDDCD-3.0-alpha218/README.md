# IDDCD 3.0 Alpha 218

[简短研究记录](Alpha-218-notes.md) · [三层结构与数学模型](model218.md) · [核心设计](IDDCD-core-designs.md) · [六元交互](IDDCD-six-way-interaction.md)

个体在 20 个站点组成的模拟世界中，根据五类需要选择行动。一次站点服务失败后，个体预测按普通计划多久能得到异站证据，再决定是否花时间专程核验。仿真中有隐藏故障、路线变动、他者报告与有限的认知预算。个体只接收局部观察、自身缺口和实际回执。未选分支只供离线研究。

## 在本地运行

使用 Linux、CPython 3.12 和支持文件锁的本地目录。原生运行器和主要试验只用标准库与包内代码，无需联网或密钥。单文件版在其所在目录运行

~~~sh
python3 -BIS IDDCD-3.0-Alpha-218.pyz demo --mode adaptive218 --scene patch --seed 2184121 --until 512
~~~

解压完整包后在项目目录运行

~~~sh
python3 -B run218.py demo --mode adaptive218 --scene patch --seed 2184121 --until 512
python3 -B run218.py run --dir .runtime/A --mode adaptive218 --until 128
python3 -B run218.py run --dir .runtime/A --mode adaptive218 --until 512
python3 -B run218.py status --dir .runtime/A --mode adaptive218
python3 -B inspect218.py
~~~

- 命令行和外部接口默认使用 shadow。用 adaptive218 指定本轮策略。研究类 Individual218 与 Kernel218 默认启用本轮策略。绝对终点重发不重复执行。连续仿真可用 run 的 --continuous 选项，用 Ctrl+C 在行动边界停止。
- 每个运行目录固定主体、时期、模式、种子、场景、后端、代码与 Python 次版本。218.1 与旧版日志分开。主账是本地明文，随运行时长增长。仅当主账完整时用 --rebuild 恢复派生状态。外部设备应由宿主按执行键去重并确认实际回执，见[本地协议](external215.py)和[恢复测试](test_runtime218.py)。
- 终端每行输出一条 JSON。`demo` 在中点关闭并恢复，分别给出中点与终点两条状态。`run` 和 `status` 在结束时给出一条状态。加 --trace 可让 demo 和 run 额外逐拍输出行动。
- trace218.timing 为授权前的到时分布、期限、代价、估值和本次抽签，非跨站判断拍为空。cdf 下标 0–5 分别对应 1–6 步。p 是实际授权概率，核验的学习前概率取 trace218.timing.p0。trace218.arrival 和 last 为前一拍结案的时间标签和 12 步得分。时间窗从作出决定的当拍开始。
- [inspect218.py](inspect218.py)读取已存同史分支，依种子、预定场景顺序、时点选取提前获证且收益或损失超过 0.01 的首例，以及动作完全相同的首例。可传 --seed、--scene、--tick 查询任意已完成跨站分支。列出的站点为动作执行前的站点，落空表示第二键也未奏效。

## 核对与复现

~~~sh
python3 -B verify218.py --quick
python3 -B check218.py
python3 -B verify218.py --physical --jobs 3
python3 -B verify218.py --replay --jobs 3
~~~

快速核对重算预案统计和存档摘要。独立脚本 check218 只使用标准库，自行还原分叉时钟、路线、成本和学习。--physical 在默认测试基础上逐步重建主试与万步轨迹。--replay 还从独立临时目录重跑大型仿真、补充对照和原生恢复，工作量为数千万次动作，请预留时间。直接运行研究脚本可能覆盖同名结果。建议使用验证入口或将 --out 指向另一目录。

| 研究问题 | 脚本 | 预案或结果 |
|---|---|---|
| 调用概率与价格 | [预测](foresight218.py) · [控制器](mind218.py) · [开发选择](tune218.py) | [六组开发结果](tune218.json) |
| 短程与长期竞争 | [bench218](bench218.py) · [逐步账本](ledger218.py) · [重建](census218.py) | [预案](plan218.md) · [主试](main218.json) · [万步](longrun218.json) · [复算](census218.json) |
| 近端收益与证据 | [分叉](value218.py) · [范围判断](scope_study218.py) | [分叉汇总](value218.json) · [逐世界](value218.jsonl) · [补充预案](scope_plan218.md) · [判断](scope218.json) |
| 路程与判断期限 | [独立重建探索路径](frontier218.py) · [分支实例](inspect218.py) | [事后口径复核](frontier218.md) · [完整结果](frontier218.json) |
| 简化模型与理论界限 | [固定规则](rival218.py) · [精确枚举](bound218.py) | [留出对照](rival218.md) · [理论反例](bound218.md) |
| 反向审查 | [错峰封路](audit218.py) · [同史三路](limit218.py) | [原预案](audit_plan218.md) · [审查](audit218.md) · [补充预案](limit_plan218.md) · [可辨识性](limit218.md) |
| 多时点竞争 | [延迟调度](delay218.py) · [仅改互斥期](bridge218.py) | [延迟预案](delay_plan218.md) · [延迟结果](delay218.md) · [互斥预案](bridge_plan218.md) · [互斥结果](bridge218.md) |
| 机会成本与短程复测 | [预占一次额度](quota218.py) · [两组调用流](repeat218.py) | [额度预案](quota_plan218.md) · [额度结果](quota218.md) · [复测预案](repeat_plan218.md) · [复测结果](repeat218.json) |
| 只去掉额度估价 | [单项消融](reserve218.py) | [补充预案](reserve_plan218.md) · [完整轨迹结果](reserve218.md) |
| 运行与复核 | [资源测试](cost218.py) · [恢复](continuity218.py) · [长期运行](long218.py) | [成本](cost218.json) · [独立统计复核](check218.md) · [锁定版本](frozen218.json) |

原始主试和万步记录以同名 .jsonl 保存。ledger_main218.jsonl 与 ledger_longrun218.jsonl 的每一行记录一个配对世界。每个策略的数据依次为 Base64 和 zlib 解码后的四段等长字节，分别存动作、令牌低位、严重状态与调用、站点与结案标志。编码细节见 ledger218，复核见 census218。每场时间从 1 开始。每组干预后的轨迹单独演进，不把两次模拟当成两名独立个体。

## 可选的三项本地集成

原生模式使用包内 [Mem0 排序](vendor/mem0/ORIGIN.md)。graph 加入 LangGraph 与 SQLite 检查点。sdk 增加 [Letta Code 本地编译](vendor/letta215/ORIGIN.md)、Mem0 SDK 和本地 Qdrant。rolling 每 512 步轮换索引。使用已确认的结构化记忆、九维站点编码和固定短句回放，未启用大模型在线推断、spaCy 或 fastembed。仅在安装依赖时需要访问上游。环境为 Git、Node 24、npm 和 CPython 3.12。

~~~sh
python3 -m venv .venv
.venv/bin/python -m pip install -r sdk/lock-py312.txt
mkdir -p .runtime
cp sdk/package.json sdk/package-lock.json .runtime/
npm ci --prefix .runtime --ignore-scripts --no-audit --no-fund
export MEM0_TELEMETRY=false
.venv/bin/python -B run218.py demo --mode adaptive218 --backend sdk --until 128
.venv/bin/python -B verify218.py --sdk
~~~

--sdk 验证四种后端和两条 10,000 步 SDK 轨迹。与 --replay 同用时也重跑原生试验。对照动作、状态、六元视角与时机记录等确定性字段，机器耗时、磁盘大小和日志时间戳不要求相同。

本地起点为 Alpha 217 的 f71a7f6。核心策略冻结于 554dac1，主试脚本为 60c102c，同史分叉为 96dea6d。锁定清单记录本地版本，无法替代第三方时间证明。使用 python3 -B build218.py --bundle 可在父目录重建两个交付包。归档排除会话、索引、虚拟环境和运行日志。
