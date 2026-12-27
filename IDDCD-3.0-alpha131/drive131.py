"""IDDCD 3.0 Alpha 131. 单一的动力更新，由实验和具身循环共同调用。

沿用 Alpha 127 / 130 的混合动力。在实验中可以显式改变参数和输入，
不把隐藏状态作为人体数据。一个 tick 只表示一次更新时间。
"""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite

NEEDS = ("生理", "安全", "认可", "尊重", "满足他人")
REALIZATION = "相互关联的需要通过彼此作用同时得到满足。"
TRANSCENDENCE = "获得自身原本不具备的能力。"


def require(condition, reason="invariant"):
    if not condition:
        raise ValueError(reason)


def unit(x):
    return type(x) in (float, int) and 0 <= x <= 1


def generate(deficit, activation):
    """新动力的候选积律。d、a 是分开给出的同维向量。"""
    require(len(deficit) == len(activation) > 0, "need dimensions")
    require(all(map(unit, deficit)) and all(map(unit, activation)), "d,a ∈ [0,1]")
    return tuple(x*y for x, y in zip(deficit, activation))


@dataclass(frozen=True, slots=True)
class Law:
    fast: float = .58
    slow: float = .86
    share: float = .5    # 只分配增量
    rise: float = .8
    cap: float = 3.

    def __post_init__(self):
        require(all(map(unit, (self.fast, self.slow, self.share)))
                and self.fast <= self.slow, "retention / split")
        require(all(isfinite(x) and x > 0 for x in (self.rise, self.cap)), "rise / cap")

    def advance(self, state, stimulus):
        require(isfinite(stimulus) and stimulus >= 0, "input")
        f, s = state
        m = f+s
        require(min(f, s) >= 0 and m <= self.cap+1e-10, "drive state")
        g = min(self.cap, stimulus)
        if m <= g:
            add = min(self.rise, g-m)
            return f + self.share*add, s + (1-self.share)*add
        held = g/m
        return (f*(held+(1-held)*self.fast), s*(held+(1-held)*self.slow))

    def step(self, state, deficit, activation):
        g = generate(deficit, activation)
        return self.advance(state, sum(g)), g

    def trace(self, pulses, initial=(0., 0.)):
        state = initial
        for value in pulses:
            state = self.advance(state, value)
        return state

    def level(self, pulses):
        return sum(self.trace(pulses))


MIXED = Law()
SINGLE = Law(.72, .72)
