"""Alpha 222. Bounded, online discovery of revocable psychological structures.

The only induction targets are (i) an outside suggestion about a known record
and (ii) what a later successful personal receipt actually contradicted.
Neither gives a counterfactual reward for an action. No model source is loaded
here. Exported predicates are inert integers, never code or learned authority.
"""
from collections import deque

# Public features and finite hypothesis language. Ages are in completed actions.
HORIZON = 64
FAR = HORIZON + 1
FEATURES = ("since_relation", "since_outgoing", "since_incoming", "since_any",
            "record_age", "since_new_relation", "events", "different_pairs",
            "same_as_latest", "record_predates_latest", "repeated_relation")
LIMIT = 10                      # per source, including dormant structures
BUFFER = 96                     # recent informative receipts
DEMO = 320                      # rolling black-box labels
COST = .47                      # loss of withholding one possibly useful record
VERSION = "predicate-222.1"


class ChangeMemory:
    """U. Only successful contradictions change the public event clock."""
    def __init__(self):
        self.outgoing = [-1000]*5
        self.incoming = [-1000]*5
        self.recent = deque(maxlen=HORIZON)
        self.summary = None

    def observe(self, t, old, new):
        if old is not None and new != old:
            self.outgoing[old] = self.incoming[new] = t
            self.recent.append((t, old, new))
        expired = False
        while self.recent and t-self.recent[0][0] >= HORIZON:
            self.recent.popleft()
            expired = True
        if not self.recent:
            self.summary = None
        elif expired or self.recent[-1][0] == t:
            pairs = set()
            touches = [0]*5
            for _, a, b in self.recent:
                pairs.add((min(a, b), max(a, b)))
                touches[a] += 1
                touches[b] += 1
            self.summary = (len(pairs), touches)

    def encode(self, t, record):
        """P. No role identity, site name, private calendar, gap or donor bit."""
        if not self.recent or t-self.recent[-1][0] >= HORIZON:
            return None
        k, _, previous, _ = record
        last = previous+1  # World213 stores a zero-based successful observation
        a, b = self.outgoing[k], self.incoming[k]
        when = max(a, b)
        tail = self.recent[-1][0]
        u = min(FAR, t-when)
        n, touches = self.summary
        return (u, min(FAR, t-a), min(FAR, t-b), t-tail, min(FAR, t-last),
                u if when > last else FAR, len(self.recent), n,
                int(when == tail), int(last < tail), int(touches[k] >= 2))


# A rule is OR of one or two ANDs. A test is (feature, value, passes_if_le).
def covers(clauses, x):
    for clause in clauses:
        j, threshold, le = clause[0]
        if (x[j] <= threshold) != le:
            continue
        if len(clause) == 1:
            return True
        j, threshold, le = clause[1]
        if (x[j] <= threshold) == le:
            return True
    return False


def split(rows, used=(), minimum=5):
    """CART impurity decrease for binary observations. Midpoints are integers."""
    n = len(rows)
    if n < 2*minimum:
        return None
    total = sum(y for x, y in rows)
    if not total or total == n:
        return None
    best = None
    for j in range(len(FEATURES)):
        if j in used:
            continue
        hist = {}
        for x, y in rows:
            v = x[j]
            if v in hist:
                p, k = hist[v]
                hist[v] = p+y, k+1
            else:
                hist[v] = y, 1
        left = positive = 0
        keys = sorted(hist)
        for v, nxt in zip(keys, keys[1:]):
            count, size = hist[v]
            positive += count
            left += size
            right = n-left
            if min(left, right) < minimum:
                continue
            gain = (positive*n-total*left)**2 / (left*right*n*n)
            # No cut may split equal observed values.
            if best is None or gain > best[0]:
                threshold = (v+nxt)//2 if nxt < FAR else v
                best = gain, j, threshold, positive/left, (total-positive)/right
    return best


def _proposal(rows, used=(), minimum=5):
    result = split(rows, used, minimum)
    if result is None:
        return ()
    gain, j, threshold, p, q = result
    if gain < .008 or abs(p-q) < .16:
        return ()
    return (((j, threshold, 1), int(p >= COST)), ((j, threshold, 0), int(q >= COST)))


