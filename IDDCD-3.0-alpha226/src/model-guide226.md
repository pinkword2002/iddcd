# 运行 IDDCD 3.0 Alpha 226

[模型主体 Individual226](mind226.py) 负责决策与学习，[命令行入口](iddcd226.py) 提供演示和持续运行。[结构图](model226.md)标出三层意识容器和时间节点的位置。[数学规则](policy226.md)说明持续时间预测、恢复证据和五项权限。[理论反例](theory226.md)说明可辨识性边界。

## 先跑一个完整样例

Linux 上用 CPython 3.12，在本目录执行。原生运行只依赖标准库和包内文件。单文件版把命令中的 iddcd226.py 换成 IDDCD-3.0-Alpha-226.pyz。

~~~sh
python3 -BES iddcd226.py example
python3 -BES iddcd226.py example --compare
python3 -BES iddcd226.py example --graph --json
~~~

固定开发世界 32600201，内部随机流 32600208，共 3,904 步。前 1,024 步分批获得 4,008 个站点级建议。训练块中有三种规则并列。个体选中的是涉及新旧两种用途的 24 步隔离，没有学到教师在复验成功时缩短至最多 6 步的条件。只凭这段经历无法唯一恢复原程序。

第 1,043 步出现撤源后的首个新冲突。第 1,065 步亲眼看到某站回到曾有的用途。第 1,066 步放行了三个旧版本。与全程禁止放行相比，直到第 1,274 步才首次选了不同的行动。无论是否放行，已经保存的事实都只能由个人真实回执改变。

| 开发样例 | 撤源后严重步数 | 在 2,880 步中与候选行动不同的步数 |
|---|---:|---:|
| adaptive226 | 41 | 0 |
| noopen226，禁止提前放行 | 43 | 1,840 |
| mute226，禁止习得时间规则决策 | 50 | 2,144 |
| prior226，只用固定时长先验 | 41 | 0 |

严重指行动后至少一项需要缺口达到 0.75。后续行动不同的次数包含早期分歧的累积效应。这里只检查功能和可重复性，不用一个世界判断总体优劣。候选的行动及付费摘要应为 `1991c265005097883b6b89fe993cdae011031267ec02acdc2f7ff18dccd60a58`。

## 连续运行

~~~sh
python3 -BES iddcd226.py run --dir sample226 --mode adaptive226 --scene wide48 --seed 32600404 --until 1024
python3 -BES iddcd226.py run --dir sample226 --mode adaptive226 --scene wide48 --seed 32600404 --until 1220
python3 -BES iddcd226.py status --dir sample226 --mode adaptive226 --scene wide48 --seed 32600404
~~~

演示命令 example、直接构造 Individual226 和 Kernel226 默认使用研究候选。常规命令 demo、run 与外部接入 Live226 保留 shadow 默认值，使用研究候选要显式指定 adaptive226。复用目录时保留其初始设置。一个目录只给同一位个体使用，不能与旧版日志混用。

## 在程序中调用

~~~python
from iddcd226 import Individual226
from world221 import World221

world = World221(32600404, "wide48")
person = Individual226(stream=8, mode="adaptive226")
for _ in range(1220):
    command = person.decide(world.public, world.gaps)
    assert len(person.perspectives()["six"]) == 6
    outcome = world.step(command, person.last["tokens"])
    person.receive(outcome)

print(person.forecasts226())
print(person.trace226)
print(person.report226())
~~~

- `forecasts226()` 列出仍在观测的冲突。五个概率按未来 1、8、24、48、96 步排列。空列表表示眼下没有开放记录。
- `trace226` 返回本次规划、普通票后的最终屏蔽与最新观测。plan.evidence 依次给出站点、策略分、证据类型、回归站数、其他旧版仍匹配的站数。分值不能当成校准过的恢复概率。
- `report226()` 返回表达式、选源、个人授权、持续时间和放行统计。`explain()` 还包含五权网络。模型保留旧版亲验、结构学习、世界模型和延迟反馈。通过 `report225()` 可查看原信用窗口。
- 禁示范使用 native226。构造 `teacher_steps=0` 也可以不设教师。多来源演示需要按约定轮换真实建议源，单独分配槽位不会自动生成不同来源。完整对照见研究包的 school226.py。
- 外部接入须由调用者按键查验行动是否已执行，只有拿到相应的权威回执才能结算。过程测试覆盖可确认的回执和重试。外部服务若无幂等键或查账能力，日志本身不能保证跨系统只执行一次。

源码包可运行 `python3 -BES -m unittest test_core226 test_theory226`。模型包不含批量实验轨迹或可选第三方依赖，历史文献链接和整机复核请用研究包。
