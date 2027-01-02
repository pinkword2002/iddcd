#!/usr/bin/env python3
"""Run the Alpha 222 subject locally or resume the journal."""
import sqlite3
import sys

from kernel215 import BACKENDS
from kernel222 import Kernel222, Live222
from mind222 import MODES
from run215 import main as launch
from run221 import SCENES, MODES as PRIOR221, PRIOR220, PRIOR219, PRIOR218, PRIOR217, PRIOR216, ARMS
from world221 import EXPERIMENTS


def main(argv=None):
    return launch(argv, simulation=Kernel222, external=Live222,
              modes=(*MODES,*PRIOR221,*PRIOR220,*PRIOR219,*PRIOR218,*PRIOR217,*PRIOR216,*ARMS),
              backends=("native",) if hasattr(__loader__,"archive") else BACKENDS,
              scenes=(*SCENES,*EXPERIMENTS),
              title="IDDCD 3.0 Alpha 222 · 动态心理结构与竞争机制内化",
              help_mode="默认 shadow。adaptive222 观察有限示范，native222 只用亲验")


if __name__ == "__main__":
    try:
        main()
    except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
        print(f"Alpha 222: {exc}", file=sys.stderr)
        sys.exit(2)
