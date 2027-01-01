# IDDCD 3.0 Alpha 225 · 一条建议怎样影响行动

心理结构存在于广义意识容器内的三个层次。以一次补给为例，站点昨天能满足安全需要，今天可能已经改变用途。**给新建议投票权**与**让旧记录重新参与规划**分开控制。即使暂停一条建议，个体仍能继续隔离它原先拦住的那条旧记录。个人亲验才会改写实际用途。

```mermaid
flowchart TB
    env["外部环境与其他个体"] --> cue["刺激与实际行动回执"]
    shared["短期示范或外来表达式与待验关系"]
    subgraph box["IDDCD 3.0 Alpha 225 · 广义意识容器"]
        direction TB
        subgraph U["潜意识"]
            direction TB
            need["需要层次与心理动力<br/>生理、安全、认可、尊重、满足他人"]
            book["个人事实账本与隐式世界模型<br/>地点、用途、亲验时刻"]
            guard["过期嫌疑与版本隔离<br/>确认、替换、限时解除"]
            net["E 存在权 · 动态心理结构网络<br/>生成、竞争、协同、重构与淘汰"]
            grow["G 发展权 · 分化、融合与联合继承<br/>新结构重新取证"]
            need <--> book
            book --> guard
            book <--> net
            net <--> grow
        end
        subgraph P["前意识"]
            direction TB
            code["双向编译、检索与来源追踪"]
            active["A 激活权 · 注意竞争与资源分配"]
            offer["P 提案权 · 常规与互补候选<br/>本地证据合格后方可联用"]
            code <--> active
            active --> offer
        end
        subgraph C["可察觉意识"]
            direction TB
            focus["容纳与整合 · 六元情境分析<br/>显式世界模型与主动推演"]
            review["确信、怀疑、核验与反思<br/>分别评价预测、行为、协同及发展"]
            grant["D 决策权 · 12 步许可<br/>长期价值预测与紧迫性筛查"]
            choose["整合可用经验、选择目标与规划行动"]
            goals["自我实现与自我超越<br/>保留原义，另行验证"]
            focus <--> review
            review --> grant
            grant --> choose
            choose -.-> goals
        end
        compute["三层共享记忆与世界模型计算<br/>保留可替换的语言模型与世界模型接口"]
        net <--> code
        code <--> focus
        offer --> grant
        guard -->|"只控制规划可见性"| choose
        need --> choose
        review -->|"12、48、192 步真实回执"| net
        book <--> compute
        code <--> compute
        focus <--> compute
    end
    cue --> code
    cue --> focus
    shared -.->|"不传信用和权限"| net
    choose --> act["行为执行"]
    act --> env
    act --> cue
    style box fill:#101316,stroke:#9aa7b6,color:#f8fafc
    style U fill:#11291e,stroke:#34d399,color:#f8fafc
    style P fill:#302511,stroke:#fbbf24,color:#f8fafc
    style C fill:#251835,stroke:#c084fc,color:#f8fafc
    classDef item fill:#171a1d,stroke:#475569,color:#f8fafc
    classDef rights fill:#102e44,stroke:#38bdf8,color:#f0f9ff
    class env,cue,shared,need,book,code,focus,review,choose,goals,act,compute item
    class net,grow,active,offer,grant rights
    style guard fill:#3f251d,stroke:#fb923c,color:#fff7ed
```

图中箭头表示功能依赖。三层共享计算服务，界面与层次分别描述。一次运行可按以下任一路径传递信息。

| 类型 | 由内向外 | 由外向内 |
|---|---|---|
| 通常 | 潜意识 → 前意识 → 可察觉意识 → 行为 | 刺激 → 可察觉意识 → 前意识 → 潜意识 |
| 直接 | 潜意识 → 可察觉意识 → 行为 | 刺激 → 可察觉意识 → 潜意识 |
| 熟练或自动 | 潜意识 → 前意识 → 行为 | 刺激 → 前意识 → 潜意识 |

## 六项设计与六元交互

[六项核心设计的原文](definitions/IDDCD-core-designs.md)继续保留，分别涉及广义意识容器，三层与六通路，需要驱动，动态心理结构网络，确信度、怀疑与知识修正，自我实现与自我超越。**自我实现指相互关联的需要通过彼此作用同时得到满足。自我超越指获得自身原本不具备的能力。** 本轮只测个体在合成世界的决策效果。不能据此认定出现了新能力、主观意识或上述两种发展。

[六元交互理论的原文](definitions/IDDCD-six-way-interaction.md)把同一事件置于以下六个角度中观察。

| 个体 A | 环境 | 个体 B |
|---|---|---|
| ① A 个体可察觉到的 | ③ 有意识环境 | ⑤ B 个体可察觉到的 |
| ② A 个体察觉不到的 | ④ 无意识环境 | ⑥ B 个体不可察觉到的 |

③ 指由具有意识的主体构成，有意识进入并受到意识影响的环境。④ 指不具有意识的客观环境，没有意识进入，也未被意识影响。环境属性与个体能否察觉分别判断。跟踪进入、作用、离开和残留影响，证据不足可暂记未知。交换 A、B 时仅交换主体视角。工程上按回执记录六个位置和通路，未把私有环境真值交给行动主体。

## 代码落点

- [主体](mind225.py)维护三个层次的运行状态。[版本表](expiry225.py)跟踪站点、用途和最后实测时刻，重新亲验不会继承旧版本的隔离标签。
- [筛查](rights225.py)与[规划](gate225.py)分开处理许可、预测错误和临时屏蔽。D ⇒ P ⇒ A ⇒ E，G ⇒ E。建议获准后还要通过当步筛查。即使没有实际投票，预演与后续学习也可能改变。
- [延迟学习](value225.py)只用个体走过的路径。外部评估器可以离线枚举从同一历史分出的路径。公式见[决策规则](policy225.md)。
- [联合继承](joint225.py)接受表达式与一条可选关系，不接收原权限、标签和得分。[运行内核](kernel225.py)负责登记、恢复与重放。
- 主试验使用内置站点世界模型及本地程序示范。可替换的语言模型与世界模型在图中保留接口位置。未调用在线语言模型、外接生成式世界模型或外部检索增强生成服务。LangGraph、Mem0、Letta Code 仅在独立兼容性测试中连接。
