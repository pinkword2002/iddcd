"""配对评估。主指标为世界内逐帧五个缺口的平均值，越低越好。

固定两批种子。changed 是主试验，其余场景用同一组种子做敏感性分析。
按世界配对，不把一次模拟里的时刻当作独立样本。未据此调参。
"""
from __future__ import annotations
from dataclasses import replace
from math import sqrt
from statistics import mean, stdev

from drive131 import require
from kernel131 import K, N, POLICIES, ROUTES, Frame, Kernel
from world131 import (HORIZON, LAYOUTS, PHASES, SCENARIOS, SPAN, Tape, World,
                      checkpoint, play, summarize)

SEEDS = (1310701, 1311701)
COUNT = 48
PRIMARY = "full"
MONITOR = ("full", "no_memory", "single", "instant", "greedy")
STATS = ("avg_gap", "hit", "motors", "utilized", "lost")


def paired(x, y):
    values = [i-j for i, j in zip(x, y, strict=True)]
    m = mean(values)
    err = (1.96+2.38/(len(x)-1))*stdev(values)/sqrt(len(x))
    return dict(delta=m, approx95=[m-err, m+err],
                worlds_better=sum(d < -1.e-12 for d in values),
                tied=sum(abs(d) <= 1.e-12 for d in values))


def frozen_test(agent, book):
    """隔离地读取已学记忆，强制每个需要依次为唯一缺口，不再更新配方。
    穷举训练未见的五种首布局与五种末布局，每种需要 25 项。只算动作效果。
    这是在实验装置里定向询问已有技能，和自主选目标的主试验分开。
    """
    score = 0
    for j in range(N):
        for a in LAYOUTS[1:]:
            p = Kernel(agent.seed, agent.mode)
            p.u.book = [replace(x) for x in agent.u.book]
            p.u.deficit = [float(i == j) for i in range(N)]
            p.u.activation = [1.]*N
            frame = Frame(0, a, tuple(range(N)), (0.,)*N, (1.,)*N, True)
            motor, _ = p.step(frame)
            start = a[motor.key]
            for b in LAYOUTS[1:]:
                # 第二个符号没有新的可选动作，仍通过真实内核执行。
                branch = Kernel(agent.seed, agent.mode)
                branch.active = replace(p.active)
                branch.ledger = replace(p.ledger)
                branch.clock, branch.serial = p.clock, p.serial
                branch.u.deficit = p.u.deficit[:]
                branch.u.activation = p.u.activation[:]
                branch.u.drive = p.u.drive[:]
                end, _ = branch.step(replace(frame, tick=1, layout=b))
                score += (book[K*start+b[end.key]] == j)
    return score/(N*(len(LAYOUTS)-1)**2)


def run_one(tape, mode):
    agent = Kernel(tape.seed + 13331, mode)
    world = World(tape)
    out = {}
    rows = []
    probe = tape.scenario == "changed" and mode in ("full", "raw_keys")
    if probe:
        out["pre"] = frozen_test(agent, tape.books[0])
    for i, phase in enumerate(PHASES):
        part = list(play(agent, world, SPAN))
        rows.extend(part)
        out[phase] = summarize(part)
        if probe and i == 0:
            out["trained"] = frozen_test(agent, tape.books[0])
        if probe and i == 1:
            out["changed"] = frozen_test(agent, tape.books[1])
        if probe and i == 3:
            out["relearned"] = frozen_test(agent, tape.books[1])
    checkpoint(agent, world)
    out["all"] = summarize(rows)
    out["routes"] = agent.routes
    out["switches"] = agent.u.switches
    out["pending"] = len(agent.pending)
    out["decisions"] = tuple((r["goal"], r["motor"]["key"]) if r["motor"] else None
                             for r in rows)
    return out


def suite(scenario, seeds):
    modes = tuple(m for m in POLICIES if m!="anticipate") if scenario == "changed" else MONITOR
    runs = {mode:[] for mode in modes}
    for seed in seeds:
        tape = Tape(seed, scenario, HORIZON)
        for mode in modes:
            runs[mode].append(run_one(tape, mode))
    ref = runs[PRIMARY]
    results = {}
    for mode, values in runs.items():
        phases = {p:{v:mean(r[p][v] for r in values) for v in STATS}
                  for p in (*PHASES, "all")}
        phases["paired"] = paired([r["all"]["avg_gap"] for r in ref],
                                  [r["all"]["avg_gap"] for r in values])
        phases["identical_sequences"] = sum(a["decisions"] == b["decisions"]
                                            for a, b in zip(ref, values))
        phases["route_total"] = {k:sum(r["routes"][k] for r in values) for k in ROUTES}
        phases["switches"] = mean(r["switches"] for r in values)
        phases["pending"] = mean(r["pending"] for r in values)
        if "pre" in values[0]:
            phases["frozen"] = {k:mean(r[k] for r in values)
                                for k in ("pre", "trained", "changed", "relearned")}
        results[mode] = phases
    require(min(results["full"]["route_total"].values()) > 0, "unvisited route")
    return results


