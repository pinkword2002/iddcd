#!/usr/bin/env python3
"""Public Alpha 225 entry point. Offline example and native or optional backends."""
import sqlite3
import sys
from mind225 import Individual225, MODES
from mind224 import MODES as PRIOR224


__all__=("Individual225","Kernel225","Live225","MODES","main")


def __getattr__(name):
    # Replay-only recipients can lack the original teacher module. Importing
    # the journal registers legacy classes for reading its historic snapshots.
    if name in ("Kernel225","Live225"):
        import kernel225
        return getattr(kernel225,name)
    raise AttributeError(name)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["example"]:
        from example225 import run
        return run(args[1:])
    from kernel225 import Kernel225, Live225
    import run223 as cli
    return cli.launch(args,simulation=Kernel225,external=Live225,
        modes=(*MODES,*PRIOR224,*cli.MODES,*cli.PRIOR222,*cli.PRIOR221,*cli.PRIOR220,*cli.PRIOR219,
               *cli.PRIOR218,*cli.PRIOR217,*cli.PRIOR216,*cli.ARMS),
        backends=("native",) if hasattr(__loader__,"archive") else cli.BACKENDS,
        scenes=(*cli.SCENES,*cli.EXPERIMENTS),
        title="IDDCD 3.0 Alpha 225 · 心理结构的长期价值与选择性保护",
        help_mode="默认 shadow。adaptive225 运行三时段策略，native225 限用个人经验。")


if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
        print(f"Alpha 225 · {exc}",file=sys.stderr)
        sys.exit(2)
