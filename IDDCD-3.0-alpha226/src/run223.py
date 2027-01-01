#!/usr/bin/env python3
"""Run the Alpha 223 subject locally or resume the journal."""
import sqlite3
import sys

from kernel215 import BACKENDS
from kernel223 import Kernel223, Live223
from mind222 import MODES as PRIOR222
from mind223 import MODES
from run215 import main as launch
from run221 import SCENES, MODES as PRIOR221, PRIOR220, PRIOR219, PRIOR218, PRIOR217, PRIOR216, ARMS
from world221 import EXPERIMENTS


def main(argv=None):
    return launch(argv, simulation=Kernel223, external=Live223,
              modes=(*MODES,*PRIOR222,*PRIOR221,*PRIOR220,*PRIOR219,*PRIOR218,*PRIOR217,*PRIOR216,*ARMS),
              backends=("native",) if hasattr(__loader__,"archive") else BACKENDS,
              scenes=(*SCENES,*EXPERIMENTS),
              title="IDDCD 3.0 Alpha 223 · 五项权限与行动贡献评价",
              help_mode="默认 shadow。adaptive223 按窗口授权外源节点，native223 只用亲验")


if __name__ == "__main__":
    try:
        main()
    except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
        print(f"Alpha 223: {exc}", file=sys.stderr)
        sys.exit(2)
