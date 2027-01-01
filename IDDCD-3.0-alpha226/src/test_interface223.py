"""The public status can change names without changing any inference or journal event."""
from contextlib import redirect_stdout
from dataclasses import asdict
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main

from iddcd223 import Kernel223,Live223,main as run
from kernel223 import Kernel223 as Original,study_id
from mind223 import MODES
from world221 import World221


class Interface(TestCase):
    def test_displayed_mode_for_every_policy(self):
        with TemporaryDirectory() as root:
            for mode in (*MODES,"shadow","adaptive222"):
                with Kernel223(Path(root)/mode,mode=mode) as kernel:
                    status=kernel.status()
                    self.assertEqual((status["study"],status["mode"]),(study_id(),mode))
                    if mode in MODES:
                        self.assertEqual(status["base_mode"],kernel.agent.arm)
                        self.assertEqual(status["mode"],kernel.agent.network222.variant)
                    else:
                        self.assertNotIn("base_mode",status)

    def test_shared_journal_identity(self):
        with TemporaryDirectory() as path:
            with Original(path,mode="adaptive223") as old:
                old.run_until(3)
                e=old.issue()
            with Kernel223(path,mode="adaptive223") as updated:
                self.assertEqual(e,updated.issue())
                updated.settle(updated.execute())
                state=updated.status()
                self.assertEqual((state["mode"],state["base_mode"]),("adaptive223","adaptive222"))
            with Original(path,mode="adaptive223") as old:
                self.assertEqual(state["progress223"],old.status()["progress223"])
            # Sharing the same 222 substrate must not allow crossing 223 policies.
            with self.assertRaises((RuntimeError,ValueError)):
                with Kernel223(path,mode="flat223"):
                    self.fail("reopened a different 223 mode")

    def test_live_and_default(self):
        w=World221(32300081,"wide48")
        start={"observe":asdict(w.public),"gaps":w.gaps}
        with TemporaryDirectory() as root:
            with Live223(Path(root)/"default",start) as live:
                self.assertEqual(live.status()["mode"],"shadow")
            with Live223(Path(root)/"candidate",start,mode="native223") as live:
                self.assertEqual(live.status()["mode"],"native223")
                self.assertEqual(live.status()["base_mode"],"native222")
                first,second=live.request(),live.request()
                self.assertEqual((first["status"],second["status"]),("new","reconcile"))
                self.assertEqual(first["intent"],second["intent"])
        for flags,mode in (([],"shadow"),(["--mode","adaptive223"],"adaptive223")):
            with redirect_stdout(StringIO()) as output:
                run(["demo","--until","3",*flags])
            status=json.loads(output.getvalue().splitlines()[-1])
            self.assertEqual((status["settled"],status["mode"]),(3,mode))


if __name__=="__main__":
    main()
