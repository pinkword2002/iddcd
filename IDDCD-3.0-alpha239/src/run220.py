#!/usr/bin/env python3
"""Offline execution. Use --mode adaptive220 for the research policy."""
import sqlite3
import sys

from kernel215 import BACKENDS
from kernel220 import Kernel220, Live220
from mind215 import ARMS
from mind216 import MODES as PRIOR216
from mind217 import MODES as PRIOR217
from mind218 import MODES as PRIOR218
from mind219 import MODES as PRIOR219
from mind220 import MODES
from run215 import main as launch
from scenes217 import SCENES


def main(argv=None):
    return launch(argv, simulation=Kernel220, external=Live220,
                  modes=(*MODES,*PRIOR219,*PRIOR218,*PRIOR217,*PRIOR216,*ARMS),
                  backends=("native",) if hasattr(__loader__, "archive") else BACKENDS,
                  scenes=SCENES,
                  title="IDDCD 3.0 Alpha 220 · 紧迫需要、经验恢复与持续风险",
                  help_mode="默认 shadow。选择 adaptive220 启用本版研究策略，adaptive219 运行上一版策略")


if __name__=="__main__":
    try:
        main()
    except (ValueError, RuntimeError, TypeError, ImportError, sqlite3.Error, OSError) as error:
        print(f"Alpha 220: {error}",file=sys.stderr)
        sys.exit(2)
