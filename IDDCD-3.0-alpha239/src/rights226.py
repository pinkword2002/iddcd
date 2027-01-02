"""A temporal decision node in the 225 network. One factual history."""
from induce226 import Induction226
from recovery226 import Duration226
from rights223 import D, G, P, flags
from network222 import COST
from rights225 import Rights225


class Rights226(Rights225):
    def __init__(self, policy, stream, cut):
        super().__init__(policy, stream)
        self.program = Induction226(cut)
        self.sources = []
        self.ranking = ()
        self.selected = None
        self.duration = Duration226()
        self.opens = dict.fromkeys(("opportunities", "before", "different", "released",
                                    "urgent", "visible", "right_count", "empty_takeover"), 0)
        if not cut:
            self.program.finish(False)

    def demonstrate(self, t, pairs):
        # One preassigned channel per ordinary query, even with three sources.
        models = (self.program, *self.sources)
        models[(t//4) % len(models)].add(t, [y for _, y in pairs])
        super().demonstrate(t, pairs)

    def disconnect(self, ok):
        """Forget all candidate states except the best eligible expression.

        For a single tutor the expression can keep learning from future
        personal tests, even if it has not yet earned a decision.
        """
        models = (self.program, *self.sources)
        summary = []
        for i, p in enumerate(models):
            p.finish(ok)
            score = (p.correct - COST*p.checked) / (p.checked+6.)**.5
            summary.append((i, p.chosen.expr if p.chosen else None,
                            p.checked, p.correct, score, p.live))
        self.ranking = tuple(summary)
        self.sources.clear()
        if len(models) == 1:
            self.selected = 0 if self.program.chosen else None
        else:
            rank = [(score, -i) for i, _, _, _, score, live in summary if live and score > 0]
            if rank:
                self.selected = -max(rank)[1]
                self.program = models[self.selected]
            else:
                self.program.finish(False)
                self.selected = None

    def sever(self, t):
        self.disconnect(True)
        super().sever(t)

    def feedback(self, t, site, old, new, feature, predicted):
        prev = self.duration.last.get(site)
        for p in (self.program, *self.sources):
            p.receive(t, site, old, new, prev[1] if prev else 0)
        self.duration.observe(t, site, old, new)
        super().feedback(t, site, old, new, feature, predicted)

    def advance(self, t, old=None, new=None):
        if self.duration.t < t:
            self.duration.advance(t)
        super().advance(t, old, new)

    def after(self, t, connected):
        p = self.program
        if not p.sealed:
            if not connected:
                self.disconnect(False)
            elif t >= p.split and p.search:
                for node in (p, *self.sources):
                    node.select()

    def arbitrate(self, t, book, lens, legacy, mode):
        """A live temporal policy can win the extra channel for this action.

        Keep the original proposal process and receipt grading. A pre-existing
        random permission is not credited for a decision the node prevented.
        During takeover every assignment has the same extra planning mask.
        """
        p = self.program
        proposed = p.propose(t, book, lens, self.high, self.disabled or t < self.escrow,
                             not self.stop_growth, mode)
        takeover = bool(p.rights & D)
        if takeover:
            for i, m in self.rights.items():
                if m & D:
                    self.rights[i] &= ~D
                    self.meter["decision_nodes"] -= 1
                    self.meter["withheld"] += 1
                    self.meter["develop_only"] += int(bool(m & G))
            before, allowed, source = proposed, (), "program"
        else:
            before, allowed, source = legacy, self.permits(t), "225"
        self.trace["clock226"] = p.rights
        if p.rights & P and set(proposed) != set(legacy):
            p.stats["opposed"] += 1
        if takeover and not p.rights & G:
            released, detail = (), ()
        else:
            released, detail = self.duration.release(book, before, self.high, mode)
        hold = tuple(s for s in before if s not in released)
        report = dict(source=source, rights=p.rights, legacy=legacy, proposed=proposed,
                      before=before, released=released, evidence=detail)
        return allowed, hold, report

    def record(self, info, plan, hidden):
        c = self.opens
        c["opportunities"] += int(bool(info["before"]))
        c["before"] += len(info["before"])
        c["different"] += int(bool(info["released"]))
        c["released"] += len(info["released"])
        c["urgent"] += len(info["released"]) if self.high else 0
        c["visible"] += sum(s not in hidden for s in info["released"])
        c["right_count"] += int(bool(info["rights"] & D))
        c["empty_takeover"] += int(bool(info["rights"] & D) and not info["proposed"])
        g = self.extra
        g["planned"] += 1
        g["guarded"] += int(bool(plan["hold"]))
        g["held"] += len(plan["hold"])
        g["added_hold"] += len(plan["new"])
        g["urgent_held"] += int(bool(plan["hold"]) and self.high)
        g["coincide"] += int(bool(plan["hold"]) and bool(plan["voted"]))

    def graph226(self):
        n = self.program
        return dict(ordinary=self.rights_graph(),
                    temporal=None if not n.sealed or n.chosen is None else
                    dict(id="time", operation="induced", rights=flags(n.rights),
                         expression=n.chosen.expr, source="demonstration",
                         validation=n.valid, personal=n.confidence(), live=n.live))
