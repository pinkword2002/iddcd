"""Learn a timer and a reversible record-level exception on ONE label stream.

Neither teachers, site identifiers nor per-example labels occur in a learned
expression. All clocks and modal-role counts are constructed on paid receipts.
"""
from collections import deque
from induce226 import Induction226, f1, GRAMMAR
from rights223 import E, A, P, D, G, ALL

# Every element is a parseable triple, including the null exception.
NO = ("none", 0, False)
RULES = (NO,) + tuple((criterion, span, paired)
                      for criterion in ("mode", "first", "last2")
                      for span in (4, 8, 12, 16, 24) for paired in (False, True))
# Limit the training representation even for nonstandard long demonstrations.
MAX_TRAIN = 4096


class AnchorMemory:
    def __init__(self):
        self.counts = {}
        self.first = {}
        self.modal = {}
        self.previous = {}
        self.streak = {}
        self.trigger = None
        self.switch_history = deque(maxlen=64)
        self.switches = 0

    def observe(self, t, s, old, new):
        if old != self.previous.get(s):
            raise ValueError("personal record mismatch")
        if old is not None and old != new:
            # Crucial ordering: the returning receipt was NOT part of the old mode.
            self.trigger = (t, s, old, new, self.modal[s] == new,
                            self.first[s] == new, self.streak.get(s, (None, 0))[0] == new)
            self.switches += 1
            self.switch_history.append((t,old,new))
        self.first.setdefault(s, new)
        self.previous[s] = new
        hist = self.counts.setdefault(s, [0]*5)
        hist[new] += 1
        best = max(hist)
        self.modal[s] = hist.index(best) if hist.count(best) == 1 else None
        # Last two different runs. A one-hit run can also be a transient.
        if old != new:
            self.streak[s] = (old, 1)
        else:
            self.streak[s] = (self.streak[s][0], self.streak[s][1]+1)

    def exception(self, rule, t, s, k):
        hit = self.trigger
        if not hit or t < hit[0] or t - hit[0] >= rule[1]:
            return False
        if rule[2] and k not in hit[2:4]:
            return False
        if rule[0] == "mode":
            return hit[4] and self.modal[s] == k
        if rule[0] == "first":
            return hit[5] and self.first[s] == k
        return hit[6] and self.streak[s][1] >= 2

    def witness(self, t, s, k):
        """No causal or independence claim is implied by a matching role."""
        hit = self.trigger
        if not hit:
            return (None, None, None, False, False)
        return (hit[1], hit[2:4], t-hit[0], k in hit[2:4], hit[4])


