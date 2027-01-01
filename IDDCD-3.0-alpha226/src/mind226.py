"""IDDCD 3.0 Alpha 226. Public inputs only. No hidden environmental clock."""
from copy import deepcopy
from induce226 import Induction226
from expiry225 import Quarantine225
from gate225 import nominate, present
from mind222 import Individual222
from mind225 import Individual225
from recovery226 import HORIZONS
from rights226 import Rights226

MODES = ("adaptive226", "noopen226", "mute226", "unrated226", "nocue226", "nonempty226",
         "prior226", "ungraded226", "native226", "sham226", "empty226")


def blank():
    return dict(source="none", rights=0, legacy=(), proposed=(),
                before=(), released=(), evidence=())


class Individual226(Individual225):
    """Study class. Use mode='adaptive226' to request it through the public CLI."""
    def __init__(self, seed=714, mode="adaptive226", *, stream=None, teacher_steps=1024, **kw):
        if mode not in MODES:
            raise ValueError("unknown Alpha 226 policy")
        self.mode226 = mode
        base = {"native226":"native225", "sham226":"sham225"}.get(mode, "adaptive225")
        super().__init__(seed, base, stream=stream, teacher_steps=teacher_steps, **kw)

    def _reset222(self):
        Individual222._reset222(self)
        cut = self.teacher_steps if self.teacher222 is not None else 0
        self.network222 = Rights226(self.mode225, self.seed223, cut)
        self.versions = Quarantine225()
        self._report225 = {}
        self._received225 = False
        self._report226 = blank()

    def freeze(self):
        super().freeze()
        g = self.network222
        if not g.program.sealed:
            g.disconnect(False)
        g.program.rights = 0
        self._report226 = blank()

    def channels226(self, count):
        """Optional, fresh-start multiplexing for the demonstration interface.

        At eligible t the public label vector belongs to (t//4) % count.
        There is still exactly one vector at that time. A caller-provided
        controlled bench is responsible for scheduling the black boxes.
        """
        self._available()
        g = self.network222
        if type(count) is not int or not 2 <= count <= 3:
            raise ValueError("expected two or three sources")
        if (self.t or self.teacher222 is None or g.sources or g.program.sealed
                or self.teacher_steps < 16):
            raise RuntimeError("need a fresh demonstration period")
        g.sources = [Induction226(self.teacher_steps) for _ in range(count-1)]

    def limit226(self, maximum):
        """Optional ceiling for the temporal node, never an eligibility grant."""
        self._available()
        g = self.network222
        for node in (g.program, *g.sources):
            node.restrict(maximum)

    def _navigate(self, o, d):
        self._report226 = blank()
        if self.locked or self.t < self.teacher_steps:
            return super()._navigate(o, d)
        g = self.network222
        lens, book = self.planning_view(), self.wm.service
        legacy = self.versions.held(self.t, book, lens)
        nominate(g, self.t, book, lens, d, self.teacher_steps)
        mode = self.mode226
        if mode == "empty226":
            # No new decision path. A parity check against the prior release.
            self._report226.update(source="225", legacy=legacy, before=legacy)
            g.program.rights = 0
            allowed, hold = g.permits(self.t), legacy
        else:
            allowed, hold, self._report226 = g.arbitrate(self.t, book, lens, legacy, mode)
        action = present(self, o, d, lens, hold, allowed)
        g.record(self._report226, self._report225, self._report222["mask"])
        return action

    def receive(self, r):
        super().receive(r)  # all learning occurs only after the legacy validator
        if not self.locked:
            self.network222.after(self.t, self.teacher222 is not None)

    @property
    def trace226(self):
        g = self.network222
        return deepcopy(dict(step=self.t, plan=self._report226, transition=g.duration.change,
                             hold=self._report225.get("hold", ()),
                             mask=self._report222.get("mask", ())))

    def forecasts226(self):
        """Visible anchors and conditional survival on five future horizons."""
        q = self.network222.duration
        return [dict(site=s, base=ep[0], changed=ep[1], since=ep[2], last=ep[3],
                     stable=ep[4], complex=ep[5], sources=q.signal(ep),
                     horizons=HORIZONS, survival=q.forecast(s, learn=self.mode226 != "prior226",
                                                          share=self.mode226 != "nocue226"))
                for s, ep in q.open.items()]

    def report226(self):
        g = self.network222
        return dict(program=g.program.report(), selected=g.selected, sources=g.ranking,
                    duration=g.duration.report(),
                    release=g.opens.copy())

    def explain(self):
        data = super().explain()
        data.update(version="IDDCD 3.0 Alpha 226", policy226=self.mode226,
                    progress226=self.report226(), decision226=self.trace226,
                    forecasts226=self.forecasts226(), graph226=self.network222.graph226())
        return data
