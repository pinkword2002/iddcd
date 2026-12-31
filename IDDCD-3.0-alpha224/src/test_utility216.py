"""Black-box challenges for the 12-receipt experiment. No study output is imported."""
from collections import defaultdict, deque
from copy import deepcopy
from dataclasses import replace
from random import Random
from statistics import fmean
from unittest import TestCase
from unittest.mock import patch

from memory215 import event215
from scenes214 import Habitat214
from utility216 import Outcome216, audit_arm


class Probe(Outcome216):
    """Capture the offer immediately before the choice, without consulting a score."""
    offer = None

    def _memory(self, site, role, prior, base, best_other, sensitivity, d, urgent):
        if self.offer is not None:
            raise AssertionError("duplicate memory decision")
        lead = base >= best_other
        eligible = (bool(self.episodes) and not self.locked and role is not None
                    and (role in self.focal or lead) and len(self.reg.costs) < 10
                    and .16 * sensitivity > abs(base - best_other))
        self.offer = (self._trace["strategy"], lead, eligible)
        return super()._memory(site, role, prior, base, best_other, sensitivity, d, urgent)


def denied(*args, **kwargs):
    raise AssertionError("unobserved habitat accessed during public processing")


def snapshot(a):
    return (a.t, a.draws, a.complete, a.queries215, a.encoded, a.models.n,
            deepcopy(a.active_window), deepcopy(a.last_score), a.trace216,
            a.coins.getstate(), deepcopy(a.credits))


def discounted(history):
    """Explicit sums over past completed windows, without the controller's recursion."""
    terms = [(.97**i, reward, gamma) for i, (reward, gamma) in enumerate(reversed(history))]
    return (sum(w for w, _, _ in terms), sum(w*r for w, r, _ in terms),
            sum(w*g for w, _, g in terms))


