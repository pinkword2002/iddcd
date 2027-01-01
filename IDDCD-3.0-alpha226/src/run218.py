#!/usr/bin/env python3
"""Offline execution. Select --mode adaptive218 to enable the research policy."""
import sqlite3
import sys

from kernel215 import BACKENDS
from kernel218 import Kernel218, Live218
from mind215 import ARMS
from mind216 import MODES as PRIOR216
from mind217 import MODES as PRIOR217
from mind218 import MODES
from run215 import main as launch
from scenes217 import SCENES


def main(argv=None):
    return launch(argv, simulation=Kernel218, external=Live218,
                  modes=(*MODES, *PRIOR217, *PRIOR216, *ARMS),
                  backends=("native",) if hasattr(__loader__, "archive") else BACKENDS,
                  scenes=SCENES,
                  title="IDDCD 3.0 Alpha 218 · 自然信息预测、核验时机与机会成本",
                  help_mode="默认 shadow。选择 adaptive218 启用时机学习，adaptive217 运行上一版策略")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, TypeError, ImportError, sqlite3.Error, OSError) as err:
        print(f"Alpha 218: {err}", file=sys.stderr)
        sys.exit(2)
