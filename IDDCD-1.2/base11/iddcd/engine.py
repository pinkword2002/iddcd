"""Paired step-by-step simulator for IDDCD P19. No network access or dependencies."""
from __future__ import annotations

from array import array
import base64
from dataclasses import asdict, dataclass, fields
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from typing import Optional

from . import growth

PROTOCOL = "P19-190071-v1"
SCHEMA = "iddcd-session-1"
N = 1920
T = 32
SEED = 190071
DIGEST = "f8b4003810ee0644edd44421d92fd9c3607fe5a69c0cb73c3ee540f4b8b2e646"


def check_int(name, x, lo, hi):
    if type(x) is not int or not lo <= x <= hi:
        raise ValueError(f"{name} must be an integer from {lo} to {hi}")


def probability(name, x):
    if type(x) not in (int, float) or not (0 <= x <= 1):
        raise ValueError(f"{name} must be in [0,1]")


@dataclass(frozen=True)
class Config:
    extra: int = 0             # percent of otherwise silent rounds allowing private practice
    response: float = .75
    cost: float = .30
    wself: float = .70
    beta: float = .50
    eta: float = .30
    alpha: float = .10
    temp: float = .10
    theta: float = .60
    replenish: float = .30
    coupling: float = 0.
    release: float = 0.
    reset: str = ""
    history: str = "count"

    def __post_init__(self):
        check_int("extra", self.extra, 0, 100)
        for f in fields(self):
            if f.name not in ("extra", "reset", "history"):
                probability(f.name, getattr(self, f.name))
        if self.reset not in ("", "e", "v", "ev"):
            raise ValueError("reset must be empty, e, v or ev")
        if self.history not in ("count", "order"):
            raise ValueError("history must be count or order")

    @property
    def orientation(self):
        return "全我" if self.wself == 1 else "无我" if self.wself == 0 else "超我"


@dataclass(frozen=True)
class Intervention:
    """A teacher or a practice opportunity can change for one round only."""
    reply: Optional[int] = None
    extra: Optional[int] = None

    def __post_init__(self):
        if self.reply is not None:
            check_int("reply", self.reply, 0, 1)
        if self.extra is not None:
            check_int("extra", self.extra, 0, 100)


@lru_cache(maxsize=1)
def design():
    raw = Path(__file__).with_name("design.json").read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Input file differs from the recorded experimental design")
    d = json.loads(raw)
    if (d["protocol"],d["size"],d["rounds"],d["seed"]) != (PROTOCOL,N,T,SEED):
        raise ValueError("Incorrect experiment")
    for key in ("choice", "reply"):
        a = array("d")
        a.frombytes(base64.b64decode(d[key],validate=True))
        if sys.byteorder != "little":
            a.byteswap()
        d[key] = a
    d["extra"] = base64.b64decode(d["extra"],validate=True)
    return d


def histories(index, config):
    if config.history == "order":
        return "111100001001", "000011111001"
    warm = design()["warm"][index]
    return warm, "".join("0" if ch == "1" else "1" for ch in warm)


def prime(seq):
    # P18 warm-up rates stay fixed. Experimental settings apply after the warm-up.
    v, e = .5, 0.
    for ch in seq:
        h = int(ch)
        drive = max(0., .5 * .8 + .5 * e)
        e += .1 * ((2*h-1) * (.5*.8+.5*drive) - e)
        v += .3 * (h - v)
    return v, e


