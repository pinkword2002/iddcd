"""Crash after LangGraph's own writes, including the input checkpoint before START.

Only the synthetic fixture executes actions. The public endpoint never sees a
world object. All subprocesses use fresh, disposable directories.
"""
from dataclasses import asdict
from importlib.util import find_spec
from pathlib import Path
import os
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from external215 import Live215
from kernel215 import Kernel215
from mind215 import Individual215
from scenes214 import Habitat214
from state215 import dump

SCRATCH = Path(__file__).resolve().parent / ".runtime"
SEED = 841


def session(root, kind, world):
    if kind == "simulate":
        return Kernel215(root, backend="graph", mode="shadow", seed=SEED, scene="switch")
    start = dict(observe=asdict(world.public), gaps=world.gaps)
    return Live215(root, start, backend="graph", mode="shadow")


def acknowledge(world, intent):
    r = world.step(intent["action"], intent["tokens"])
    return dict(key=intent["key"], receipt=asdict(r))


def cut(root, kind, offset, nth):
    if (root.resolve().parent != SCRATCH or not root.name.startswith("graph-cut-")
            or any(root.iterdir()) or kind not in ("simulate", "request", "confirm")):
        raise ValueError("needs a fresh scratch fixture")
    world = Habitat214(SEED, "switch")
    with session(root, kind, world) as k:
        if kind == "simulate":
            k.run_until(offset)
        else:
            for _ in range(offset):
                k.confirm(acknowledge(world, k.request()["intent"]))
            if kind == "confirm":
                packet = acknowledge(world, k.request()["intent"])
        save = k.graph.saver.put
        writes = 0

        def write_then_exit(*args, **kwargs):
            nonlocal writes
            saved = save(*args, **kwargs)  # actual SQLite commit, never a stub
            writes += 1
            if writes == nth:
                os._exit(73)
            return saved

        k.graph.saver.put = write_then_exit
        if kind == "request":
            k.request()
        elif kind == "confirm":
            k.confirm(packet)
        else:
            k.step()
    raise AssertionError("checkpoint not reached")


def ledger(root):
    db = sqlite3.connect((root / "life.sqlite").as_uri() + "?mode=ro", uri=True)
    try:
        return db.execute("SELECT * FROM turns ORDER BY seq").fetchall()
    finally:
        db.close()


@unittest.skipUnless(find_spec("langgraph") is not None, "optional LangGraph environment")
class GraphCuts(unittest.TestCase):
    def check_cut(self, kind, offset, nth):
        SCRATCH.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=SCRATCH, prefix="graph-cut-") as d:
            root = Path(d).resolve()
            result = subprocess.run(
                [sys.executable, "-B", str(Path(__file__).resolve()), "_cut", d, kind,
                 str(offset), str(nth)], capture_output=True, text=True, timeout=90)
            self.assertEqual(result.returncode, 73, result.stderr[-1200:])
            before = ledger(root)
            if nth == 1:
                # At graph input, no node in this invocation may have run.
                self.assertEqual(len(before), offset + int(kind == "confirm"))
                if kind == "confirm":
                    self.assertIsNotNone(before[-1][2])
                    self.assertEqual(before[-1][3], 0)
            world = Habitat214(SEED, "switch")
            ref = Individual215(mode="shadow")
            with session(root, kind, world) as k:
                self.assertEqual(ledger(root), before, "opening a graph advanced the primary ledger")
                if kind == "request" and nth == 1:
                    self.assertEqual(k.request()["status"], "new")
                for n in range(1, offset+3):
                    action = ref.decide(world.public, world.gaps)
                    receipt = world.step(action, ref.last["tokens"])
                    ref.receive(receipt)
                    if n <= k.log.done:
                        event = k.event(n)
                    elif kind == "simulate":
                        event = k.step()
                    else:
                        response = k.request()
                        if response["status"] == "settled":
                            event = response["event"]
                        else:
                            intent = response["intent"]
                            self.assertEqual(k.request(), dict(status="reconcile", intent=intent))
                            packet = dict(key=intent["key"], receipt=asdict(receipt))
                            event = k.confirm(packet)
                            self.assertEqual(k.confirm(packet), event)
                    self.assertEqual(event["seq"], n)
                    self.assertEqual(dump(event["receipt"]), dump(asdict(receipt)))
                self.assertEqual(k.log.done, offset+2)
                self.assertEqual(k.agent.queries, ref.queries)
                self.assertEqual(k.agent.tokens, ref.tokens)

    def test_input_first_and_later_turn(self):
        for kind in ("request", "confirm", "simulate"):
            for offset in (0, 1):
                with self.subTest(kind=kind, offset=offset):
                    self.check_cut(kind, offset, 1)

    def test_after_start(self):
        for kind, nth in (("request", 3), ("confirm", 2), ("simulate", 4), ("simulate", 5)):
            with self.subTest(kind=kind, write=nth):
                self.check_cut(kind, 1, nth)


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "_cut":
        cut(Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
    else:
        unittest.main()
