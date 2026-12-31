#!/usr/bin/env python3
"""Python 3.12, POSIX. No external device, cloud service or model key required."""
import sqlite3
import sys
from kernel215 import BACKENDS
from kernel216 import Kernel216, Live216
from mind215 import ARMS
from mind216 import MODES
from run215 import main as launch


def main(argv=None):
    return launch(argv,simulation=Kernel216,external=Live216,modes=(*MODES,*ARMS),
                  backends=("native",) if hasattr(__loader__,"archive") else BACKENDS,
                  title="IDDCD 3.0 Alpha 216 · 三层心理结构与功能选择",
                  help_mode="adaptive 运行 216 候选，shadow 保持原估值，full 重现 215 全融合")


if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as err:
        print(f"Alpha 216: {err}",file=sys.stderr)
        sys.exit(2)
