#!/usr/bin/env python3
"""IDDCD Alpha 215 study. POSIX, Python 3.12. Simulation only unless using live I/O."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import signal
import sqlite3
import sys
from tempfile import TemporaryDirectory

from external215 import Live215
from kernel215 import BACKENDS, Kernel215
from mind215 import ARMS
from prev212 import _one212
from state215 import dump


def emit(value):
    print(dump(value),flush=True)


@contextmanager
def graceful():
    # Normal shutdown finishes the current action. Recovery tests bypass this.
    stop = []
    def request_stop(sig,_frame):
        stop.append(sig)
    saved = {sig:signal.signal(sig, request_stop) for sig in (signal.SIGINT,signal.SIGTERM)}
    try:
        yield stop
    finally:
        for sig, handler in saved.items():
            signal.signal(sig,handler)


def packet(line):
    if len(line) > 64_000:
        raise ValueError("JSON packet too large")
    result = json.loads(line,object_pairs_hook=_one212)
    if type(result) is not dict:
        raise ValueError("JSON object required")
    return result


def live(folder,options,external=Live215):
    first = sys.stdin.readline(64001)
    if not first.endswith("\n") and len(first) > 64000:
        raise ValueError("invalid handshake")
    with external(folder,packet(first),**options) as k:
        emit(k.status())
        for line in sys.stdin:
            try:
                msg = packet(line)
                if set(msg)=={"request"}:
                    n = msg["request"]
                    if type(n) is not int or not 1<=n<=k.log.done+1:
                        raise ValueError("unexpected target")
                    out = ({"status":"settled","event":k.event(n)} if n<=k.log.done
                           else k.request())
                elif set(msg)=={"key","receipt"}:
                    out = {"status":"settled","event":k.confirm(msg)}
                elif msg == {"status":True} and type(msg["status"]) is bool:
                    out = k.status()
                else:
                    raise ValueError("request an ordinal or report a confirmed receipt")
                emit(out)
            except (TypeError,ValueError,KeyError) as err:
                if k.failed:
                    raise
                emit({"error":str(err),"settled":k.log.done})


def main(argv=None,*,simulation=Kernel215,external=Live215,modes=ARMS,backends=BACKENDS,scenes=("clean","switch","burst"),
         title="IDDCD 3.0 Alpha 215 · 可恢复的三层认知实验",
         help_mode="shadow 只记录建议，full 允许记忆改变规划"):
    p=argparse.ArgumentParser(description=title)
    p.add_argument("command", choices=("demo","run","status","live"),nargs="?",default="demo")
    p.add_argument("--dir",type=Path,help="一个主体、一个时期、一个专用目录")
    p.add_argument("--mode",choices=(*modes,"shadow"),default="shadow",
                   help=help_mode)
    p.add_argument("--backend",choices=backends,default="native",help="sdk 开启全部三项本地组件")
    p.add_argument("--actor",default="A")
    p.add_argument("--epoch",type=int,default=0)
    p.add_argument("--scene",choices=scenes,default="switch")
    p.add_argument("--seed",type=int,default=2154121)
    horizon=p.add_mutually_exclusive_group()
    horizon.add_argument("--until",type=int,help="绝对拍数，到达后重发不重复执行")
    horizon.add_argument("--continuous",action="store_true",help="持续模拟至 SIGINT 或 SIGTERM")
    p.add_argument("--trace",action="store_true",help="逐拍输出 JSON")
    p.add_argument("--rebuild",action="store_true",help="核对主账并重建快照及派生缓存，保留旧投影")
    args=p.parse_args(argv)
    if args.command!="demo" and args.dir is None:
        p.error("持久运行需要 --dir")
    if args.command=="demo" and (args.dir or args.rebuild):
        p.error("demo 使用临时目录。持久化请用 run --dir")
    if args.continuous and args.command!="run":
        p.error("持续运行只适用于 run")
    if args.command=="status" and args.rebuild:
        p.error("需要明确使用 run 或 live 来重建")
    if args.command=="status" or args.rebuild:
        if not (args.dir/"life.sqlite").is_file():
            p.error("未找到原账本")
    if args.command in ("live","status") and (args.until is not None or args.trace):
        p.error("指定终点或逐拍追踪仅限 demo 和 run")
    options = dict(actor=args.actor,epoch=args.epoch,mode=args.mode,backend=args.backend,rebuild=args.rebuild)
    if args.command=="live":
        return live(args.dir,options,external)
    options.update(seed=args.seed,scene=args.scene)
    if args.command=="demo":
        with TemporaryDirectory(dir=".") as folder:
            horizon = 128 if args.until is None else args.until
            if horizon < 0:
                p.error("negative horizon")
            half=horizon//2
            for target in (half,horizon):
                with simulation(folder,**options) as k:
                    while k.agent.t<target:
                        e=k.step()
                        if args.trace: emit(e)
                    emit(k.status())
        return
    with simulation(args.dir,**options) as k:
        if args.command=="status":
            emit(k.status())
            return
        target=args.until if args.until is not None else 128
        if not args.continuous and target<k.agent.t:
            p.error("目标早于已结算时间，请指定更大的绝对拍数")
        with graceful() as stopped:
            while not stopped and (args.continuous or k.agent.t < target):
                result=k.step()
                if args.trace:
                    emit(result)
                elif args.continuous and k.agent.t%256==0:
                    emit(k.status())
        emit(k.status())


if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as err:
        print(f"Alpha 215: {err}",file=sys.stderr)
        sys.exit(2)
