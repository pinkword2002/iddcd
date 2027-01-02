#!/usr/bin/env python3
"""Public entry point. Separate the active 223 policy from the 222 substrate.

This only extends status output. The journal, serialization, agent and trial
contracts are identical to those of the frozen kernel223 and run223 modules.
"""
import sqlite3
import sys

from kernel223 import Kernel223 as FrozenKernel, Live223 as FrozenLive
from mind223 import Individual223
import run223 as cli


class _PublicStatus:
    def status(self):
        result = super().status()
        if isinstance(self.agent, Individual223):
            result["base_mode"] = result["mode"]
            result["mode"] = self.agent.mode223
        return result


class Kernel223(_PublicStatus, FrozenKernel):
    """Simulation kernel with the public 223 mode label."""


class Live223(_PublicStatus, FrozenLive):
    """Public receipts with the same label. Default mode remains shadow."""


def main(argv=None):
    return cli.launch(argv, simulation=Kernel223, external=Live223,
        modes=(*cli.MODES, *cli.PRIOR222, *cli.PRIOR221, *cli.PRIOR220, *cli.PRIOR219,
               *cli.PRIOR218, *cli.PRIOR217, *cli.PRIOR216, *cli.ARMS),
        backends=("native",) if hasattr(__loader__,"archive") else cli.BACKENDS,
        scenes=(*cli.SCENES, *cli.EXPERIMENTS),
        title="IDDCD 3.0 Alpha 223 · 结构权限与行动贡献",
        help_mode="默认 shadow。adaptive223 运行分权策略，native223 只用个人经验。")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, TypeError, ImportError, sqlite3.Error, OSError) as e:
        print(f"Alpha 223 · {e}", file=sys.stderr)
        sys.exit(2)