def validate_packet(packet):
    """Read a data-only list of compact expressions. Never import authority."""
    if type(packet) is not dict or set(packet) != {"format","rules"} or packet["format"] != VERSION:
        raise ValueError("unknown rule format")
    if type(packet["rules"]) is not list or len(packet["rules"]) > LIMIT:
        raise ValueError("rule budget")
    out = []
    for entry in packet["rules"]:
        if type(entry) is not list or len(entry) != 2:
            raise ValueError("rule entry")
        sign, clauses = entry
        if type(sign) is not int or sign not in (0,1) or type(clauses) is not list or not 1 <= len(clauses) <= 2:
            raise ValueError("invalid disposition")
        cells = []
        for clause in clauses:
            if type(clause) is not list or not 1 <= len(clause) <= 2:
                raise ValueError("invalid clause")
            tests = []
            for test in clause:
                if type(test) is not list or len(test) != 3 or any(type(v) is not int for v in test):
                    raise ValueError("invalid test")
                j, k, le = test
                if not (0 <= j < len(FEATURES) and 0 <= k <= FAR and le in (0,1)):
                    raise ValueError("threshold outside domain")
                tests.append(tuple(test))
            cells.append(tuple(sorted(tests)))
        out.append((sign, tuple(sorted(cells))))
    return out


class Structure222:
    """One executable proposal. No credit inherited from parent or teacher."""
    def __init__(self, uid, source, t, sign, clauses, operation, parents):
        self.uid, self.source, self.born = uid, source, t
        self.sign, self.clauses = sign, clauses
        self.operation, self.parents = operation, parents
        self.live = False
        self.last = t
        self.good = self.bad = 0.
        self.sites = set()
        self.samples = self.negative = self.revoked = 0
        self.conflicts = 0
        self.history = deque(maxlen=32)
        self.regions = ()
        if len(clauses) == 2:
            self.regions = tuple(Structure222(uid, source, t, sign, (clause,), "region", ())
                                 for clause in clauses)

    def eligible(self, x):
        if not self.live:
            return False
        if not self.regions:
            return covers(self.clauses, x)
        return any(r.live and covers(r.clauses, x) for r in self.regions)

    @property
    def margin(self):
        # Difference in expected bounded prediction loss, preservation vs
        # withholding. Shrink toward indifference for short histories.
        value = (self.good*(1.-COST)-self.bad*COST)/(self.good+self.bad+3.)
        return value if self.sign else -value

    def see(self, t, s, x, y, hold):
        if t <= self.last:
            raise RuntimeError("a structure cannot vote twice on one receipt")
        self.last = t
        self.good = .92*self.good + y
        self.bad = .92*self.bad + (1-y)
        self.samples += 1
        self.history.append((x,y))
        if y != self.sign:
            self.conflicts += 1
        if len(self.sites) < 2:
            self.sites.add(s)
        if not self.live:
            if self.samples >= 4 and len(self.sites) >= 2 and self.margin > .055:
                self.live = True
                return "restored" if self.revoked else "granted"
        else:
            self.negative = self.negative+1 if self.margin < -.015 else 0
            if not hold and self.negative >= 2:
                self.live = False
                self.revoked += 1
                self.good = self.bad = 0.
                self.samples = self.negative = 0
                self.sites.clear()
                return "revoked"
        return None


