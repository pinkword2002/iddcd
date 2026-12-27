"""封闭的二步配方环境及外部评价器。世界只看到 Motor，主体只看到 Frame。

阶段按固定时钟推进，不以主体是否取得成功为条件。对同一世界种子，
所有策略共用相同的需求冲击、布局、设备在线状态、延迟和丢包时间表。
"""
from __future__ import annotations
import heapq
import json
from dataclasses import asdict, dataclass
from itertools import permutations
from random import Random

from drive131 import NEEDS, require
from kernel131 import EMPTY, K, LOST, N, OPTIONS, PRICE, Frame, Kernel, Motor, Receipt

SPAN = 128
HORIZON = SPAN*4
PHASES = ("acquire", "layout", "remap", "maintain")
SCENARIOS = ("changed", "stable", "stress", "pulsed")
LAYOUTS = tuple(permutations(range(K)))
LEGENDS = tuple(permutations(range(N)))


@dataclass(frozen=True, slots=True)
class Conditions:
    layout: tuple
    legend: tuple
    demand: tuple
    cues: tuple
    online: bool
    delay: int
    lost: bool


class Tape:
    def __init__(self, seed, scenario, length):
        require(scenario in SCENARIOS and type(seed) is int and type(length) is int
                and length > 0, "world specification")
        self.seed, self.scenario = seed, scenario
        hidden = Random(131_000_003+seed)
        first = list(range(N)) + [EMPTY]*(OPTIONS-N)
        hidden.shuffle(first)
        second = first.copy()
        while any(i == j and i >= 0 for i, j in zip(first, second)):
            hidden.shuffle(second)
        self.books = tuple(first), tuple(second)
        # 用独立随机流生成可观察部分。设备转换时改变键位，不改变符号含义。
        rng = Random(51_000_001+seed)
        self.rows = []
        hot = -1
        for t in range(length):
            if t % 24 == 0:
                hot = (hot+rng.randrange(1, N)) % N
            high = (hot+1+rng.randrange(N-1)) % N
            drift = tuple(.010+.010*rng.random()+.050*(i == hot) for i in range(N))
            cues = tuple(.27+.42*rng.random()+.30*(i == high) for i in range(N))
            if scenario == "pulsed":
                # 低负荷及间歇线索。在经常耗尽资源的原场景，启停门限很少发挥作用。
                drift = tuple(.48*v for v in drift)
                if t % 12 >= 5:
                    cues = tuple(.1*x for x in cues)
            layout = rng.choice(LAYOUTS[1:])
            if t < SPAN:
                layout = LAYOUTS[0]
            legend = rng.choice(LEGENDS)
            working, delay, loss = rng.random(), rng.random(), rng.random()
            stress = scenario == "stress"
            self.rows.append(Conditions(layout, legend, drift, cues, working >= (.3 if stress else .08),
                                        1+int(delay*(11 if stress else 5)), loss < (.23 if stress else .04)))

    def book(self, tick):
        return self.books[int(self.scenario != "stable" and tick >= 2*SPAN)]


class World:
    def __init__(self, tape):
        self.tape, self.clock, self.first, self.inbox = tape, 0, None, []

    def observe(self):
        b = self.tape.rows[self.clock]
        received = []
        while self.inbox and self.inbox[0][0] <= self.clock:
            _, ticket, slot = heapq.heappop(self.inbox)
            received.append(Receipt(ticket, slot))
        return Frame(self.clock, b.layout, b.legend, b.demand, b.cues, b.online,
                     tuple(received))

    def accept(self, motor):
        t = self.clock
        b = self.tape.rows[t]
        if motor is not None:
            require(type(motor) is Motor and type(motor.key) is int and 0 <= motor.key < K
                    and motor.ticket > 0, "invalid motor")
            symbol = b.layout[motor.key]
            if self.first is None:
                require(motor.part == 0, "missing first symbol")
                self.first = [motor.ticket, symbol]
            else:
                require(motor.part == 1 and self.first[0] == motor.ticket, "wrong continuation")
                code = K*self.first[1]+symbol
                effect = self.tape.book(t)[code]
                slot = LOST if b.lost else EMPTY if effect == EMPTY else b.legend.index(effect)
                heapq.heappush(self.inbox, (t+b.delay, motor.ticket, slot))
                self.first = None
        else:
            require(self.first is None, "interrupted sequence")
        self.clock += 1

    def snapshot(self):
        return dict(seed=self.tape.seed, scenario=self.tape.scenario, clock=self.clock,
                    first=self.first and self.first.copy(), inbox=[list(x) for x in self.inbox])

    @classmethod
    def restore(cls, data, remaining):
        require(type(data["clock"]) is int and 0 <= data["clock"] <= 1000000,
                "invalid checkpoint horizon")
        obj = cls(Tape(data["seed"], data["scenario"], data["clock"]+remaining))
        obj.clock = data["clock"]
        obj.first = data["first"] and list(data["first"])
        obj.inbox = [tuple(x) for x in data["inbox"]]
        heapq.heapify(obj.inbox)
        return obj


