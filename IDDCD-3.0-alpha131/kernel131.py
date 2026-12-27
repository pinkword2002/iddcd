"""三层共享内核。主体只能接收 Frame、发出一个 Motor 或等待。无文件、网络、环境指针。

公开布局 layout[key] = symbol。每条二步动作的终结帧附带公开回执图例
legend[slot] = need。回执可延后，故绑定到发出时的图例。账本与事件队列
属于执行条件。U/P/C 是可计算分工，不从这些名称推断体验。
"""
from __future__ import annotations
from dataclasses import asdict, dataclass, field
from random import Random

from drive131 import MIXED, NEEDS, SINGLE, require, unit

N = len(NEEDS)
K = 3                           # 3 个可见符号，两步产生 9 个可试组合
OPTIONS = K*K
UNKNOWN, LOST, EMPTY = -3, -2, -1
CAP, PRICE, SUPPLY = 8, 2, .72
POLICIES = ("full", "no_memory", "raw_keys", "random_goal", "single",
            "instant", "no_link", "greedy", "manual", "no_routine", "anticipate")
ROUTES = ("I1", "I2", "I3", "O1", "O2", "O3")


@dataclass(frozen=True, slots=True)
class Receipt:
    ticket: int
    slot: int


@dataclass(frozen=True, slots=True)
class Frame:
    tick: int
    layout: tuple[int, ...]
    legend: tuple[int, ...]
    demand: tuple[float, ...]
    cues: tuple[float, ...]
    online: bool
    receipts: tuple[Receipt, ...] = ()

    def validate(self):
        require(type(self.tick) is int and self.tick >= 0 and type(self.online) is bool,
                "clock / P")
        for a, n in ((self.layout, K), (self.legend, N)):
            require(len(a) == n and all(type(v) is int for v in a)
                    and sorted(a) == list(range(n)), "invalid legend")
        for a in (self.demand, self.cues):
            require(len(a) == N and all(map(unit, a)), "sensory vector")
        for r in self.receipts:
            require(type(r.ticket) is int and r.ticket > 0
                    and type(r.slot) is int and LOST <= r.slot < N, "receipt")


@dataclass(frozen=True, slots=True)
class Motor:
    ticket: int
    part: int
    key: int


@dataclass
class Ledger:
    free: int = CAP
    reserved: int = 0
    spent: int = 0
    restored: int = 0

    def recover(self):
        income = min(1, CAP-self.free-self.reserved)
        self.restored += income
        self.free += income

    def start(self):
        require(self.reserved == 0 and self.free >= 2*PRICE, "funding")
        self.free -= 2*PRICE
        self.reserved = PRICE
        self.spent += PRICE

    def finish(self):
        require(self.reserved == PRICE, "reservation")
        self.spent += self.reserved
        self.reserved = 0

    def audit(self, active):
        require(all(type(v) is int and v >= 0 for v in
                    (self.free, self.reserved, self.spent, self.restored)), "ledger")
        require(self.reserved == PRICE*active and self.free+self.reserved <= CAP
                and CAP+self.restored == self.free+self.reserved+self.spent, "conservation")


@dataclass
class Trace:
    output: int = UNKNOWN
    streak: int = 0
    ticket: int = 0
    attempts: int = 0

    def observe(self, ticket, output):
        # 只更新关于配方的推断。真实到达的供给即使过时也会生效一次。
        if ticket <= self.ticket or output == LOST:
            return
        self.streak = self.streak+1 if output == self.output else 1
        self.output, self.ticket = output, ticket


