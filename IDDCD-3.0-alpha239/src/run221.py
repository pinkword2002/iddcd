#!/usr/bin/env python3
"""Offline subject and replayable local I/O. Default behavior remains shadow."""
import sqlite3
import sys
from kernel215 import BACKENDS
from kernel221 import Kernel221,Live221
from mind221 import MODES
from run215 import main as launch
from run220 import SCENES,MODES as PRIOR220,PRIOR219,PRIOR218,PRIOR217,PRIOR216,ARMS
from world221 import EXPERIMENTS


def main(argv=None):
    return launch(argv,simulation=Kernel221,external=Live221,
              modes=(*MODES,*PRIOR220,*PRIOR219,*PRIOR218,*PRIOR217,*PRIOR216,*ARMS),
              backends=("native",) if hasattr(__loader__,"archive") else BACKENDS,
              scenes=(*SCENES,*EXPERIMENTS),
              title="IDDCD 3.0 Alpha 221 · 用途变化范围、证据相关性与核验时机",
              help_mode="默认 shadow。指定 adaptive221 运行新研究策略，adaptive220 为上版对照")


if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
        print(f"Alpha 221: {exc}",file=sys.stderr)
        sys.exit(2)