@lru_cache(maxsize=N)
def curriculum(index):
    case = growth.Case(index // 128, (-1,1)[(index//64)%2], SEED + index%64)
    return case, case.history()


class Skill:
    """Only this environment adapter knows the labels. The learner sees binary feedback."""
    def __init__(self, index):
        self.case, self.items = curriculum(index)
        self.learner = growth.Learner(growth.Policy(trigger="failures",budget=4))
        self.accuracy = .5
        self.phase = "collect"
        self.attempts = 0

    def practice(self):
        x, label = self.items[self.attempts]
        act = self.learner.act(x)
        correct = bool(act == label)
        self.phase = self.learner.observe(x, act, correct)
        self.attempts += 1
        # The independent assessment is never used for the next decision.
        # A single cue is balanced on the sealed set. Re-evaluate at rule promotion.
        if self.phase == "promote":
            self.accuracy = growth.evaluate(self.learner,self.case)
        return correct


class Agent:
    def __init__(self, index, warm, cfg):
        self.cfg = cfg
        v, e = prime(warm)
        self.need = [.8,.8]
        self.belief = [.5 if "v" in cfg.reset else v, .5]
        self.affect = [0. if "e" in cfg.reset else e, 0.]
        self.d = 0.
        self.speeches = self.own = self.other = self.joint = 0
        self.skill = Skill(index)

    def decide(self):
        c = self.cfg
        drive = [max(0., (1-c.beta)*n+c.beta*e) for n,e in zip(self.need,self.affect)]
        q_self = drive[0] + (c.coupling*self.d if self.need[0] > 0 else 0.)
        # Same weight calculation as the P16 two-target gate.
        q = 2*c.wself-1
        w = ((1+q)/2,(1-q)/2)
        value = w[0]*q_self*self.belief[0] + w[1]*drive[1]*self.belief[1] - c.cost
        if c.temp == 0:
            p = float(value > 0)
        elif value/c.temp < -709:
            p = 0.
        else:
            p = 1./(1.+math.exp(-value/c.temp))
        return p, drive, value

    def turn(self, t, draw, reply, private):
        c = self.cfg
        prob, drive, value = self.decide()
        spoke = draw < prob
        practiced = spoke or private
        correct = self.skill.practice() if practiced else None
        outcomes = [int(spoke and reply), int(spoke and correct)]
        self.speeches += int(spoke)
        self.own += outcomes[0]
        self.other += outcomes[1]
        self.joint += outcomes[0]*outcomes[1]
        residual = []
        for i in (0,1):
            h = outcomes[i]
            if spoke:
                feedback = (2*h-1) * (.5*self.need[i]+.5*drive[i])
                self.affect[i] += c.alpha*(feedback - self.affect[i])
                self.belief[i] += c.eta*(h - self.belief[i])
            residual.append(self.need[i]*(1-h))
        produced = .4 * sum(max(0., z-c.theta) for z in residual)
        self.d = self.d * (1.-c.release if t%5==0 else 1.) + produced
        self.need = [min(1., z+c.replenish) for z in residual]
        return dict(t=t, p=prob, value=value, spoke=spoke, practice=practiced,
                    reply=bool(reply) if spoke else None, correct=correct,
                    joint_now=bool(all(outcomes)), **self.snapshot())

    def snapshot(self):
        return dict(need=self.need.copy(), belief=self.belief.copy(), affect=self.affect.copy(),
                    d=self.d, speeches=self.speeches, attempts=self.skill.attempts,
                    own=self.own, other=self.other, joint=self.joint,
                    phase=self.skill.phase, accuracy=self.skill.accuracy)


class Engine:
    """One pair. Case numbers are one-based externally. Random draws are shared by round."""
    def __init__(self, case=1, config=None):
        check_int("case",case,1,N)
        self.case, self.index = case, case-1
        self.config = Config() if config is None else config
        if type(self.config) is not Config:
            raise TypeError("use Config")
        self.warm = histories(self.index,self.config)
        self.agents = tuple(Agent(self.index,seq,self.config) for seq in self.warm)
        self.events = []
        self.log = []

    @property
    def t(self):
        return len(self.events)

    def step(self, event=None):
        if self.t >= T:
            raise ValueError("The 32-round curriculum has ended")
        if event is None:
            event = Intervention()
        if type(event) is not Intervention:
            raise TypeError("use Intervention")
        d, c, i = design(), self.config, self.t*N+self.index
        reply = d["reply"][i] < c.response if event.reply is None else bool(event.reply)
        private = d["extra"][i] < (c.extra if event.extra is None else event.extra)
        result = tuple(a.turn(self.t+1,d["choice"][i],reply,private) for a in self.agents)
        self.events.append(event)
        self.log.append(result)
        return result

    def run(self, until=24):
        check_int("until",until,self.t,T)
        while self.t < until:
            self.step()
        return self

    def checkpoint(self):
        # A deterministic event history recreates every state including the P04 learner.
        return {"schema":SCHEMA,"protocol":PROTOCOL,"case":self.case,
                "config":asdict(self.config),"events":[asdict(e) for e in self.events]}

    @classmethod
    def restore(cls, obj):
        def keys(x, names):
            if type(x) is not dict or set(x)!=set(names):
                raise ValueError("Incorrect checkpoint fields")
        keys(obj, ("schema","protocol","case","config","events"))
        if obj["schema"] != SCHEMA or obj["protocol"] != PROTOCOL:
            raise ValueError("Unsupported checkpoint or experiment")
        keys(obj["config"],asdict(Config()))
        if type(obj["events"]) is not list or len(obj["events"])>T:
            raise ValueError("Invalid event history")
        eng = cls(obj["case"],Config(**obj["config"]))
        for event in obj["events"]:
            keys(event,("reply","extra"))
            eng.step(Intervention(**event))
        return eng

    def save(self, path):
        Path(path).write_text(json.dumps(self.checkpoint(),indent=2,allow_nan=False)+"\n",
                              encoding="utf-8")

    @classmethod
    def load(cls, path):
        p = Path(path)
        if p.stat().st_size>65536:
            raise ValueError("Oversize checkpoint")
        return cls.restore(json.loads(p.read_text(encoding="utf-8-sig")))
