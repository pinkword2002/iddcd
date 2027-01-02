#!/usr/bin/env python3
"""Public Alpha 226 entry point. Offline example and native or optional backends."""
import sqlite3
import sys
from mind226 import Individual226, MODES
from mind225 import MODES as PRIOR225
from mind224 import MODES as PRIOR224


__all__=("Individual226","Kernel226","Live226","MODES","main")


def __getattr__(name):
    # Replay-only recipients can lack the original teacher module. Importing
    # the journal registers legacy classes for reading its historic snapshots.
    if name in ("Kernel226","Live226"):
        import kernel226
        return getattr(kernel226,name)
    raise AttributeError(name)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["example"]:
        from example226 import run
        return run(args[1:])
    from kernel226 import Kernel226, Live226
    import run223 as cli
    return cli.launch(args,simulation=Kernel226,external=Live226,
        modes=(*MODES,*PRIOR225,*PRIOR224,*cli.MODES,*cli.PRIOR222,*cli.PRIOR221,*cli.PRIOR220,*cli.PRIOR219,
               *cli.PRIOR218,*cli.PRIOR217,*cli.PRIOR216,*cli.ARMS),
        backends=("native",) if hasattr(__loader__,"archive") else cli.BACKENDS,
        scenes=(*cli.SCENES,*cli.EXPERIMENTS),
        title="IDDCD 3.0 Alpha 226 · 持续时间预测、恢复证据与规则内化",
        help_mode="默认 shadow。adaptive226 运行研究候选，native226 限用个人经验。")


if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
        print(f"Alpha 226 · {exc}",file=sys.stderr)
        sys.exit(2)