def checkpoint(agent, world):
    require(agent.clock == world.clock and (agent.active is None) == (world.first is None),
            "clock or sequence mismatch")
    if agent.active:
        require(agent.active.ticket == world.first[0], "active ticket")
    ids = [x[1] for x in world.inbox]
    require(len(set(ids)) == len(ids) and set(ids) == set(agent.pending), "outstanding tickets")
    require(all(world.clock<=t<=world.clock+10 and LOST<=slot<N
                for t,ticket,slot in world.inbox), "invalid feedback event")
    return dict(version="IDDCD-131.1", agent=agent.snapshot(), world=world.snapshot())


def resume(obj, steps):
    require(obj["version"] == "IDDCD-131.1", "version")
    pair = Kernel.restore(obj["agent"]), World.restore(obj["world"], steps)
    checkpoint(*pair)
    return pair


def play(agent, world, steps):
    """评价器在主体完成选择后读取日志，决策没有机会读到评价指标。"""
    require(steps >= 0 and world.clock+steps <= len(world.tape.rows), "horizon")
    for _ in range(steps):
        require(agent.clock == world.clock, "clock")
        frame = world.observe()
        motor, row = agent.step(frame)
        world.accept(motor)
        row["motor"] = asdict(motor) if motor else None
        row["layout"] = list(frame.layout)
        row["p_online"] = frame.online and agent.mode != "manual"
        yield row


def summarize(rows):
    events = [e for r in rows for e in r["events"]]
    known = [e for e in events if e["outcome"] != LOST]
    hits = sum(e["goal"] == e["outcome"] for e in known)
    moves = sum(r["motor"] is not None for r in rows)
    return dict(ticks=len(rows), avg_gap=sum(r["deficit"] for r in rows)/len(rows),
                hit=hits/len(known) if known else None, observed=len(known),
                lost=len(events)-len(known), motors=moves, efforts=moves*PRICE,
                utilized=sum(e["used"] for e in events), corrected=sum(
                    e["prior"] >= EMPTY and e["outcome"] != e["prior"] for e in known))


def exercise(tape, mode, seed, steps=HORIZON):
    agent, world = Kernel(seed, mode), World(tape)
    rows = list(play(agent, world, steps))
    result = {p:summarize(rows[i*SPAN:(i+1)*SPAN]) for i, p in enumerate(PHASES)
              if i*SPAN < steps}
    result["all"] = summarize(rows)
    result["routes"] = agent.routes
    result["switches"] = agent.u.switches
    result["pending"] = len(agent.pending)
    return result


def demo(steps, seed, scenario="changed", mode="full", saved=None, trace=False):
    require(1 <= steps <= 100000, "steps ∈ [1,100000]")
    if saved is None:
        agent, world = Kernel(seed+13331, mode), World(Tape(seed, scenario, steps))
    else:
        agent, world = resume(saved, steps)
    rows = []
    for line in play(agent, world, steps):
        if trace:
            print(json.dumps(line, ensure_ascii=False, separators=(",", ":")))
        rows.append(line)
    report = dict(window=summarize(rows), policy=agent.mode, scenario=world.tape.scenario,
                  world_seed=world.tape.seed, clock=agent.clock, routes_total=agent.routes,
                  ledger=asdict(agent.ledger), current_gap=dict(zip(NEEDS, agent.u.deficit)),
                  previous_goal=NEEDS[agent.u.goal] if agent.u.goal >= 0 else None,
                  switches_total=agent.u.switches, pending=len(agent.pending))
    return report, checkpoint(agent, world)