class Network222:
    """A finite hypothesis graph. Two provenance pools share decisions, not credit."""
    def __init__(self, mode):
        self.mode = mode
        self.memory = ChangeMemory()
        self.nodes = {}
        self.events = deque(maxlen=64)
        self.archive = [deque(maxlen=48), deque(maxlen=48)]
        self.receipts = deque(maxlen=BUFFER)
        self.examples = deque(maxlen=DEMO)
        self.imitation = ()
        self.previous_fit = 0
        self.epoch = 0
        self.disabled = False
        self.serial = 0
        self.stats = dict.fromkeys((
            "direct", "changes", "admissible", "generated", "external", "imported",
            "differentiated", "fused", "granted", "external_grants", "restored",
            "revoked", "eliminated", "external_revoked", "fusion_grants", "branch_grants",
            "competitive", "cooperative", "joint", "masked", "mask_steps", "external_votes",
            "external_pivotal", "fusion_votes", "branch_votes", "votes", "considered",
            "teacher_calls", "teacher_labels", "teacher_positive", "teacher_receipts",
            "tested", "suspended", "suspended_wrong", "wrong_records", "fits", "peak",
            "exported_grants", "rule_tests", "teacher_rejections", "tp", "tn", "fp", "fn",
            "region_grants", "region_revoked", "region_restored"), 0)

    def _log(self, t, kind, unit):
        self.events.append((t, kind, unit.uid, unit.source, unit.sign, unit.parents, unit.clauses))

    def _remove(self, t, unit):
        self.archive[unit.source].append((t, unit.source, unit.sign, unit.clauses))
        self._log(t, "eliminated", unit)
        del self.nodes[unit.uid]
        self.stats["eliminated"] += 1

    def _add(self, t, src, sign, clauses, kind, parents=()):
        clauses = tuple(sorted(tuple(sorted(clause)) for clause in clauses))
        group = [p for p in self.nodes.values() if p.source == src]
        if any(p.sign == sign and p.clauses == clauses for p in group):
            return None
        if any((s, y, rule) == (src, sign, clauses) and t-stamp < 96
               for stamp, s, y, rule in self.archive[src]):
            return None
        if len(group) >= LIMIT:
            # A demonstrated expression cannot evict a working personal one.
            spare = [p for p in group if not p.live and t-p.born >= 48 and p.uid not in parents]
            if not spare:
                return None
            self._remove(t, min(spare, key=lambda p: (p.margin, p.last, p.uid)))
        self.serial += 1
        p = Structure222(self.serial, src, t, sign, clauses, kind, parents)
        self.nodes[p.uid] = p
        self._log(t, kind, p)
        self.stats[kind] += 1
        self.stats["peak"] = max(len(self.nodes), self.stats["peak"])
        return p

    def _learn(self, t, rows, src):
        self.stats["fits"] += 1
        proposed = _proposal(rows)
        if src and proposed:
            self.imitation = proposed
        for pred, sign in proposed:
            self._add(t, src, sign, ((pred,),), "external" if src else "generated")

    def demonstrate(self, t, pairs):
        """Read opaque yes/no suggestions. No truth update, grant or current vote."""
        if not pairs:
            return
        self.stats["teacher_calls"] += 1
        self.stats["teacher_labels"] += len(pairs)
        self.stats["teacher_positive"] += sum(y for x, y in pairs)
        # Score the last demonstrator-only stump *before* training. It never
        # becomes an action through this diagnostic channel.
        if self.imitation:
            (j, k, _), yes = self.imitation[0]
            no = self.imitation[1][1]
            for x,y in pairs:
                guess = yes if x[j] <= k else no
                self.stats[("tn","fp","fn","tp")[2*y+guess]] += 1
        self.examples.extend(pairs)
        if len(self.examples) >= 40 and self.stats["teacher_calls"] % 10 == 0:
            self._learn(t, self.examples, 1)

    def sever(self, t):
        if len(self.examples) >= 40:
            self._learn(t, self.examples, 1)
        self.examples.clear()
        self.imitation = ()

    def packet(self, only_external=True):
        rules = [[p.sign, [[list(test) for test in clause] for clause in p.clauses]]
                 for p in self.nodes.values() if p.live and (p.source or not only_external)]
        return dict(format=VERSION, rules=rules[:LIMIT])

    def transplant(self, t, packet):
        entries = validate_packet(packet)
        for sign, clauses in entries:
            self._add(t, 1, sign, clauses, "imported")

    def _differentiate(self, t, group):
        if self.mode == "nosplit222":
            return
        # Only heterogeneous prospective outcomes can give rise to children.
        candidates = [p for p in group if len(p.clauses) == len(p.clauses[0]) == 1
                      and len(p.history) >= 12 and p.conflicts >= 3]
        if not candidates:
            return
        for parent in sorted(candidates, key=lambda p: (-p.conflicts, p.uid)):
            old = parent.clauses[0][0]
            self.stats["fits"] += 1
            changes = _proposal(parent.history, (old[0],), 4)
            if len(changes) < 2 or changes[0][1] == changes[1][1]:
                continue
            added = False
            for test, sign in changes:
                if parent.uid in self.nodes and self._add(
                        t, parent.source, sign, ((old, test),), "differentiated", (parent.uid,)):
                    added = True
            if added:
                break

    def _fuse(self, t, group):
        if self.mode == "nofusion222":
            return
        # Two separately admitted regions must each contribute unique support.
        # The expression remains executable without the parent nodes.
        ready = [p for p in group if p.live and len(p.clauses)==1 and p.margin > .045]
        if len(ready) < 2:
            return
        flags = {}
        for p in sorted(ready, key=lambda p: (-p.margin, p.uid)):
            mask = 0
            for x, y in self.receipts:
                mask = (mask << 1) | int(y == p.sign and covers(p.clauses, x))
            for q, other in flags.items():
                if p.sign != q.sign or (mask & ~other).bit_count() < 2 or (other & ~mask).bit_count() < 2:
                    continue
                if self._add(t, p.source, p.sign, p.clauses+q.clauses, "fused", (q.uid, p.uid)):
                    return
            flags[p] = mask

    def _reorganize(self, t):
        if len(self.receipts) < 16:
            return
        for p in list(self.nodes.values()):
            if (t-p.last > 384 or (p.revoked >= 2 and not p.live and p.samples >= 6)
                    or (not p.live and t-p.born > 224 and p.margin <= .0)):
                self._remove(t, p)
        if self.previous_fit == self.stats["admissible"]:
            return
        self.previous_fit = self.stats["admissible"]
        self._learn(t, self.receipts, 0)
        for src in (0, 1):
            self._differentiate(t, [p for p in self.nodes.values() if p.source == src])
            self._fuse(t, [p for p in self.nodes.values() if p.source == src])

    def feedback(self, t, site, old, new, feature, predicted):
        """Receipt at t grades an expression fixed no later than t-1."""
        self.stats["direct"] += 1
        if old is not None:
            y = int(old != new)
            self.stats["changes"] += y
            if feature is not None:
                z = self.stats
                z["admissible"] += 1
                if predicted is not None:
                    z["tested"] += 1
                    z["suspended"] += int(predicted)
                    z["suspended_wrong"] += int(predicted and y)
                    z["wrong_records"] += y
                self.receipts.append((feature, y))
                for p in self.nodes.values():
                    if not covers(p.clauses, feature):
                        continue
                    for i, r in enumerate(p.regions):
                        if covers(r.clauses, feature):
                            change = r.see(t, site, feature, y, self.mode=="sticky222")
                            if change:
                                z["region_grants" if change=="granted" else "region_"+change] += 1
                                self._log(t, "region"+str(i)+"_"+change, p)
                    event = p.see(t, site, feature, y, self.mode=="sticky222")
                    if event:
                        self._log(t, event, p)
                        z[event] += 1
                        if event == "revoked":
                            z["external_revoked"] += p.source
                        else:
                            z["external_grants"] += p.source
                            z["fusion_grants"] += int(p.operation=="fused")
                            z["branch_grants"] += int(p.operation=="differentiated")
                            z["exported_grants"] += int(p.operation=="imported")
        self.advance(t, old, new)

    def advance(self, t, old=None, new=None):
        self.memory.observe(t, old, new)
        if t-self.epoch >= 48:
            self.epoch = t
            self._reorganize(t)


    def eligible(self):
        return [(max(.01,p.margin), p) for p in self.nodes.values() if p.live
                and not (self.disabled and p.source)]

    def evaluate(self, x, ready, record=False):
        """At most one advocate per sign and source, never add up clones.

        All advocates have overlapping personal receipts. Agreement permits
        a bounded bonus. Disagreement competes by net advantage.
        """
        best = [None]*4
        scores = [0.]*4
        for weight, p in ready:
            i = p.source*2+p.sign
            if weight > scores[i] and (p.eligible(x) if p.live else covers(p.clauses, x)):
                scores[i], best[i] = weight, p
        n0,n1,e0,e1 = scores
        if self.mode == "solo222":
            margin = max(n1,e1)-max(n0,e0)
        else:
            margin = (max(n1,e1)+.2*min(n1,e1))-(max(n0,e0)+.2*min(n0,e0))
        suspend = margin > .06
        if record:
            z = self.stats
            z["considered"] += 1
            z["rule_tests"] += len(ready)
            if n0 or n1 or e0 or e1:
                z["votes"] += 1
                z["competitive"] += int(bool((n1 or e1) and (n0 or e0)))
                z["cooperative"] += int(bool((n1 and e1) or (n0 and e0)))
                z["joint"] += int(suspend and n1-n0 <= .06 and e1-e0 <= .06)
                z["external_votes"] += int(bool(e0 or e1))
                z["external_pivotal"] += int(suspend != (n1-n0 > .06))
                z["masked"] += int(suspend)
                for voter in best:
                    if voter:
                        z["fusion_votes"] += int(voter.operation=="fused")
                        z["branch_votes"] += int(voter.operation=="differentiated")
        return suspend, tuple(p.uid if p else 0 for p in best), margin

    def report(self):
        return dict(**self.stats, present=len(self.nodes), live=sum(p.live for p in self.nodes.values()),
                    external_live=sum(p.live and p.source for p in self.nodes.values()),
                    disabled=self.disabled, raw_labels=len(self.examples), frontier=len(self.memory.recent),
                    support=len(self.receipts))

    def graph(self):
        """Inspectable graph. References to absent parents denote historical edges."""
        return [dict(id=p.uid, origin="external" if p.source else "personal",
                     operation=p.operation, parents=p.parents, rules=p.clauses,
                     suspend=bool(p.sign), live=p.live, born=p.born, last=p.last,
                     receipts=p.samples, margin=p.margin, revoked=p.revoked,
                     regions=[dict(live=r.live, receipts=r.samples, revoked=r.revoked,
                                   margin=r.margin) for r in p.regions])
                for p in self.nodes.values()]
