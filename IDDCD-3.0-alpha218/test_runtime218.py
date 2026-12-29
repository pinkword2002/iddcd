"""Receipt and replay boundaries for Alpha 218. Development worlds only."""
from contextlib import closing, redirect_stdout
from dataclasses import asdict
from io import StringIO
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from benefit217 import HORIZON
from foresight218 import Timing218, WINDOW
from journal215 import FORMAT, PERIOD
from kernel217 import Kernel217
from kernel218 import Kernel218, Live218
from mind218 import Individual218, MODES
from run218 import main
from scenes217 import World217
from state215 import decode_state, dump, encode_state


def advance(a, w):
    action = a.decide(w.public, w.gaps)
    a.receive(w.step(action, a.last["tokens"]))


class Fault(Exception):
    """Interrupt a local test between a verified receipt and the durable commit."""


class Runtime218(unittest.TestCase):
    def test_defaults_and_previous_modes(self):
        output = StringIO()
        with redirect_stdout(output):
            main(["demo", "--until", "4", "--seed", "2180450"])
        report = json.loads(output.getvalue().splitlines()[-1])
        self.assertEqual((report["version"], report["mode"], report["settled"]),
                         ("218", "shadow", 4))
        self.assertNotIn("progress218", report)
        with TemporaryDirectory() as directory:
            w = World217(2180450, "switch")
            start = dict(observe=asdict(w.public), gaps=w.gaps)
            with Live218(Path(directory)/"stream", start) as k:
                self.assertEqual(k.agent.arm, "shadow")
                self.assertNotIn("trace218", k.request()["intent"])
            for mode in ("shadow", "adaptive", "adaptive217", *MODES):
                with self.subTest(mode=mode):
                    with Kernel218(Path(directory)/mode, mode=mode, seed=2180450) as k:
                        event = k.step()
                        self.assertEqual(k.agent.arm, mode)
                        self.assertEqual(len(event["six"]), 6)
                        self.assertEqual("trace218" in event, mode in MODES)
                        self.assertEqual("progress218" in k.status(), mode in MODES)

    def test_pending_intent_snapshot(self):
        a, w = Individual218(), World217(2180451, "patch")
        self.assertEqual(a.arm, "adaptive218")
        self.assertIsInstance(a.timing218, Timing218)
        for _ in range(640):
            action = a.decide(w.public, w.gaps)
            trace = a.trace218
            if trace["timing"] is None:
                a.receive(w.step(action, a.last["tokens"]))
                continue
            raw = encode_state(a)
            trace["timing"]["net"] = "modified"
            self.assertNotEqual(trace, a.trace218)
            with self.assertRaises(RuntimeError):
                a.freeze()
            with self.assertRaises(ValueError):
                a.enter()
            self.assertEqual(raw, encode_state(a))
            other = decode_state(raw)
            self.assertIsInstance(other.timing218, Timing218)
            self.assertEqual(other.decide(w.public, w.gaps), action)
            self.assertEqual(encode_state(other), raw, "repeated choice changed the pending offer")
            r = w.step(action, a.last["tokens"])
            a.receive(r)
            other.receive(r)
            self.assertEqual(encode_state(a), encode_state(other))
            return
        self.fail("no timing invitation observed")

    def test_external_check_now_is_requested_once(self):
        w, reference = World217(2180452, "patch"), Individual218()
        start = dict(observe=asdict(w.public), gaps=w.gaps)
        with TemporaryDirectory() as directory:
            def connect():
                return Live218(directory, start, mode="adaptive218")
            with connect() as k:
                for _ in range(896):
                    action = reference.decide(w.public, w.gaps)
                    signal = k.request()
                    event = signal["intent"]
                    self.assertEqual(signal["status"], "new")
                    self.assertEqual(event["action"], action)
                    self.assertEqual(dump(event["trace218"]), dump(reference.trace218))
                    self.assertEqual(len(event["six"]), 6)
                    decision = event["trace218"]["timing"]
                    if event["seq"] > PERIOD and decision and decision["chosen"]:
                        self.assertEqual(decision["start"], event["seq"])
                        self.assertEqual(decision["origin"], list(w.public.site))
                        self.assertEqual(event["trace217"]["offer"]["kind"], "cross")
                        self.assertTrue(event["trace217"]["offer"]["chosen"])
                        state = encode_state(k.agent)
                        self.assertEqual(k.request(), dict(status="reconcile", intent=event))
                        self.assertEqual(encode_state(k.agent), state)
                        break
                    receipt = w.step(action, event["tokens"])
                    reference.receive(receipt)
                    k.confirm(dict(key=event["key"], receipt=asdict(receipt)))
                else:
                    self.fail("no active cross-check after the first checkpoint")
            with connect() as k:
                self.assertGreater(k.restored, 0)
                self.assertEqual(encode_state(k.agent), state)
                self.assertEqual(k.request(), dict(status="reconcile", intent=event))
                with self.assertRaises(RuntimeError):
                    k.execute()
                receipt = w.step(action, event["tokens"])
                packet = dict(key=event["key"], receipt=asdict(receipt))
                with self.assertRaises(ValueError):
                    k.confirm(dict(packet, key="wrong"))
                self.assertEqual(encode_state(k.agent), state)
                reference.receive(receipt)
                done = k.confirm(packet)
                self.assertEqual(k.confirm(packet), done)
                self.assertEqual(encode_state(k.agent), encode_state(reference))
            with connect() as k:
                self.assertEqual(k.confirm(packet), done)
                self.assertEqual(encode_state(k.agent), encode_state(reference))
                # A duplicate can also arrive after the next choice is pending.
                newer = k.request()["intent"]
                pending = encode_state(k.agent)
                self.assertEqual(k.confirm(packet), done)
                self.assertEqual(k.request()["intent"], newer)
                self.assertEqual(encode_state(k.agent), pending)

    def test_delayed_credit_once_after_interrupted_settlement(self):
        # Interruption after in-memory learning must not count a reward twice.
        with TemporaryDirectory() as directory:
            options = dict(scene="outage", seed=2180453)
            def fault(stage):
                if stage == "before_settle" and k.agent.t == due:
                    raise Fault
            due = None
            with Kernel218(directory, **options, fault=fault) as k:
                for _ in range(640):
                    event = k.step()
                    choice = event["trace218"]["timing"]
                    if choice and not choice["chosen"]:
                        due = event["seq"] + HORIZON - 1
                        break
                self.assertIsNotNone(due, "no opportunity to learn from waiting")
                k.run_until(due-1)
                before = k.agent.progress218()["completed"]
                k.issue()
                packet = k.execute()
                pending = encode_state(k.agent)
                with self.assertRaises(Fault):
                    k.settle(packet)
                self.assertEqual(k.log.done, due-1)
                self.assertEqual(k.agent.progress218()["completed"], before+1)
                expected = encode_state(k.agent)
            with Kernel218(directory, **options) as k:
                self.assertEqual(k.status()["phase"], "effect")
                self.assertEqual(encode_state(k.agent), pending)
                self.assertEqual(k.execute(), packet)
                receipt = k.settle(packet)
                self.assertEqual(encode_state(k.agent), expected)
                self.assertEqual(k.settle(packet), receipt)
                self.assertEqual(encode_state(k.agent), expected)
                self.assertEqual(k.agent.progress218()["completed"], before+1)
            with Kernel218(directory, **options, rebuild=True) as k:
                self.assertEqual(encode_state(k.agent), expected)
                self.assertTrue(k.rebuilt)
                self.assertEqual(k.event(due), receipt)
            with Kernel218(directory, **options) as k:
                self.assertEqual(k.restored, due)
                self.assertEqual(encode_state(k.agent), expected)

    def test_freeze_and_new_epoch_drop_unfinished_outcomes(self):
        a, w = Individual218(), World217(2180454, "patch")
        for _ in range(640):
            advance(a, w)
            progress = a.progress218()
            if progress["completed"] and progress["pending"]:
                break
        self.assertTrue(progress["completed"] and progress["pending"])
        original = encode_state(a)
        fresh = decode_state(original)
        fresh.enter()
        self.assertEqual(fresh.epoch, a.epoch+1)
        self.assertEqual(fresh.progress218()["pending"], 0)
        self.assertEqual(fresh.progress218()["invited"], 0)
        self.assertEqual(encode_state(a), original)
        a.freeze()
        self.assertEqual(a.progress218()["pending"], 0)
        snapshot = encode_state(a)
        frozen = decode_state(snapshot)
        before = encode_state(frozen.timing218)
        for _ in range(2*HORIZON):
            advance(frozen, w)
            self.assertIsNone(frozen.trace218["timing"])
        self.assertEqual(encode_state(frozen.timing218), before)
        self.assertEqual(frozen.progress218()["completed"], progress["completed"])

    def test_legacy_roundtrip_under_new_codec(self):
        with TemporaryDirectory() as root:
            for mode in ("shadow", "adaptive", "adaptive217"):
                with self.subTest(mode=mode):
                    cfg = dict(seed=2180463, scene="switch", mode=mode)
                    path = Path(root)/mode
                    with Kernel217(path, **cfg) as old:
                        old.run_until(PERIOD+2)
                        expected = encode_state((old.agent, old._world))
                    with Kernel218(path, **cfg) as current:
                        self.assertEqual((current.restored, current.replayed), (PERIOD, 2))
                        self.assertEqual(encode_state((current.agent, current._world)), expected)
                        self.assertNotIn("trace218", current.step())
                        expected = encode_state((current.agent, current._world))
                    with Kernel217(path, **cfg) as old:
                        self.assertEqual(encode_state((old.agent, old._world)), expected)

    def test_migration_preserves_exclusion_and_expiry_on_absolute_clock(self):
        a, w = Individual218(), World217(2180460, "outage")
        seen = set()
        for _ in range(640):
            advance(a, w)
            choice = a.trace218["timing"]
            if (a.t < PERIOD or not choice or choice["chosen"] in seen or
                    w.public.meter is not None):
                continue
            launched = choice["chosen"]
            seen.add(launched)
            with self.subTest(launched=launched):
                b, nxt = decode_state(encode_state((a, w)))
                t = b.t
                self.assertEqual(choice["start"], t)
                b.enter()
                self.assertEqual((b.t, b.epoch, b.timing218.until),
                                 (t, a.epoch+1, t+WINDOW-1))
                self.assertEqual(tuple(b.benefit.cross_ticks), tuple(a.benefit.cross_ticks))
                self.assertEqual(tuple(b.audits), tuple(a.audits))
                self.assertEqual(tuple(b.reg.costs), tuple(a.reg.costs))
                self.assertEqual(b.benefit.coins.getstate(), a.benefit.coins.getstate())
                self.assertFalse(b.hold or b.benefit.active or b.timing218.pending)
                self.assertIsNone(b._commit217)

                # Isolate the time gate. A fresh map need not have an eligible
                # alternate station immediately when the gate first reopens.
                gate = decode_state(encode_state(b.timing218))
                offer = a.trace217["offer"]
                for lag in range(1, WINDOW):
                    with self.assertRaises(RuntimeError):
                        gate.open(dict(choice, start=t+lag), dict(offer, start=t+lag))
                self.assertEqual(gate.invited, 0)
                gate.open(dict(choice, start=t+WINDOW), dict(offer, start=t+WINDOW))
                self.assertEqual(gate.invited, 1)
                for lag in range(1, 33):
                    advance(b, nxt)
                    self.assertEqual(b.t, t+lag)
                    if lag < WINDOW:
                        self.assertIsNone(b.trace218["timing"])
                    self.assertEqual(t in b.benefit.cross_ticks, launched and lag < 32)
            if len(seen) == 2:
                break
        self.assertEqual(seen, {False, True})

    def test_journal_rejects_policy_and_build_mismatch(self):
        with TemporaryDirectory() as directory:
            cfg = dict(scene="switch", seed=2180455)
            with Kernel218(directory, **cfg) as k:
                k.run_until(PERIOD+1)
                meta = json.loads(k.log.db.execute("SELECT config FROM meta").fetchone()[0])
                self.assertEqual(meta["schema"], FORMAT)
                self.assertEqual(FORMAT, "218.1")
                self.assertEqual(len(meta["build"]), 64)
            with self.assertRaises(ValueError):
                Kernel218(directory, mode="adaptive217", **cfg)
            with Kernel218(directory, **cfg) as k:
                self.assertEqual((k.restored, k.replayed), (PERIOD, 1))
                db_path = k.log.root/"life.sqlite"
            for field, change in (("schema", "217.1"), ("build", "0"*64)):
                with self.subTest(field=field):
                    with closing(sqlite3.connect(db_path)) as db, db:
                        bad = dict(meta, **{field: change})
                        db.execute("UPDATE meta SET config=?", (dump(bad),))
                    with self.assertRaises(ValueError):
                        Kernel218(directory, **cfg)


if __name__ == "__main__":
    unittest.main()