class TestUtility216(TestCase):
    def replay(self, seed, learn, empty_index=False):
        a = Probe(seed+8, learn=learn)
        w = Habitat214(seed, "switch")
        coins = Random(seed+8)
        global_log, local = [], defaultdict(list)
        start, series = None, []
        calls, paid = deque(maxlen=32), deque(maxlen=32)
        opened, suppressed, both = 0, 0, set()

        for t in range(1, 1025):
            o, d = w.public, w.gaps
            requests = []

            def index(site, seq):
                requests.append((site, seq))
                return [] if empty_index else [row["id"] for row in a.episodes]

            a.offer = None
            before, previous = a.queries215, deepcopy(a.last_score)
            with patch.object(Habitat214, "__getattribute__", denied):
                act = a.decide(o, d, lookup=index)
                issued = snapshot(a)
                self.assertEqual(a.decide(o, d, lookup=denied), act)
                self.assertEqual(snapshot(a), issued)

            trace = a.trace216
            read = a.queries215 - before
            self.assertEqual(read, len(requests))
            self.assertEqual(read, trace["read"])
            self.assertIn(read, (0, 1))
            if read:
                self.assertEqual(requests, [(o.site, t)])
            if empty_index:
                self.assertFalse(a.refs)
            calls.append(read)
            paid.append(int(act == 6))
            self.assertLessEqual(sum(calls), 3)  # at least 12 decisions between calls
            self.assertLessEqual(sum(paid), 2)
            self.assertLessEqual(len(a.refs), 4)
            self.assertLessEqual(a.last["expanded"], 6)
            self.assertLessEqual(a.last["valued"], 7)
            self.assertLessEqual(a.last["calls"], 1)

            offer = bool(a.offer and a.offer[2])
            if start is None and offer:
                opened += 1
                start, series, context, initial = t, [], a.offer[:2], fmean(d)
                assignment = trace["window216"]
                self.assertEqual((assignment["start"], assignment["read"]), (start, read))
                both.add(read)
                n, r, g = discounted(local[context])
                m, _, total = discounted(global_log)
                center = r / (n + 8.)
                q = (g + 8.*total/(m + 16.))/(n + 8.)
                p = min(.80, max(.20, .5 + 40.*(q - .001))) if learn else .5
                self.assertAlmostEqual(assignment["center"], center, places=12)
                self.assertAlmostEqual(assignment["q"], q, places=12)
                self.assertAlmostEqual(assignment["p"], p, places=11)
                self.assertEqual(read, int(coins.random() < p))
                assigned = read
            else:
                suppressed += int(offer)
                self.assertEqual(read, 0)
            self.assertEqual(a.coins.getstate(), coins.getstate())
            self.assertEqual(a.draws, opened)
            self.assertEqual(a.complete, len(global_log))
            self.assertEqual(a.last_score, previous)

            receipt = w.step(act, a.last["tokens"])
            if start is not None and len(series) in (0, 5, 11):
                for offset in (-1, 1):
                    if receipt.serial + offset < 1:
                        continue
                    invalid = replace(receipt, serial=receipt.serial + offset)
                    with self.assertRaises((ValueError, RuntimeError)):
                        a.receive(invalid)
                    self.assertEqual(snapshot(a), issued)
            with patch.object(Habitat214, "__getattribute__", denied):
                a.receive(receipt)
            if start is not None:
                series.append(fmean(receipt.gaps))
            if start is not None and len(series) == 12:
                reward = initial - fmean(series)
                # Horvitz-Thompson form, computed without the compact gamma expression.
                gamma = (reward-center)/p if assigned else (center-reward)/(1.-p)
                s = a.last_score
                self.assertEqual((s["start"], s["stop"], s["read"]), (start, t, assigned))
                for key, value in (("p", p), ("center", center),
                                   ("reward", reward), ("gamma", gamma)):
                    self.assertAlmostEqual(s[key], value, places=11)
                local[context].append((reward, gamma))
                global_log.append((reward, gamma))
                start = None
                settled = snapshot(a)
                with self.assertRaises((ValueError, RuntimeError)):
                    a.receive(receipt)
                self.assertEqual(snapshot(a), settled)
            else:
                self.assertEqual(a.last_score, previous)
            self.assertEqual(a.active_window is None, start is None)
            self.assertEqual(a.complete, len(global_log))
            self.assertEqual(a.draws, a.complete + int(start is not None))
            self.assertEqual(a.encoded, a.models.n)

        self.assertGreaterEqual(a.complete, 8)
        self.assertGreater(suppressed, 0)
        self.assertEqual(both, {0, 1})
        self.assertGreaterEqual(len(local), 2)

    def test_adaptive_weights_and_preassignment_center(self):
        self.replay(2168320, True)

    def test_half_probability_and_empty_reads_still_count(self):
        self.replay(2168321, False, empty_index=True)


    def test_terminal_receipt_changes_only_the_assigned_return(self):
        a = Outcome216(2168333)
        w = Habitat214(2168322, "burst")
        for _ in range(256):
            act = a.decide(w.public, w.gaps)
            receipt = w.step(act, a.last["tokens"])
            if a.active_window and receipt.serial == a.active_window["start"]+11:
                break
            a.receive(receipt)
        else:
            self.fail("no terminal receipt available")
        self.assertEqual((a.draws, a.complete, a.last_score, a.credits), (1, 0, None, {}))
        b = deepcopy(a, {id(a.port.bank): a.port.bank})
        shifted = replace(receipt, gaps=tuple(x + .5*(1.-x) for x in receipt.gaps))
        delta = (fmean(receipt.gaps) - fmean(shifted.gaps))/12.
        self.assertLess(delta, 0.)
        a.receive(receipt)
        b.receive(shifted)
        x, y = a.last_score, b.last_score
        for key in ("p", "read", "q", "initial", "center", "start", "context"):
            self.assertEqual(x[key], y[key])
        self.assertAlmostEqual(y["reward"] - x["reward"], delta)
        weight = 1./x["p"] if x["read"] else -1./(1.-x["p"])
        self.assertAlmostEqual(y["gamma"] - x["gamma"], weight*delta)

    def test_epoch_abandons_open_window_without_refunding_or_reseeding(self):
        a = Outcome216(2168334)
        w = Habitat214(2168323, "clean")
        for _ in range(512):
            act = a.decide(w.public, w.gaps)
            receipt = w.step(act, a.last["tokens"])
            unfinished = a.active_window
            if (a.complete and unfinished and unfinished["read"] and
                    receipt.serial == unfinished["start"] + 2 and receipt.after.meter is None):
                break
            a.receive(receipt)
        else:
            self.fail("no mid-window request")
        before = snapshot(a)
        with self.assertRaises((ValueError, RuntimeError)):
            a.enter()
        self.assertEqual(snapshot(a), before)
        a.receive(receipt)
        self.assertTrue(a.credits)
        self.assertTrue(a.reg.costs)
        conserved = (a.t, a.queries215, a.coins.getstate(), tuple(a.reg.costs), tuple(a.audits))
        a.enter()
        self.assertEqual(conserved, (a.t, a.queries215, a.coins.getstate(),
                                      tuple(a.reg.costs), tuple(a.audits)))
        self.assertEqual((a.epoch, a.draws, a.complete, a.last_score, a.active_window, a.credits),
                         (1, 0, 0, None, None, {}))
        for _ in range(11):
            act = a.decide(w.public, w.gaps)
            info = a.trace216.get("window216")
            if info is not None:
                self.assertEqual((info["center"], info["q"]), (0., 0.))
            a.receive(w.step(act, a.last["tokens"]))
            self.assertEqual((a.complete, a.credits, a.last_score), (0, {}, None))

    def test_strict_positive_margin_and_budget_before_randomization(self):
        # Isolate edge cases not identified by naturally sparse openings.
        site = (False, 0, 1)
        for debit, gap in ((10, .01), (0, .16), (0, .30)):
            with self.subTest(debit=debit, gap=gap):
                a = Outcome216(2168335)
                a.t = 50
                a.focal = (0, 1)
                a.episodes.append(event215("A", 0, 42, site, 4, False))
                a._trace = dict(strategy="economy", axis=None)
                a.reg.costs.extend(range(50-debit, 50))
                rng = a.coins.getstate()
                result = a._memory(site, 0, .5, gap, 0., 1., (.3,)*5, False)
                self.assertEqual(result, gap)
                self.assertEqual((a.draws, a.active_window, a.queries215), (0, None, 0))
                self.assertEqual(rng, a.coins.getstate())

    def test_administrative_cut_at_4096(self):
        # Independent synthetic records, with no import of results or study streams.
        stream = 2168337
        read = Random(stream).random() < .5

        def arm(start, complete):
            n = 12 if complete else 4097-start
            trial = dict(start=start, context=("economy", False), read=read,
                         p=.5, q=0., center=0., initial=.5, total=n*.25)
            if complete:
                trial.update(stop=start+11, reward=.25, gamma=.5 if read else -.5)
            return dict(reads=int(read), trials=[trial] if complete else [],
                        unfinished=None if complete else trial)

        audit_arm(arm(4085, True), stream, False)
        audit_arm(arm(4086, False), stream, False)
        with self.assertRaises(AssertionError):
            audit_arm(arm(4085, False), stream, False)
        with self.assertRaises(AssertionError):
            audit_arm(arm(4086, True), stream, False)
        partial = arm(4086, False)
        partial["unfinished"]["gamma"] = 0.
        with self.assertRaises(AssertionError):
            audit_arm(partial, stream, False)

    def test_external_assignment_prohibited(self):
        a = Outcome216(2168336)
        w = Habitat214(2168324, "switch")
        initial = snapshot(a)
        for assignment in ("read", "skip"):
            with self.assertRaises(ValueError):
                a.decide(w.public, w.gaps, intervention=assignment)
            self.assertEqual(initial, snapshot(a))


if __name__ == "__main__":
    import unittest
    unittest.main()
