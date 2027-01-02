#!/usr/bin/env python3
"""Public Alpha 239 entry point. Offline example and native or optional backends."""
import sqlite3
import sys
from mind239 import Individual239, MODES
from mind227 import MODES as PRIOR227
from mind226 import MODES as PRIOR226
from mind225 import MODES as PRIOR225
from mind224 import MODES as PRIOR224
from read227 import predictions,explain


__all__=("Individual239","Kernel239","Live239","MODES","predictions","explain","main")


def __getattr__(name):
    # Replay-only recipients can lack the original teacher module. Importing
    # the journal registers legacy classes for reading its historic snapshots.
    if name in ("Kernel239","Live239"):
        import kernel239
        return getattr(kernel239,name)
    raise AttributeError(name)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["example"]:
        from example239 import run
        return run(args[1:])
    from kernel239 import Kernel239, Live239
    import run223 as cli
    return cli.launch(args,simulation=Kernel239,external=Live239,
        modes=(*MODES,*PRIOR227,*PRIOR226,*PRIOR225,*PRIOR224,*cli.MODES,*cli.PRIOR222,*cli.PRIOR221,*cli.PRIOR220,*cli.PRIOR219,
               *cli.PRIOR218,*cli.PRIOR217,*cli.PRIOR216,*cli.ARMS),
        backends=("native",) if hasattr(__loader__,"archive") else cli.BACKENDS,
        scenes=(*cli.SCENES,*cli.EXPERIMENTS),
        title="IDDCD 3.0 Alpha 239 · 选择性授权、证据追踪与长期运行",
        help_mode="默认 shadow。adaptive239 运行研究候选，reference239 使用同史整批规则。")


if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
        print(f"Alpha 239 · {exc}",file=sys.stderr)
        sys.exit(2)