@dataclass
class U:
    deficit: list = field(default_factory=lambda: [.36]*N)
    activation: list = field(default_factory=lambda: [0.]*N)
    drive: list = field(default_factory=lambda: [0., 0.])
    book: list = field(default_factory=lambda: [Trace() for _ in range(OPTIONS)])
    goal: int = EMPTY
    switches: int = 0

    def tick(self, frame, law):
        self.deficit = [min(1., x+y) for x, y in zip(self.deficit, frame.demand)]
        self.activation = [.65*a+.35*x for a, x in zip(self.activation, frame.cues)]
        return self.integrate(law)

    def integrate(self, law):
        """可在独立仪器中固定 d,a，跳过环境反馈和线索滤波。"""
        state, g = law.step(self.drive, self.deficit, self.activation)
        self.drive = list(state)
        return g

    def known(self, need):
        matches = [k for k, v in enumerate(self.book) if v.output == need]
        return max(matches, key=lambda k: self.book[k].ticket, default=None)

    def priorities(self, g, mode, rng):
        # 软性相邻影响是工程假设。类别一直保留，优先级可以交错。
        if mode == "greedy":
            return self.deficit.copy()
        if mode == "random_goal":
            return [rng.random() if v > 0 else 0. for v in g]
        return [v*(1+.25*(.5-self.deficit[j-1]) if j and mode != "no_link" else 1.)
                for j, v in enumerate(g)]

    def propose(self, goal, busy, order, mode):
        choice = self.known(goal)
        if choice is not None:
            return choice, True
        if mode == "no_memory":
            return order[0], False
        # 未知时先试未用组合，再复查最早得到的证据。没有查阅环境配方。
        def rank(k):
            z = self.book[k]
            return (k in busy, z.output != UNKNOWN, z.ticket, z.attempts)
        return min(order, key=rank), False


@dataclass
class P:
    @staticmethod
    def motor(symbol, layout):
        return layout.index(symbol)

    @staticmethod
    def outcome(slot, legend):
        return slot if slot < 0 else legend[slot]


@dataclass
class C:
    # 两个工作位。内容是指向 U 的结构引用及本次动作计划，另存当前焦点。
    workspace: list = field(default_factory=list)
    focus: int = EMPTY
    last_read: list = field(default_factory=list)

    def inspect(self, receipt):
        self.last_read = [receipt.ticket, receipt.slot]
        return receipt.slot

    def translate(self, symbol, layout):
        # P 不可用时用顺序检索完成补偿。
        return next(i for i, x in enumerate(layout) if x == symbol)

    def direct(self, slot, legend):
        if slot < 0:
            return slot
        return next(x for i, x in enumerate(legend) if i == slot)

    def choose(self, proposals, mode):
        self.workspace = proposals[:2]
        def expected(p):
            j, code, key, value, known = p
            return value*(1. if known or mode in ("random_goal", "greedy") else .82)
        winner = max(self.workspace, key=expected)
        self.focus = winner[0]
        return winner


@dataclass
class Plan:
    ticket: int
    goal: int
    code: int
    routine: bool
    legend: list = field(default_factory=list)


