#!/usr/bin/env python3
"""Offline execution. Select --mode adaptive219 to enable the research policy."""
import sqlite3
import sys

from kernel215 import BACKENDS
from kernel219 import Kernel219, Live219
from mind215 import ARMS
from mind216 import MODES as PRIOR216
from mind217 import MODES as PRIOR217
from mind218 import MODES as PRIOR218
from mind219 import MODES
from run215 import main as launch
from scenes217 import SCENES


def main(argv=None):
    return launch(argv, simulation=Kernel219, external=Live219,
                  modes=(*MODES, *PRIOR218, *PRIOR217, *PRIOR216, *ARMS),
                  backends=("native",) if hasattr(__loader__, "archive") else BACKENDS,
                  scenes=SCENES,
                  title="IDDCD 3.0 Alpha 219 · 提前获证、行动改变与需要缓解",
                  help_mode="默认 shadow。选择 adaptive219 启用行为收益调度，adaptive218 运行上一版策略")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, TypeError, ImportError, sqlite3.Error, OSError) as err:
        print(f"Alpha 219: {err}", file=sys.stderr)
        sys.exit(2)
