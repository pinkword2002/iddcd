"""Six-pop first-leg control for the frozen Rival210 service policy."""
from collections import deque

from prev212 import Rival210
from prev212 import MOVES212
from prev212 import Port


class Lean210(Rival210):
    def __init__(self, seed):
        if type(seed) is not int:
            raise ValueError("integer seed required")
        # Keep the original prior state without constructing a model replay bank.
        self.mode, self.budget, self.window = "rival", 2, 32
        self.port = Port(policy="rules")
        self.expanded = self.scanned = self.valued = self.t = 0
        self.edges, self.distance, self.refresh = {}, {}, {}
        self.kind, self.key, self.recent, self.pressed = {}, {}, {}, {}
        self.timeout = 5
        self.outcomes = {}
        self.yield_estimate = [.42] * 5
        self.rates = [.015] * 5
        self.changed, self.exposure = 1., 450.
        self.last = {}
        self._pending = None

    def _paths(self, src, mode):
        if mode != "expanded":
            raise ValueError("distance refresh disabled")
        queue = deque([(src, ())])
        seen = {src}
        popped = {}
        while queue and len(popped) < 6:
            node, path = queue.popleft()
            self.last["expanded"] += 1
            popped[node] = path
            for move in MOVES212:
                child = self.edges.get((node, move))
                if child is not None and child not in seen:
                    seen.add(child)
                    queue.append((child, path + (move,)))
        return popped

    def _select(self, o, d):
        s = o.site
        paths = self._paths(s, "expanded")
        covered = {self.kind[v] for v in paths if v in self.kind}
        high = max((d[j] for j in covered), default=0.)
        self.free = min(1., max(0., (.68 - high) / .40))
        absent = [i for i in range(5) if i not in covered]
        urgency = max((d[j] for j in absent), default=0.)
        discover = .11 + .85 * urgency + (.18 if absent else 0.)
        if not o.ready:
            lag = self.t - self.pressed.get(s, self.t)
            self.timeout = max(self.timeout, lag + 1)

        best, chosen, frontier = -1., None, None
        for v, path in paths.items():
            steps = len(path)
            # BFS order preserves the nearest frontier and the original tie breaks.
            if frontier is None:
                unused = next((a for a in MOVES212 if (v, a) not in self.edges), None)
                if unused is not None:
                    frontier = path, unused
            if v == s:
                if not o.ready:
                    continue
            elif self.t + steps - self.pressed.get(v, -100000) < self.timeout:
                continue
            self.last["valued"] += 1
            j = self.kind.get(v)
            delay = 1. + steps + self._delay(v, steps)
            if j is None:
                benefit = discover + .19 + sum(d) / 5.
            else:
                benefit = self._gain(j, d[j] + delay * self.rates[j])
                if absent:
                    benefit += urgency * .48 * min(1., (self.t - self.recent[v]) / 95.)
            value = benefit / (delay ** 1.05)
            if value > best:
                best, chosen = value, path

        if frontier is not None:
            path, move = frontier
            self.last["valued"] += 1
            if discover / (2. + len(path)) > best:
                return path + (move,)
        if chosen is not None:
            return chosen
        others = [v for v in paths if v != s]
        if not others:
            return (0,)
        old = min(others, key=lambda v: self.pressed.get(v, -1) + len(paths[v]))
        return paths[old]

    def decide(self, o, d):
        action = super().decide(o, d)
        work = self.last
        if (work["expanded"] > 6 or work["scanned"] or work["valued"] > 7
                or work["calls"] or work["tokens"] or action == 6):
            raise AssertionError("Lean210 exceeded its budget")
        return action