class Kernel:
    """step 是唯一输入边界。每帧先收已到的反馈，再产生本帧动作。"""
    def __init__(self, seed=131, mode="full"):
        require(type(seed) is int and mode in POLICIES, "seed / policy")
        self.mode, self.seed = mode, seed
        self.law = SINGLE if mode == "single" else MIXED
        self.u, self.p, self.c = U(), P(), C()
        self.clock = self.serial = 0
        self.ledger = Ledger()
        self.active = None
        self.pending = {}
        self.routes = dict.fromkeys(ROUTES, 0)
        self.ignored = 0

    def _feedback(self, frame, p_ok):
        log = []
        for r in sorted(frame.receipts, key=lambda x: x.ticket):
            plan = self.pending.pop(r.ticket, None)
            if plan is None:
                self.ignored += 1
                continue
            if not p_ok:
                route = "I3"
                actual = self.c.direct(self.c.inspect(r), plan.legend)
            elif plan.routine:
                route = "I2"
                actual = self.p.outcome(r.slot, plan.legend)
            else:
                route = "I1"
                actual = self.p.outcome(self.c.inspect(r), plan.legend)
            self.routes[route] += 1
            before = self.u.book[plan.code].output
            if self.mode != "no_memory":
                self.u.book[plan.code].observe(r.ticket, actual)
            gain = 0.
            if actual >= 0:
                gain = min(self.u.deficit[actual], SUPPLY)
                self.u.deficit[actual] -= gain
            log.append(dict(ticket=r.ticket, route=route, goal=plan.goal, code=plan.code,
                            prior=before, outcome=actual, used=gain))
        return log

    def _select(self, frame, g, p_ok, layout):
        if self.ledger.free < 2*PRICE:
            return None, "budget"
        if not self.initiates(g):
            return None, "wait"
        rng = Random(self.seed + 1000003*frame.tick)
        priority = self.u.priorities(g, self.mode, rng)
        if self.mode == "anticipate":
            # 追加策略。只用过去连中至少两次的配方预估在途供给，不读是否真的丢失。
            # 不提前改变真实缺口、动力或账本，发生意外时也不取消另一笔真实回执。
            forecast = self.u.deficit.copy()
            for outstanding in self.pending.values():
                history = self.u.book[outstanding.code]
                if history.streak >= 2 and history.output >= 0:
                    j = history.output
                    forecast[j] = max(0., forecast[j]-SUPPLY)
            adjusted = [v*f/d if d else 0. for v,f,d in
                        zip(priority,forecast,self.u.deficit)]
            if max(adjusted)>0:
                priority = adjusted
        busy = {a.code for a in self.pending.values()}
        order = list(range(OPTIONS))
        rng.shuffle(order)
        goals = sorted((j for j, x in enumerate(priority) if x > 0),
                       key=lambda j: -priority[j])
        proposals = []
        for j in goals[:2]:
            code, learned = self.u.propose(j, busy, order, self.mode)
            symbol = code//K
            key = self.p.motor(symbol, layout) if p_ok else self.c.translate(symbol, layout)
            proposals.append([j, code, key, priority[j], learned])
            if len(proposals) == 1 and p_ok and learned and self.mode != "no_routine" \
                    and self.u.book[code].streak >= 2:
                break
        routine = (p_ok and self.mode != "no_routine" and proposals[0][-1]
                   and self.u.book[proposals[0][1]].streak >= 2)
        goal, code, key, _, _ = proposals[0] if routine else self.c.choose(proposals, self.mode)
        if self.u.goal >= 0 and self.u.goal != goal:
            self.u.switches += 1
        self.u.goal = goal
        self.ledger.start()
        self.serial += 1
        if self.mode != "no_memory":
            self.u.book[code].attempts += 1
        self.active = Plan(self.serial, goal, code, routine)
        return Motor(self.serial, 0, key), ("O3" if routine else "O1" if p_ok else "O2")

    def initiates(self, g):
        """假设有空闲的执行权与足额资源。另有新目标方向条件。"""
        strength = sum(self.u.drive)
        ready = (max(self.u.deficit) >= .24 if self.mode == "greedy"
                 else (sum(g) if self.mode == "instant" else strength) >= .42)
        return ready and max(g)>0

    def step(self, frame):
        frame.validate()
        require(frame.tick == self.clock, "nonsequential observation")
        # 同一票号的相互矛盾回执整帧拒绝，等同回执只会入账一次。
        seen = {}
        for r in frame.receipts:
            require(seen.setdefault(r.ticket, r.slot) == r.slot, "conflicting receipts")
        p_ok = frame.online and self.mode != "manual"
        layout = tuple(range(K)) if self.mode == "raw_keys" else frame.layout
        self.ledger.recover()
        events = self._feedback(frame, p_ok)
        g = self.u.tick(frame, self.law)
        if self.active is not None:
            plan = self.active
            symbol = plan.code % K
            if p_ok:
                key = self.p.motor(symbol, layout)
                if plan.routine:
                    route = "O3"
                else:
                    route = "O1"
                    self.c.focus = plan.goal
            else:
                key = self.c.translate(symbol, layout)
                self.c.focus = plan.goal
                route = "O2"
            plan.legend = list(frame.legend)
            self.pending[plan.ticket] = plan
            self.ledger.finish()
            motor = Motor(plan.ticket, 1, key)
            self.active = None
        else:
            motor, route = self._select(frame, g, p_ok, layout)
        if motor:
            self.routes[route] += 1
        self.clock += 1
        self.ledger.audit(self.active is not None)
        return motor, dict(t=frame.tick, drive=sum(self.u.drive), generated=sum(g),
                           goal=self.u.goal if motor else EMPTY, route=route, events=events,
                           deficit=sum(self.u.deficit)/N, free=self.ledger.free,
                           reserved=self.ledger.reserved, pending=len(self.pending))

    def audit(self):
        self.ledger.audit(self.active is not None)
        require(all(type(x) is int and x >= 0 for x in
                    (self.clock,self.ignored,self.serial,self.u.switches,*self.routes.values())),
                "counters")
        require(set(self.routes)==set(ROUTES) and self.ledger.restored <= self.clock,
                "route / clock")
        require(self.ledger.spent+self.ledger.reserved==self.serial*2*PRICE and
                sum(self.routes[k] for k in ROUTES if k.startswith("O")) * PRICE
                == self.ledger.spent <= self.clock*PRICE, "output ledger")
        require(sum(self.routes[k] for k in ROUTES if k.startswith("I"))
                +len(self.pending)+int(self.active is not None)==self.serial,
                "receipt conservation")
        for v in list(self.pending.values())+([self.active] if self.active else []):
            require(0<v.ticket<=self.serial and 0<=v.goal<N and 0<=v.code<OPTIONS,
                    "ticket details")
            require((v is self.active and v.ticket==self.serial and not v.legend
                     and v.ticket not in self.pending) or
                    (v is not self.active and sorted(v.legend)==list(range(N))),
                    "receipt context")
        require(len(self.u.drive)==2 and len(self.c.workspace)<=2 and
                len(self.u.book)==OPTIONS and 0<=sum(self.u.drive)<=self.law.cap+1e-10
                and min(self.u.drive)>=0, "drive / workspace")
        require(all(UNKNOWN <= x.output < N and x.output != LOST and
                    0<=x.ticket<=self.serial and 0<=x.streak<=x.attempts for x in self.u.book),
                "memory")

    def snapshot(self):
        self.audit()
        return dict(mode=self.mode, seed=self.seed, clock=self.clock, serial=self.serial,
                    ignored=self.ignored, u=asdict(self.u), c=asdict(self.c),
                    ledger=asdict(self.ledger), routes=dict(self.routes),
                    active=asdict(self.active) if self.active else None,
                    pending=[asdict(p) for p in self.pending.values()])

    @classmethod
    def restore(cls, state):
        from copy import deepcopy
        data = deepcopy(state)
        obj = cls(data["seed"], data["mode"])
        for key in ("clock", "serial", "routes", "ignored"):
            setattr(obj, key, data[key])
        data["u"]["book"] = [Trace(**x) for x in data["u"]["book"]]
        obj.u, obj.c = U(**data["u"]), C(**data["c"])
        obj.ledger = Ledger(**data["ledger"])
        obj.active = Plan(**data["active"]) if data["active"] else None
        obj.pending = {v["ticket"]: Plan(**v) for v in data["pending"]}
        obj.audit()
        require(len(obj.pending) == len(data["pending"]) and len(obj.u.book) == OPTIONS
                and len(obj.c.workspace) <= 2 and set(obj.routes) == set(ROUTES), "restore")
        require(all(len(v) == N and all(map(unit, v))
                    for v in (obj.u.deficit, obj.u.activation)), "restore needs")
        return obj
