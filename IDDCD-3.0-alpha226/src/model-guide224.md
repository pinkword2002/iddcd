# IDDCD 3.0 Alpha 224 · 模型使用说明

**主体源码在 [mind224.py](mind224.py) 的 `Individual224`。** [授权与结构学习](rights224.py)、[反事实评分](value224.py)、[同史规划比较](routes224.py)和[运行内核](kernel224.py)共同构成此次模型更新。[入口](iddcd224.py)负责选择命令和运行方式。参见[模型结构](model224.md)及[数学规则](policy224.md)。

## 用一个开发世界试运行

在 Linux 和 CPython 3.12 下执行。原生实现只用标准库，不需要模型密钥或网络。源码包在本目录运行。若使用单文件程序，把命令里的 `iddcd224.py` 换成 `IDDCD-3.0-Alpha-224.pyz`。

~~~sh
python3 -B iddcd224.py example
python3 -B iddcd224.py example --graph
python3 -B iddcd224.py example --export learned.json
python3 -B iddcd224.py example --import learned.json
~~~

固定开发情境 `cycle`、种子 32400003、抽签流 2326，合计 2,240 步。前 1,024 步收到本地程序的 4,060 条示范标签，之后撤去教师和原始标签。第 1,206 步提名节点 2，本次未获准投票。主体能够确定改变这项权限会影响行动，在第 1,217 和 1,253 步分别估得 −0.00134 和 −0.28006。单次估计对抽签敏感，不能由这两个数判定该结构有害。

`--graph` 输出最终结构、权限和所有窗口。`prob` 是开窗时的投票许可概率，`draw` 是抽签结果，`evidence` 中 1、0、null 依次表示有证据改变命令、有证据不改变及未判定。`short` 和 `long` 分别在 12 步和 48 步结算，尚未结算为 null。`same_draws` 用整数编码等价组合，第一位候选占最低位。`--json` 输出摘要。

`--export` 仅创建新文件。示例导出 2 条不含信用和权限的表达式。`--import` 在同一演示世界中创建全新个体并关闭教师，前后两种运行的计分时段不同，不能直接比较两者的严重缺口比例。正式跨世界试验在研究包中。

## 续跑

~~~sh
python3 -B iddcd224.py demo --mode adaptive224 --scene wide48 --seed 32400012 --until 1220
python3 -B iddcd224.py run --dir sample --mode adaptive224 --scene wide48 --seed 32400012 --until 1024
python3 -B iddcd224.py run --dir sample --mode adaptive224 --scene wide48 --seed 32400012 --until 1220
python3 -B iddcd224.py status --dir sample --mode adaptive224 --scene wide48 --seed 32400012
~~~

`--until` 是绝对步数。`demo` 使用临时目录，`run` 和 `status` 使用指定目录下的 SQLite 账本。每个主体、时期、程序版本、策略和环境配置使用独立目录。恢复时沿用原配置。命令行模拟与 `Live224` 默认运行 `shadow`。`example`、直接构造 `Individual224` 和 `Kernel224` 默认使用研究候选 `adaptive224`。`native224` 只用个人经验，`adaptive223` 可作旧版对照。单文件只提供原生后端。

## 在 Python 中调用

~~~python
from iddcd224 import Individual224
from world221 import World221

world = World221(32400012, "wide48")
agent = Individual224(mode="adaptive224", stream=8)
for _ in range(1220):
    cmd = agent.decide(world.public, world.gaps)
    perspectives = agent.perspectives()
    assert len(perspectives["six"]) == 6
    receipt = world.step(cmd, agent.last["tokens"])
    agent.receive(receipt)

print(agent.report224())
print(agent.trace224)
rules = agent.select224("joint")
other = Individual224(mode="adaptive224", teacher_steps=0)
other.start224(rules)
assert other.report222()["live"] == 0
~~~

`agent.mode224` 为实际策略。`trace224` 记录刚才决策时的授权和最近一次回执触发的短期及延迟结算。`report224()` 返回累计计数。`explain()` 另含当前网络和视图。亲验和外源各有 10 个结构名额。

`start224` 只在关闭教师的新个体上接受一次符合格式的表达式，拒绝重复表达式与额外字段。`select224("joint")` 对外源来源进行信用、风险及交互筛选。`all`、`positive`、`legacy` 分别用于全量、仅保留个体正延迟分及沿用 223 筛选规则的比较。低层继承接口 `import222` 与 `ceiling223` 允许实验干预，手动启用这些干预会改变比较条件。`disable_external_votes()` 在当前回执结算后撤去外源票，取消未完成的短期与延迟窗口。`disable_external_development()` 只停止后续外源分化和融合。

## 外部回执

`Live224` 仅接受本模拟定义的公开观察和回执格式。调用 `request()` 获取意图。`new` 表示新意图，执行方按唯一键完成一次动作并调用 `confirm(packet)`。`reconcile` 表示结果未确认，应先按原键向执行方查询。`settled` 返回已结算事件。调用者负责身份、执行授权与外部去重。恢复只重演本地记录。五种中断及异常回执测试使用本地模拟执行方，见 [test_public224.py](test_public224.py)。研究包另含全量恢复测试。

模型包在目录中可运行 `python3 -B -m unittest test_value224 test_public224 test_theory224 test_rival224`。本轮没有调用外部模型或通用工具执行器。
