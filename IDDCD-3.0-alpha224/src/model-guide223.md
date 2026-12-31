# IDDCD 3.0 Alpha 223 · 模型使用说明

**模型源码从 [mind223.py](mind223.py) 开始。** `Individual223` 负责观察、决策、反馈和移植。[rights223.py](rights223.py) 实现权限、行动信用、协同和发展评价。[network222.py](network222.py) 负责结构发现、分化、融合和撤权。[kernel223.py](kernel223.py) 负责记账与恢复。[模型结构](model223.md)保留三层意识、双向六通路、六项原始设计和六元交互。

## 先看一条真实运行的模拟轨迹

在本目录使用 CPython 3.12 及标准库，无需网络和模型密钥。

~~~sh
python3 -B example223.py
python3 -B example223.py --graph
python3 -B example223.py --export learned.json
python3 -B example223.py --import learned.json
~~~

示例固定沿用上一版首个关系世界，供体在第 1,024 步结束时撤掉。第 1,162 步 41 号和 29 号都可以发展，41 号获得投票权，29 号本次没有。第 1,165 步，禁用外源投票的同史分支走 2 号路线，原个体走 3 号路线。第 1,173 步结算。只看这一次分叉无法推断哪种方案在其他世界更好。

`--export` 只创建新文件，传递的是第 2,240 步结束后筛选保留的 1 条规则。`--import` 使用全新个体，同一演示世界，从零信用开始，无教师。正式跨世界移植检验另见研究包。运行 `python3 -B play223.py --out playback.html` 可再生成完整的逐步回放。内置的单文件程序可直接运行 `python3 IDDCD-3.0-Alpha-223.pyz example`。

## 运行和恢复

~~~sh
python3 -B iddcd223.py demo --mode adaptive223 --scene wide48 --seed 32300012 --until 1220
python3 -B iddcd223.py run --dir sample --mode adaptive223 --scene wide48 --seed 32300012 --until 1024
python3 -B iddcd223.py run --dir sample --mode adaptive223 --scene wide48 --seed 32300012 --until 1220
python3 -B iddcd223.py status --dir sample --mode adaptive223 --scene wide48 --seed 32300012
~~~

`--until` 是绝对步数。不同主体、时期、种子或策略请使用不同目录。命令行和 `Live223` 公共回执接口默认 `shadow`，显式指定 `adaptive223` 才运行本次候选。直接构造 `Individual223` 或模拟内核 `Kernel223` 时默认新候选。`native223` 只学习亲验规则，`adaptive222` 运行上一版。单文件程序把上例的 `iddcd223.py` 换为程序文件名即可。

## 调用与读取

持久化和外部回执使用 `from iddcd223 import Kernel223, Live223`。对 223 策略，公开入口和单文件程序的 `status()` 分别用 `mode` 显示实际策略，用 `base_mode` 显示继承的 222 模式。原始实验入口 `run223.py` 和 `kernel223.py` 保持封存，原有状态字段 `mode` 只显示底层模式。两种入口可接续相同账本，不得更换策略。直接使用主体时以 `agent.mode223` 获取策略名。

~~~python
from mind223 import Individual223
from world221 import World221
from rights223 import flags

world = World221(32300012, "wide48")
agent = Individual223(stream=8)
for _ in range(1220):
    action = agent.decide(world.public, world.gaps)
    trace = agent.trace223
    view = agent.perspectives()
    rights = {uid: flags(mask) for uid, mask in trace["rights"]}
    receipt = world.step(action, agent.last["tokens"])
    agent.receive(receipt)
print(agent.report223())
print(agent.selective223())
~~~

`trace223` 反映上次决策之前的权限。`report223()` 给出累计计数，`explain()` 还包含存续结构和最近结算。`ceiling223(uid, mask)` 可以降低指定权限上限，0 会删除节点。`disable_external_votes()` 撤掉整条外源谱系的决策权并取消未完成窗口。`disable_external_development()` 仅停止将来的外源分化和融合。以上接口须在回执已结算后调用。它们不会把反事实结果送给主体。

理论反例见 [theory223.md](theory223.md)。实验性预测基线放在 [forecast223.py](forecast223.py)，仅用于独立研究，没有替换封存内核或持久化格式。正式结果和实验代码在独立的研究包中。

## 手动干预与额外保护

封存对象的 `ceiling223` 是实验用的低层上限重设，能把此前手工移除的权限重新放回上限。`native223` 默认没有示范，手动调用低层 `import222` 导入外源规则后，不能继续当作纯亲验对照。正式试验未进行这些手动改动。

日常试验建议对独立的 `Individual223` 使用 [safeguards223.py](safeguards223.py) 提供的三个可选函数。它们在审查后增加，不参与封存试验，也不直接改写运行中内核的日志。

- `tighten223(agent, uid, mask)` 只收紧当前上限，拒绝在待结算行动或 12 步授权窗口内改动。它会保留子代对照的外源根节点禁票限制。
- `install223(agent, packet)` 只允许把无重复的规则移植给全新、没有教师的 `Individual223(teacher_steps=0)`，不会给纯亲验对照混入外源。
- `measured223(agent)` 在原筛选上附加一项要求，节点当前必须保有至少一次窗口结算分数。原策略在休眠时清空个体行动分，休眠到期后可能只凭旧的提案信用再次入选。保留分数也不证明效果为正。

这些辅助入口只约束通过它们进行的操作，不隔离能修改内存的任意调用者。
