# IDDCD 3.0 Alpha 225 · 使用模型

主体源码是 [mind225.py](mind225.py) 的 `Individual225`。命令行入口是 [iddcd225.py](iddcd225.py)。[结构图](model225.md)和[数学规则](policy225.md)说明它怎样把需要、记忆、心理结构和行动连起来。

## 一次运行

在本目录用 Linux 和 CPython 3.12 运行。原生方式只用标准库和本地数据。单文件版将下列命令中的 `iddcd225.py` 换成 `IDDCD-3.0-Alpha-225.pyz` 即可。

~~~sh
python3 -B iddcd225.py example
python3 -B iddcd225.py example --graph
python3 -B iddcd225.py example --export learned.json
python3 -B iddcd225.py example --import learned.json
~~~

第一个命令运行 2,240 步。开发世界为 `pair`，种子和抽签流均为 32500031。前 1,024 步接收程序示范。撤去教师和原始标签后，1,216 步中有 149 步至少一项需要缺口达到 0.75。共开出 66 个许可窗口，59 次结算到 192 步，7 次仍在等待。这个例子用于核对运行结果。

`--json` 输出摘要。使用 `--graph` 还可读取全部窗口及最终心理结构。第 1,048 步出现一条可核对的经历。结构 8 的 192 步减负预测为 0，获准概率为 38.53%，抽签获准。第 1,239 步才得到完整 192 步回执。该段 S 为 14.58%，本次归因信用约为 +0.1361。一次信用带有抽签噪声，实际影响需另从同一经历重跑不同许可才能测量。

| 字段 | 含义 |
|---|---|
| `probabilities`、`permission`、`rights` | 事前获准概率、抽签结果、当步的 E/A/P/D/G 五权。D 还受动态筛查影响。 |
| `predicted_reduction`、`baseline` | 事前 192 步边际减负预测、个体据以计算信用的严重缺口基准。 |
| `closed12`、`closed48` | 旧版综合需要负担和信用。不能直接拿它们的数值与新 S 评分比较。 |
| `closed192` | 实际严重占比、等价组合信用、直接逆概率信用和合并的抽签组合。未结算时为 null。 |

导出只创建新文件，所选包最多两条表达式和一条待验证联系。导入会在另一个开发世界 `cycle` 以种子 32500097、抽签流 9911 运行无教师的新个体，前 768 步不授予外源决策权。个体开始时没有继承原评分或权限。两个演示世界和计分时段不同，不可由两条演示结果判断迁移效果。

## 保留状态并恢复

~~~sh
python3 -B iddcd225.py run --dir sample225 --mode adaptive225 --scene wide48 --seed 32500012 --until 1024
python3 -B iddcd225.py run --dir sample225 --mode adaptive225 --scene wide48 --seed 32500012 --until 1220
python3 -B iddcd225.py status --dir sample225 --mode adaptive225 --scene wide48 --seed 32500012
~~~

`--until` 是绝对步数。环境、主体、版本和策略保持一致才能打开原账本。使用 `demo` 时自动采用临时目录。普通命令行和 `Live225` 仍默认 `shadow`。演示 `example` 以及直接构造 `Kernel225` 或 `Individual225` 使用 `adaptive225`。纯亲验为 `native225`。旧版可通过命令行指定 `adaptive224`。单文件程序只使用原生后端。

## Python 调用

~~~python
from iddcd225 import Individual225
from world221 import World221

env = World221(32500012, "wide48")
agent = Individual225(stream=8)
for _ in range(1220):
    action = agent.decide(env.public, env.gaps)
    assert len(agent.perspectives()["six"]) == 6
    receipt = env.step(action, agent.last["tokens"])
    agent.receive(receipt)

print(agent.report225())
print(agent.trace225)
packet = agent.select225("joint")
other = Individual225(teacher_steps=0)
other.start225(packet, observe=768)
assert other.report222()["live"] == 0
~~~

`trace225` 显示刚才的版本隔离、投票、额外屏蔽和到期的 192 步结算。用 `trace224` 检查 12 步与 48 步的旧信用。`report225()` 提供累计计数。计数中的 `high_votes` 只表示紧迫时已获准且符合执行条件，不保证改变行动。亲验与外源各有十个结构名额。

## 接口边界

- `select225("flat")` 导出与 `joint` 相同的表达式但移除关系。`single` 按单条排序，`blank` 不携带表达式。`positive` 与 `all` 可超过两条，作控制使用。`start225` 与兼容入口 `start224`、`import222` 共用一次冷启动机会。
- `Live225.request()` 给出动作意图。返回 `new` 时由执行方按照唯一键执行一次，并以 `confirm(packet)` 确认。收到 `reconcile` 需按原键查明结果。收到 `settled` 表示已入账。外部执行方负责身份、权限及去重。接口仅处理本模拟协议的公开观察与回执。
- 可在源码包内执行 `python3 -BES -m unittest test_public225 test_value225`。本轮是合成环境研究原型。心理结构名称按原理论保留，不能据此推断主观体验或临床效度。
