#!/usr/bin/env python3
"""Public Alpha 224 entry point. Offline example and native or optional backends."""
import sqlite3
import sys
from mind224 import Individual224, MODES


__all__=("Individual224","Kernel224","Live224","MODES","main")


def __getattr__(name):
    # Replay-only recipients can lack the original teacher module. Importing
    # the journal registers legacy classes for reading its historic snapshots.
    if name in ("Kernel224","Live224"):
        import kernel224
        return getattr(kernel224,name)
    raise AttributeError(name)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["example"]:
        from example224 import run
        return run(args[1:])
    from kernel224 import Kernel224, Live224
    import run223 as cli
    return cli.launch(args,simulation=Kernel224,external=Live224,
        modes=(*MODES,*cli.MODES,*cli.PRIOR222,*cli.PRIOR221,*cli.PRIOR220,*cli.PRIOR219,
               *cli.PRIOR218,*cli.PRIOR217,*cli.PRIOR216,*cli.ARMS),
        backends=("native",) if hasattr(__loader__,"archive") else cli.BACKENDS,
        scenes=(*cli.SCENES,*cli.EXPERIMENTS),
        title="IDDCD 3.0 Alpha 224 · 心理结构的行动与发展价值",
        help_mode="默认 shadow。adaptive224 运行双时段策略，native224 限用个人经验。")


if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
        print(f"Alpha 224 · {exc}",file=sys.stderr)
        sys.exit(2)
