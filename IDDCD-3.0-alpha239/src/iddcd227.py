#!/usr/bin/env python3
"""Public Alpha 227 entry point. Offline example and native or optional backends."""
import sqlite3
import sys
from mind227 import Individual227, MODES
from mind226 import MODES as PRIOR226
from mind225 import MODES as PRIOR225
from mind224 import MODES as PRIOR224
from read227 import predictions,explain


__all__=("Individual227","Kernel227","Live227","MODES","predictions","explain","main")


def __getattr__(name):
    # Replay-only recipients can lack the original teacher module. Importing
    # the journal registers legacy classes for reading its historic snapshots.
    if name in ("Kernel227","Live227"):
        import kernel227
        return getattr(kernel227,name)
    raise AttributeError(name)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["example"]:
        from example227 import run
        return run(args[1:])
    from kernel227 import Kernel227, Live227
    import run223 as cli
    return cli.launch(args,simulation=Kernel227,external=Live227,
        modes=(*MODES,*PRIOR226,*PRIOR225,*PRIOR224,*cli.MODES,*cli.PRIOR222,*cli.PRIOR221,*cli.PRIOR220,*cli.PRIOR219,
               *cli.PRIOR218,*cli.PRIOR217,*cli.PRIOR216,*cli.ARMS),
        backends=("native",) if hasattr(__loader__,"archive") else cli.BACKENDS,
        scenes=(*cli.SCENES,*cli.EXPERIMENTS),
        title="IDDCD 3.0 Alpha 227 · 旧经验许可、行动预估与反馈学习",
        help_mode="默认 shadow。adaptive227 运行研究候选，native227 限用个人经验。")


if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
        print(f"Alpha 227 · {exc}",file=sys.stderr)
        sys.exit(2)