class Induction227(Induction226):
    """Batch the finite grammatical search as unions of training bit vectors.

    The old five-bit permission vector controls the timer. The extra token can
    remove a single record from its planning hold, never replace the factual book.
    """
    def __init__(self, cut):
        super().__init__(cut)
        self.anchors = AnchorMemory()
        self._clock = [0]*len(self.search)
        self._release = [0]*len(RULES) if self.search else []
        self._target = self._size = 0
        self.known_rule = NO
        self.training_relief = self.fit_lift = 0
        self.tests = self.correct_local = 0
        self.n_local = self.y_local = 0.
        self.validation_bad = self.validation_good = self.validation_seen = 0
        self.clock_train = self.clock_valid = 0.
        self.exception_valid = self.exception_live = False
        self.local_rights = self.exception_grants = self.exception_losses = 0
        self.local_cap = ALL

    def receive(self, t, site, old, new, stamp):
        # Before updating either the mode or the clock, test a prediction made
        # by the selected rule about this exact old version. No training labels.
        if (old is not None and self.chosen and self.chosen.hides(t-1, old, stamp)
                and self.anchors.exception(self.known_rule, t-1, site, old)):
            self.tests += 1
            self.correct_local += int(old == new)
            self.n_local = .93*self.n_local+1
            self.y_local = .93*self.y_local+int(old == new)
            self.reassess(self.n_local,self.y_local)
        self.anchors.observe(t, site, old, new)
        super().receive(t, site, old, new, stamp)

    def add(self, t, labels):
        if self.sealed or not (self.search or self.chosen):
            return
        if len(labels) != len(self.book) or any(y not in (0, 1) for y in labels):
            raise ValueError("misaligned labels")
        self.labels += len(labels)
        if self.search:
            if self._size+len(labels) > MAX_TRAIN:
                return
            self.fit += sum(labels)
            start = self._size
            self._size += len(labels)
            self._target |= sum(y << (start+i) for i,y in enumerate(labels))
            rows = [(s, k, stamp, 1 << (start+i))
                    for i, (s, (k, stamp)) in enumerate(self.book.items())]
            for j, clause in enumerate(self.search):
                if t < max(clause.due):
                    self._clock[j] |= sum(bit for s,k,u,bit in rows if clause.hides(t,k,u))
            for j, rule in enumerate(RULES[1:], 1):
                if self.anchors.trigger and t-self.anchors.trigger[0] < rule[1]:
                    self._release[j] |= sum(bit for s,k,u,bit in rows
                                            if self.anchors.exception(rule,t,s,k))
            return
        self.holdout += sum(labels)
        for (s,(k,u)),y in zip(self.book.items(), labels, strict=True):
            if self.chosen.hides(t,k,u):
                self.chosen.offered += 1
                self.chosen.matched += y
                if self.anchors.exception(self.known_rule,t,s,k):
                    self.validation_seen += 1
                    self.validation_bad += y
                    self.validation_good += 1-y

    def clear_search(self):
        self.search.clear()
        self._clock.clear()
        self._release.clear()
        self._target = self._size = 0

    def select(self):
        if not self.search:
            return
        winner = None
        errors = []
        clock_best = self._size + 1
        for rule, bits in zip(self.search, self._clock, strict=True):
            scope, renew, span, tail = rule.expr
            base_cost = (tail != -1) + (not renew) + (scope == 2)
            clock_best = min(clock_best, (bits ^ self._target).bit_count())
            for j, release in enumerate(self._release):
                proposal = bits & ~release
                err = (proposal ^ self._target).bit_count()
                errors.append(err)
                key = err, int(j != 0), base_cost, span, tail, scope, renew, j
                if not winner or key < winner[0]:
                    winner = key, rule, bits, proposal, RULES[j]
        key, node, raw, out, rule = winner
        self.ties = errors.count(key[0])
        self.fit_lift = clock_best - key[0]
        self.train = f1(self.fit, out.bit_count(), (out & self._target).bit_count())
        self.clock_train = f1(self.fit, raw.bit_count(), (raw & self._target).bit_count())
        self.training_relief = (raw ^ out).bit_count()
        self.clear_search()
        if self.fit >= 8 and self.train >= .80 and self.cap & E:
            self.chosen, self.known_rule = node, rule
            node.offered = node.matched = 0

    def finish(self, ok):
        r = self.chosen
        self.clear_search()
        self.sealed = True
        self.book.clear()
        self.local_rights = self.rights = 0
        self.live = self.exception_live = False
        self.exception_valid = False
        if r:
            self.clock_valid = f1(self.holdout, r.offered, r.matched)
            self.valid = f1(self.holdout, r.offered-self.validation_seen,
                            r.matched-self.validation_bad)
        if not ok or not r or self.holdout < 4 or self.valid < .70 or not self.cap & E:
            self.chosen = None
            self.known_rule = NO
            return
        self.rights = E
        self._refresh()
        self.exception_valid = (self.known_rule != NO and self.fit_lift > 0
                                and self.validation_good > self.validation_bad)
        if self.exception_valid:
            self.local_rights = E
            self.reassess(self.n_local,self.y_local)

    def proposals(self, t, book, proposed, growth):
        self.local_rights = 0
        if not (self.chosen and self.exception_valid and self.local_cap & E and self.rights & E):
            return ()
        self.local_rights = E | (G if growth and self.local_cap & G else 0)
        if not self.local_cap & A or not self.rights & A:
            return ()
        self.local_rights |= A
        if not self.local_cap & P or not self.rights & P:
            return ()
        self.local_rights |= P
        return tuple(s for s in proposed if self.anchors.exception(self.known_rule,t,s,book[s][0]))

    def reassess(self, n, good):
        """Recent verifications can revoke and restore the learned exception."""
        if not self.exception_valid:
            return
        q = (good+1.)/(n+2.)
        if self.exception_live and n >= 2 and q < .50:
            self.exception_live = False
            self.exception_losses += 1
        elif not self.exception_live and n >= 1 and q >= .58:
            self.exception_live = True
            self.exception_grants += 1

    def report(self):
        data = super().report()
        data["exception"] = dict(expr=self.known_rule, training=self.training_relief,
            tests=self.tests, correct=self.correct_local, confidence=(self.y_local+1)/(self.n_local+2),
            improvement=self.fit_lift, seen=self.validation_seen, good=self.validation_good,
            bad=self.validation_bad, validated=self.exception_valid, live=self.exception_live,
            rights=self.local_rights, cap=self.local_cap, grants=self.exception_grants,
            losses=self.exception_losses, clock_fit=self.clock_train, clock_valid=self.clock_valid)
        data["grammar"] = len(GRAMMAR) * len(RULES)
        return data
