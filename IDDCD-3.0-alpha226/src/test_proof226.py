"""Differential and negative tests. Only this file imports the system under test."""
from copy import deepcopy
from collections import Counter
import json
from pathlib import Path
from random import Random
import unittest

import proof226 as p


ARCHIVE = Path(__file__).with_name("proof226.json")
COLUMNS = ("t", "lens", "high", "proposed", "rights", "source", "before",
           "released", "legacy", "hold", "voted", "mask")


def development():
    from calibrate221 import world
    from lab225 import monitored, receipt, bitmask
    from mind226 import Individual226
    from scenarios221 import SITE

    seed, stream, cut, steps = 32600000, 317, 1024, 2240
    agent = Individual226(stream=stream)
    env, parts = world(seed, "pair", steps)
    events, rows = [], []
    with monitored() as tools:
        for part in parts:
            for _ in range(part.count):
                high = max(env.gaps) >= .75
                _, hit = receipt(agent, env, part, tools)
                t = agent.t
                if hit:
                    events.append((t, SITE[hit[0]], *hit[1:]))
                if t > cut:
                    z = agent._report226
                    rows.append(dict(t=t, high=high, lens=bitmask(agent._lens221),
                                     proposed=bitmask(z["proposed"]), rights=z["rights"],
                                     source=z["source"], before=bitmask(z["before"]),
                                     released=bitmask(z["released"]), legacy=bitmask(z["legacy"]),
                                     hold=bitmask(agent._report225["hold"]),
                                     voted=bitmask(agent._report225["voted"]),
                                     mask=bitmask(agent._report222["mask"])))
    network = agent.report222()
    teacher = {k: network[k] for k in ("teacher_calls", "teacher_labels",
                                       "teacher_positive", "teacher_receipts")}
    final = agent.report226()
    del final["duration"]
    result = p.verify(events, rows, steps=steps, cut=cut, final=final, teacher=teacher)
    return dict(scope="development only", seed=seed, stream=stream, scene="pair", cut=cut,
                steps=steps, events=events, columns=COLUMNS,
                plans=[[row[k] for k in COLUMNS] for row in rows],
                final=final, teacher=teacher, result=result)


