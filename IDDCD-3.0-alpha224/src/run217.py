#!/usr/bin/env python3
"""Offline CLI. The research policy requires an explicit --mode adaptive217."""
import sqlite3
import sys

from kernel215 import BACKENDS
from kernel217 import Kernel217, Live217
from mind215 import ARMS
from mind216 import MODES as PRIOR
from mind217 import MODES
from scenes217 import SCENES
from run215 import main as launch


def main(argv=None):
    return launch(argv,simulation=Kernel217,external=Live217,modes=(*MODES,*PRIOR,*ARMS),
                  backends=("native",) if hasattr(__loader__,"archive") else BACKENDS,
                  scenes=SCENES,title="IDDCD 3.0 Alpha 217 · 归因修正、主动交叉核验与实际收益学习",
                  help_mode="adaptive217 新研究策略，shadow 沿用 215 默认行为，adaptive 运行 216")


if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as err:
        print(f"Alpha 217: {err}",file=sys.stderr)
        sys.exit(2)
