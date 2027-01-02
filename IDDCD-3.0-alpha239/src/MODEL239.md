# IDDCD 3.0 Alpha 239 · 原生模型

用 Linux 和 CPython 3.12 直接运行。原生算法只依赖标准库。仓库内带有较早版本的重放资产和相应来源说明。

~~~bash
python3 -BES iddcd239.py example
python3 -BES iddcd239.py example --policy rule227 --json
python3 -BES pack239.py verify
~~~

独立应用可以用 `python3 -BIS IDDCD-3.0-Alpha-239.pyz example`。固定开发示例共 2,240 步，撤去示范后有 1,216 步，发生 13 次改道和 191 个严重缺口步。它只用来确认本机运行一致。科学结论请看研究包内的 Alpha-239-notes.md。

## 找到模型主体

|用途|文件与接口|
|---|---|
|直接阅读主体|[mind239.py](mind239.py) 中的 Individual239，继承 [mind227.py](mind227.py)|
|运行和恢复|[kernel239.py](kernel239.py) 中的 Kernel239、Live239|
|比较、预报和紧迫保护|[choice228.py](choice228.py)、[forecast229.py](forecast229.py)、[guard230.py](guard230.py)|
|选择性继承、结构分化、计算预算|[inherit231.py](inherit231.py)、[prior231.py](prior231.py)、[nodes232.py](nodes232.py)、[budget233.py](budget233.py)|
|外部判读、世界推演、公开证词|[words234.py](words234.py)、[world235.py](world235.py)、[social236.py](social236.py)|
|旧内核|沿用 213–227 和 [prev212.py](prev212.py)，包含需要、三层加工、选择、学习与原生记忆|
|用户定义|[长期保留的六项设计](definitions/IDDCD-core-designs.md)、[六元交互理论](definitions/IDDCD-six-way-interaction.md)|

~~~mermaid
flowchart TB
  subgraph A["广义意识容器"]
    subgraph U["潜意识"]
      Needs["需要层次与心理动力"] <--> Graph["结构网络与版本经验"]
      Graph <--> Imp["隐式地图与信任"]
    end
    subgraph P["前意识"]
      Trans["双向编译 · 可接语言判读"] <--> Gate["注意、预算与候选"]
    end
    subgraph C["可察觉意识"]
      F["主动整合与六元情境"] <--> W["世界模型与备选推演"]
      W <--> M["确信、怀疑与核验"]
      M <--> D["自主目标、授权与反思"]
    end
    Graph <--> Trans
    Gate <--> F
    Graph <--> F
    Imp <--> W
    D --> Graph
  end
  Public["公开刺激与行动反馈"] --> Trans
  Public --> F
  D --> X["行为执行"]
  Gate --> X
  X --> Public
~~~

## 编程接口

~~~python
from mind239 import Individual239
from words234 import packet, simple

subject = Individual239(stream=714, mode="adaptive239", world_kind="dual")
# 在循环中传入当期公开 Percept212 和五项缺口的元组。
# action = subject.decide(observation, gaps)
# subject.receive(receipt)  # 匹配这一动作的真实 Receipt212
# print(subject.trace239, subject.report239())
~~~

研究类默认 adaptive239。切换 world_kind 为 single 可禁用后备推演，其他地图和个体记忆保持不变。受信任的本地编译器实现单输入字符串、单输出 Y、N、U、C，分别为确认、取代、未定、冲突。只有 question239() 返回当前问题时才能传入对应的直接证词。对于外部模型，先在进程外判读，再传递内容摘要和单个合法代号。不可运行模型输出的代码。来源认证由调用方负责。journal 模式请用 Kernel239.issue_with_testimony(question, sequence, digest, code)，将确认后的证词和行动放入同一事务。单独的文本摘要不能证明说话者身份。使用中断恢复时保持版本、模式、种子与目录不变。

~~~bash
python3 -BES iddcd239.py run --dir /tmp/iddcd239-sample --mode adaptive239 --scene pulses --seed 33890294 --until 1050
python3 -BES iddcd239.py run --dir /tmp/iddcd239-sample --mode adaptive239 --scene pulses --seed 33890294 --until 1150
~~~

同一目录仅供该示例使用。日常 demo、run 和 Live239 默认 shadow。切勿把运行前的强制改道接口用于普通控制。运行中只有实际行动的回执会进入记忆。对照分支只供实验评分。候选控制器接受有限范围内的替换，不含任何商业或开源大模型权重。