def example(mode, cut=181):
    """Exercise the tested components on a private synthetic tape, no calendar."""
    from expiry225 import Quarantine225
    from rights226 import Rights226
    from rival222 import Teacher222

    original = None if mode == "native226" or not cut else Teacher222()
    g = Rights226("adaptive225", 11, cut if original else 0)
    q = Quarantine225()
    coin = Random("222/negative-control/11")
    schedule = Random(32600091)
    events, rows, book, labels = [], [], {}, {}
    def bits(sites):
        return sum(1 << s for s in sites)
    for t in range(1, cut+129):
        if t > cut:
            lens = {s for s in book if (s+t) % 9 == 0}
            legacy = q.held(t-1, book, lens)
            g.high = bool(t % 2)
            if mode == "empty226":
                g.program.rights = 0
                hold = legacy
                z = dict(rights=0, before=legacy, released=(), proposed=(), source="225")
            else:
                _, hold, z = g.arbitrate(t-1, book, lens, legacy, mode)
            g.record(z, dict(hold=hold, new=hold, voted=()), hold)
            rows.append(dict(t=t, lens=bits(lens), high=g.high, legacy=bits(legacy),
                             proposed=bits(z["proposed"]), rights=z["rights"], source=z["source"],
                             before=bits(z["before"]), released=bits(z["released"]),
                             voted=0, hold=bits(hold), mask=bits(hold)))
        event = None
        if t <= cut+56 and t % 7:
            s = schedule.randrange(20)
            x = book[s][0] if s in book else None
            y = (s+t//18) % 5
            event = (s, x, y)
            events.append((t, *event))
            book[s] = y, None, t-1, None
            g.feedback(t, s, x, y, None, None)
            if original:
                original.observe(t, s, x, y)
        else:
            g.advance(t)
        q.observe(t, book, event)
        if original:
            if not t % 4 and g.memory.recent:
                offered = original.mask(t, book)
                answers = [int(s in offered) for s in book]
                if mode == "sham226":
                    coin.shuffle(answers)
                labels[t] = bits(s for s, y in zip(book, answers, strict=True) if y), len(book)
                g.program.add(t, answers)
            if t == cut:
                g.disconnect(True)
                original = None
        g.after(t, original is not None)
    final = dict(program=g.program.report(), sources=g.ranking, selected=g.selected, release=g.opens)
    diagnostics = p.verify(events, iter(rows), steps=t, cut=cut, mode=mode, stream=11, final=final)
    return events, labels, diagnostics


class Reconstruction(unittest.TestCase):
    def test_development_matches_recording(self):
        data = json.loads(json.dumps(development()))
        self.assertEqual(data, json.loads(ARCHIVE.read_bytes()))
        self.assertEqual(data["result"]["empty_takeover"], 241)
        self.assertEqual(data["result"]["empty_over_legacy"], 78)
        self.assertEqual(data["result"]["lens_checks"], 46)
        self.assertEqual(data["result"]["expr"], [2, 0, 24, 6])
        self.assertEqual(p.check_sample()["checked"], data["result"]["checked"])
        hits = {e.t: e for e in p._hits(data["events"], data["steps"])}
        schedule = p._labels(hits, 1024, "adaptive226", None)
        book, labels, positives = {}, Counter(), Counter()
        for t in range(1, 1025):
            if t in hits:
                book[hits[t].bit] = t
            if t in schedule:
                labels.update(book.items())
                positives.update((b, u) for b, u in book.items() if schedule[t][0] & b)
        self.assertEqual((sum(labels.values()), len(labels)), (3963, 291))
        self.assertEqual((sum(positives.values()), len(positives), max(positives.values())),
                         (1525, 157, 47))

    def test_components_in_each_mode(self):
        for mode in (*p.MODES, "no_teacher"):
            with self.subTest(mode=mode):
                if mode == "no_teacher":
                    example("adaptive226", 0)
                    continue
                events, labels, result = example(mode)
                if mode != "native226":
                    hits = {e.t:e for e in p._hits(events, 309)}
                    self.assertEqual(p._labels(hits, 181, mode, 11), labels)
                if mode in ("mute226", "empty226", "native226"):
                    self.assertEqual(result["takeovers"], 0)
                if mode == "nonempty226":
                    self.assertEqual(result["empty_takeover"], 0)
                if mode == "adaptive226":
                    self.assertEqual(result["ties"], 15)
                    self.assertEqual(result["expr"], (2, 0, 24, -1))
                    self.assertEqual((result["train"], result["valid"]), (1., 10/11))

    def test_pre_update_authority_revocation_and_recovery(self):
        from induce226 import Clause226, Induction226
        student = Induction226(0)
        clock = p._Clock((2, 1, 24, -1))
        student.chosen = Clause226(clock.rule)
        student.holdout = student.chosen.offered = student.chosen.matched = 4
        student.finish(True)
        signals = [(i+1, i, None, 0) for i in range(5)]
        book = [0]*5
        for i, good in enumerate([True]*6+[False]*30+[True]*16):
            for site, change in ((4, True), (i % 4, good)):
                prev = book[site]
                book[site] ^= int(change)
                signals.append((len(signals)+1, site, prev, book[site]))
        evidence, transitions = p._Evidence(), []
        for hit in p._hits(signals, len(signals)):
            before = evidence.live
            evidence.observe(clock, hit, True)
            student.receive(hit.t, hit.bit, hit.old, hit.new, hit.previous)
            self.assertEqual((evidence.live, evidence.confidence, evidence.checked),
                             (student.live, student.confidence(), student.checked))
            if before != evidence.live:
                transitions.append(hit.t)
        self.assertEqual(transitions, [10, 39, 88])
        self.assertEqual((evidence.grants, evidence.revoked), (2, 1))

    def test_all_rules_and_version_boundaries(self):
        from induce226 import Clause226, GRAMMAR
        from expiry225 import Quarantine225
        self.assertEqual(set(p.RULES), set(GRAMMAR))
        self.assertEqual(len(p.RULES), 224)
        stream, _, _ = example("adaptive226")
        hits = {e.t:e for e in p._hits(stream, 309)}
        programs = [(Clause226(r), p._Clock(r)) for r in p.RULES]
        active, q, book = {}, Quarantine225(), {}
        for t in range(1, 310):
            e = hits.get(t)
            event = None
            if e:
                s = e.bit.bit_length()-1
                book[s] = e.new, None, t-1, None
                event = s, e.old, e.new
                p._quarantine(active, e)
            q.observe(t, book, event)
            self.assertEqual(sum(1<<s for s in q.held(t, book, ())),
                             sum(b for b, (_, due, _) in active.items() if due > t))
            for original, replay in programs:
                if e:
                    if e.old is not None:
                        original.mark(t, e.previous, e.old, e.new)
                    replay.update(e)
                expected = sum(1<<s for s in original.mask(t, book, ()))
                self.assertEqual(replay.mask(t), expected, (t, original.expr))

    def test_missing_and_expired_support(self):
        report = p.verify([], [], cut=128, steps=128)
        self.assertEqual(report["ties"], 224)
        self.assertIsNone(report["expr"])
        events, _, _ = example("adaptive226")
        old = [e for e in events if e[0] <= 105]
        report = p.verify(old, [], cut=256, steps=256)
        self.assertEqual(report["train"], 1.)
        self.assertIsNone(report["expr"])
        self.assertEqual(report["valid"], 0.)
        one = [(1, 0, None, 0), (2, 1, None, 0), (4, 1, 0, 1)]
        self.assertEqual(p.verify(one, [], cut=72, steps=72)["teacher_calls"], 16)

    def test_refuses_altered_plans_and_reports(self):
        sample = json.loads(ARCHIVE.read_bytes())
        rows = [dict(zip(COLUMNS, v, strict=True)) for v in sample["plans"]]
        def run(ev=sample["events"], plans=rows, final=sample["final"], teacher=sample["teacher"]):
            return p.verify(ev, plans, steps=2240, final=final, teacher=teacher)
        for k in COLUMNS:
            if k == "high":  # supplied pre-action data, not inferred from role receipts
                continue
            changed = rows[:]
            bad = "unknown" if k == "source" else rows[0][k] ^ (1<<20)
            changed[0] = rows[0] | {k:bad}
            with self.subTest(k=k), self.assertRaises(ValueError):
                run(plans=changed)
        for bad in (rows[:-1], rows+[False], rows[1:]+rows[:1]):
            self.assertRaises(ValueError, run, plans=bad)
        damaged = deepcopy(sample["events"])
        damaged[0][2] = 4
        self.assertRaises(ValueError, run, ev=damaged)
        self.assertRaises(ValueError, run, ev=sample["events"][::-1])
        wrong = deepcopy(sample["final"])
        wrong["program"]["expr"][2] += 1
        self.assertRaises(ValueError, run, final=wrong)
        self.assertRaises(ValueError, run, teacher=sample["teacher"] | {"teacher_calls":0})


if __name__ == "__main__":
    unittest.main()