def benchmark(count=COUNT):
    require(count >= 2)
    batches = [range(s, s+count) for s in SEEDS]
    by_batch = [suite("changed", seeds) for seeds in batches]
    combined = {}
    for mode in by_batch[0]:
        copies = [s[mode] for s in by_batch]
        combined[mode] = {k:mean(c["all"][k] for c in copies) for k in STATS}
        combined[mode]["same_sequences"] = sum(c["identical_sequences"] for c in copies)
        if "frozen" in copies[0]:
            combined[mode]["frozen"] = {k:mean(c["frozen"][k] for c in copies)
                                        for k in copies[0]["frozen"]}
    # 同种子合并，不将不同场景当作额外独立重复。
    all_seeds = [s for b in batches for s in b]
    return dict(seeds=SEEDS, per_batch=count, steps=HORIZON, changed=by_batch,
                summary=combined, sensitivity={s:suite(s, all_seeds) for s in SCENARIOS[1:]})


def bridge():
    """同一内核隔离注入。每个读出全新主体。实验装置暂缓行动，最后才给执行机会。
    仅第一项需要缺口为一，激活直接固定为指定脉冲，故新动力恰等于输入。
    此处没有受试者，也没有用分配读数训练或驱动智能体。
    """
    from ident131 import LABELS, KAPPA, histories, predict
    results = {}
    for name, delta in zip(LABELS, predict()):
        pair = []
        for seq in histories(name):
            agent = Kernel()
            for pulse in seq:
                agent.u.deficit = [1.]+[0.]*(N-1)
                agent.u.activation = [pulse]+[0.]*(N-1)
                g = agent.u.integrate(agent.law)
            frame = Frame(0, tuple(range(K)), tuple(range(N)), (0.,)*N,(0.,)*N,True)
            motor, route = agent._select(frame,g,True,frame.layout)
            m = sum(agent.u.drive)
            pair.append(dict(drive=m, state=agent.u.drive, new_input=sum(g), acted=bool(motor),
                             route=route, signed_readout=-.12+KAPPA*m))
        gap = pair[0]["drive"]-pair[1]["drive"]
        require(abs(gap-delta)<1e-12, "theory–engine discrepancy")
        results[name] = dict(spaced=pair[0], packed=pair[1], delta=gap,
                             delta_readout=pair[0]["signed_readout"]-pair[1]["signed_readout"],
                             delta_action=int(pair[0]["acted"])-int(pair[1]["acted"]))
    return results


class Scheduled(Kernel):
    """仅用于配对对照。外部装置在参照主体曾经启动的帧给予行动机会。"""
    def __init__(self, seed, mode, starts):
        super().__init__(seed, mode)
        self.starts = starts

    def initiates(self, g):
        return self.clock in self.starts and max(g)>0


def fixed_opportunities(count=64):
    """观察首轮后追加，另取种子。干预行动时机，比较相同努力下的目标排序。
    共同的行动时间表由 full 产生，含参照策略的信息。只有无时机约束的版本自主决定何时启动。
    """
    origin=1312701
    output=dict(first_seed=origin, worlds=count, comparison={})
    for scenario in ("changed","pulsed","stress"):
        views={k:[] for k in ("full","greedy","anticipate","fixed_greedy","fixed_anticipate")}
        for seed in range(origin,origin+count):
            tape=Tape(seed,scenario,HORIZON)
            starts=None
            for label,records in views.items():
                mode=label.removeprefix("fixed_")
                agent=(Scheduled(seed+13331,mode,starts) if label.startswith("fixed_") else
                       Kernel(seed+13331,mode))
                world=World(tape)
                rows=list(play(agent,world,HORIZON))
                agent.audit()
                schedule=frozenset(r["t"] for r in rows if r["motor"] and not r["motor"]["part"])
                if label=="full":
                    starts=schedule
                if label.startswith("fixed_"):
                    require(schedule==starts,"mismatched initiation times")
                records.append(summarize(rows))
        metrics={}
        for mode, values in views.items():
            metrics[mode]={k:mean(r[k] for r in values) for k in STATS}
            metrics[mode]["vs_full"]=paired([r["avg_gap"] for r in values],
                                            [r["avg_gap"] for r in views["full"]])
        output["comparison"][scenario]=metrics
    return output
