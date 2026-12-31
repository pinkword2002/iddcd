# IDDCD 3.0 Alpha 224 · 谁能参与决策

[运行说明](model-guide224.md) · [规则与公式](policy224.md) · [反例](theory224.md) · [Mermaid 源文件](runtime224.mmd)

一个结构能准确指出旧经验可能失效，仍需回答三个问题。它能否改变这次行动？改变行动后，五类需要的总体负担是否下降？它与其他结构组合或产生后代后，还能否继续发挥作用？本版把这些问题分开计量。

~~~mermaid
flowchart TB
    env["客观环境、身体与他者"] --> cue["刺激与行动回执"]
    teacher["外部竞争模型的有限示范"]
    subgraph box["IDDCD 3.0 Alpha 224 · 广义意识容器"]
        direction TB
        subgraph U["潜意识"]
            direction TB
            motive["需要层次与自主动力<br/>生理、安全、认可、尊重、满足他人"]
            mem["亲验记录与隐式世界模型<br/>来源、有效期与情境例外"]
            net["E 存在权 · 动态心理结构网络<br/>生成、竞争、重构与淘汰"]
            develop["G 发展权 · 分化与融合<br/>后代出生前预测、后续检验与暂停"]
            motive <--> mem
            mem <--> net
            net <--> develop
        end
        subgraph P["前意识"]
            direction TB
            trans["双向编译与来源追踪"]
            activation["A 激活权 · 注意与资源分配"]
            proposal["P 提案权 · 亲验与风险筛查<br/>常规候选与互补候选"]
            trans <--> activation
            activation --> proposal
        end
        subgraph C["可察觉意识"]
            direction TB
            insight["六元情境分析与显式世界模型<br/>自我、他者、客观与主观视角"]
            judge["确信、怀疑与主动核验<br/>分别评价预测、行动、协同和发展"]
            mandate["D 决策权 · 限时投票与紧迫需要保护"]
            action["自主目标、规划与行为选择"]
            aspiration["自我实现与自我超越<br/>沿用原义，单独检验"]
            insight <--> judge
            judge --> mandate
            mandate -->|"仅调整当下的规划视图"| action
            action -.-> aspiration
        end
        service["三层共享的记忆与世界模型计算<br/>可替换语言模型接口，本轮未调用"]
        net <--> trans
        trans <--> insight
        proposal --> mandate
        motive --> action
        judge -->|"12 步与 48 步反馈"| proposal
        judge -->|"后代的实际表现"| develop
        mem <--> service
        trans <--> service
        insight <--> service
    end
    cue --> trans
    cue --> insight
    teacher -.->|"提取规则后撤去示范与原标签"| net
    action --> execute["行为执行"]
    execute --> env
    execute -->|"实际结果"| cue
    style box fill:#101316,stroke:#9aa7b6,color:#f8fafc
    style U fill:#11291e,stroke:#34d399,color:#f8fafc
    style P fill:#302511,stroke:#fbbf24,color:#f8fafc
    style C fill:#251835,stroke:#c084fc,color:#f8fafc
    classDef item fill:#171a1d,stroke:#475569,color:#f8fafc
    classDef rights fill:#102e44,stroke:#38bdf8,color:#f0f9ff
    class env,cue,teacher,motive,mem,trans,insight,judge,action,aspiration,service,execute item
    class net,develop,activation,proposal,mandate rights
~~~

## 保持不变的理论约束

[六项核心设计](definitions/IDDCD-core-designs.md)与[六元交互理论](definitions/IDDCD-six-way-interaction.md)沿用原文。图按主要功能归类。三层都容纳和运行心理结构。共享计算服务供三层调用，独立评估器放在个体外。

| 通路 | 由内向外 | 由外向内 |
|---|---|---|
| 通常 | 潜意识 → 前意识 → 可察觉意识 → 行为 | 刺激 → 可察觉意识 → 前意识 → 潜意识 |
| 直接 | 潜意识 → 可察觉意识 → 行为 | 刺激 → 可察觉意识 → 潜意识 |
| 熟练 | 潜意识 → 前意识 → 行为 | 刺激 → 前意识 → 潜意识 |

需要系统协调五类缺口与目标。动态网络维持、分化、融合及淘汰结构。事件判断、对判断的确信与怀疑、对评估机制的反思分别保留证据。**自我实现指相互关联的需要通过彼此作用同时得到满足。自我超越指获得自身原本不具备的能力。** 需要减负和后代产生都不足以单独认定这两种现象。

六元交互考察同一事件中 A 能察觉与察觉不到的部分、有意识环境与无意识环境、B 能察觉与不可察觉的部分。有意识环境由具有意识的主体构成，有意识进入并影响环境。无意识环境指不具有意识、没有意识进入且未受意识影响的客观环境。主体能否察觉不能决定环境类别。模拟中保留主体在场、离开后影响仍在等过渡信息，未观察部分可以未知。A 与 B 换位只交换主体视角。模拟中可以检查六个位置和通路的记录，关于意识及环境转化的心理学解释仍需要独立证据。

## 一条规则从出现到参与决策

| 权限 | 个体作出的判断 | 实现 |
|---|---|---|
| E 存在 | 是否保留这项结构 | 亲验池和外源池各最多 10 项，淘汰时回收状态 |
| A 激活 | 当下是否相关 | 按近期用途冲突、情境与休眠状态激活 |
| P 提案 | 能否提出暂时停用或保留旧记录的建议 | 出生后重新获得亲验信用，比较单独作用和与相反建议组合的作用 |
| D 决策 | 这次建议有无投票资格 | 代表性外源提案至多两项，按事前概率授予 12 步许可，逐步执行紧迫保护 |
| G 发展 | 是否允许它参与产生新结构 | 后代按自己的实际经历取得权限，父节点可独立暂停分化和融合 |

D 依赖 P，P 依赖 A，A 和 G 均依赖 E。一个结构可以保留和发展，即使暂时没有投票权。投票只影响规划时可以使用哪些历史记录。事实账本仍以个体实际收到的反馈为准。

## 短期价值、长期价值与协同

1. [主体](mind224.py)每步读取公开刺激与当前缺口。系统可以在有限预算中选择行动、回忆或核验。示范仅提供有限的建议标签，教师在主试验前 1,024 步结束后撤去。
2. [授权网络](rights224.py)在常规候选之外，检查单独无增量、联用时能阻止另一项错误建议的候选。两种名单都可被抽中。只有 48 步实际反馈到期后才更新相应名单的选择倾向。
3. [规划比较](routes224.py)仅在同一公开前史上比较确定性前缀。若需要另行核验、回忆或抽签，保持未判定。候选被允许、实际改变命令和减轻需要负担分别记录。
4. [信用估计](value224.py)把能证明等价的授权组合合并。所有组合产生相同历史时，边际和交互估计归零。个体只接收自己走过的路径，分别在第 12、48 步结算。第 48 步包含最初 12 步。
5. [运行内核](kernel224.py)将待结算窗口、学习状态和已确认回执一起保留。独立评估器从同一起点复制个体，比较所有授权组合并追踪 192 步。评估器的其他分支不会回流个体。

**边界。** 本版用 20 个站点的离散任务操作化心理结构。共享世界模型为内部学习的站点、路线、用途和可靠性记录。本轮原生实验不调用在线语言模型、外接生成式世界模型、LangGraph、Letta、Mem0 或外部检索服务。运行数据只支持对这套合成任务中的程序行为作判断。
