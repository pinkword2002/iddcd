"""One writer, three separate durable boundaries per action, and a replaceable snapshot.

The DB records local simulation effects or explicitly confirmed public receipts.
Physical delivery guarantees also depend on the external executor.
"""
from contextlib import ExitStack
import fcntl
from functools import lru_cache
import json
import os
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

from state215 import dump, digest

FORMAT = "219.1"
PERIOD = 64


@lru_cache(maxsize=1)
def build_id():
    # Never silently replay against changed code, a different bank or Python minor.
    files = ("prev212.py", "world213.py", "world214.py", "monitor214.py", "trust214.py",
             "models214.py", "scenes214.py", "mind215.py", "memory215.py", "letta215.py",
             "vendor/mem0/scoring.py", "state215.py", "journal215.py", "kernel215.py",
             "graph215.py", "plugins215.py", "external215.py",
             "regulator216.py", "mind216.py", "kernel216.py",
             "benefit217.py", "scope217.py", "mind217.py", "scenes217.py", "kernel217.py",
             "foresight218.py", "mind218.py", "kernel218.py",
             "routing219.py", "offer219.py", "predict219.py", "prior219.json",
             "mind219.py", "kernel219.py")
    return digest(dump([FORMAT, sys.version_info[:2], [
        digest(__loader__.get_data(name) if hasattr(__loader__, "archive")
               else (Path(__file__).resolve().parent / name).read_bytes()) for name in files]]))


def _stamp(prior, seq, intent, effect, done):
    return digest(dump([prior, seq, intent, effect, done]))


class Journal215:
    def __init__(self, folder, settings):
        self.root = Path(folder).resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.handles = ExitStack()
        try:
            lock = self.handles.enter_context((self.root / "writer.lock").open("a+b"))
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError("subject already has a writer") from exc
            path = self.root / "life.sqlite"
            if not path.exists() and lock.seek(0, os.SEEK_END):
                raise ValueError("journal missing; refusing a silent cold restart")
            self.db = sqlite3.connect(path, timeout=5)
            self.handles.callback(self.db.close)
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("PRAGMA trusted_schema=OFF")
            config = dump(dict(**settings, build=build_id(), schema=FORMAT))
            names = {row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not names:
                if lock.seek(0,os.SEEK_END):
                    raise ValueError("missing tables in existing journal")
                self._create(config)
            if names and names != {"meta","turns","snapshot"}:
                raise ValueError("incomplete or incompatible journal")
            meta = self.db.execute("SELECT config, uid FROM meta WHERE id=1").fetchone()
            if not meta or meta[0] != config:
                raise ValueError("different subject, epoch, scene, policy or program version")
            self.uid = meta[1]
            lock.seek(0)
            old = lock.read()
            if old and old != self.uid.encode():
                raise ValueError("mismatched journal identifier")
            if not old:
                lock.write(self.uid.encode())
                lock.flush()
                os.fsync(lock.fileno())
            self.initial = digest(config + self.uid)
            self.check()
        except BaseException:
            self.close()
            raise

    def _create(self,config):
        uid = uuid4().hex
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE meta(id INTEGER PRIMARY KEY CHECK(id=1), config TEXT NOT NULL,
                          uid TEXT NOT NULL, n INTEGER NOT NULL, last TEXT NOT NULL)""")
            db.execute("""CREATE TABLE turns(seq INTEGER PRIMARY KEY, intent TEXT NOT NULL,
                          effect TEXT, done INTEGER NOT NULL CHECK(done IN (0,1)), seal TEXT NOT NULL)""")
            db.execute("""CREATE TABLE snapshot(id INTEGER PRIMARY KEY CHECK(id=1), seq INTEGER NOT NULL,
                          payload BLOB NOT NULL, seal TEXT NOT NULL)""")
            db.execute("INSERT INTO meta VALUES(1,?,?,0,?)", (config, uid, digest(config + uid)))

    def check(self):
        last, count, settled = self.initial, 0, True
        self.previous = last
        for seq, intent, effect, done, seal in self.db.execute(
                "SELECT seq,intent,effect,done,seal FROM turns ORDER BY seq"):
            count += 1
            if not settled or seq != count or (done and effect is None):
                raise ValueError("non-contiguous actions in journal")
            if _stamp(last,seq,intent,effect,done) != seal:
                raise ValueError("action history integrity failure")
            last, settled = seal, bool(done)
            if settled:
                self.previous = last
        if self.db.execute("SELECT n,last FROM meta").fetchone() != (count,last):
            raise ValueError("journal head or tail missing")
        self.count, self.done = count, count-int(not settled)

    def save_intent(self, intent):
        n, raw = intent["seq"], dump(intent)
        if n != self.done+1 or self.count != self.done:
            raise ValueError("unresolved action")
        seal = _stamp(self.previous,n,raw,None,0)
        with self.db as db:
            db.execute("INSERT INTO turns VALUES(?,?,NULL,0,?)",(n,raw,seal))
            db.execute("UPDATE meta SET n=?, last=?", (n,seal))
        self.count = n

    def save_effect(self, n, effect):
        raw = dump(effect)
        row = self._row(n)
        if n != self.count or row[1] is not None or row[2]:
            raise ValueError("already executed")
        seal = _stamp(self.previous,n,row[0],raw,0)
        with self.db as db:
            if db.execute("UPDATE turns SET effect=?,seal=? WHERE seq=? AND effect IS NULL",
                          (raw,seal,n)).rowcount != 1:
                raise ValueError("concurrent execution")
            db.execute("UPDATE meta SET last=?", (seal,))

    def finish(self, n, snapshot):
        intent, effect, done, _ = self._row(n)
        if n != self.done+1 or effect is None or done:
            raise ValueError("no pending receipt")
        seal = _stamp(self.previous,n,intent,effect,1)
        with self.db as db:
            if db.execute("UPDATE turns SET done=1, seal=? WHERE seq=? AND done=0",
                          (seal,n)).rowcount != 1:
                raise ValueError("concurrent settlement")
            db.execute("UPDATE meta SET last=?", (seal,))
            if snapshot is not None:
                db.execute("INSERT OR REPLACE INTO snapshot VALUES(1,?,?,?)",
                           (n,snapshot,digest(seal.encode()+snapshot)))
        self.previous, self.done = seal, n

    def refresh_snapshot(self, payload):
        if self.done <= 0 or self.count != self.done:
            raise ValueError("cannot checkpoint an unsettled intent")
        with self.db as db:
            db.execute("INSERT OR REPLACE INTO snapshot VALUES(1,?,?,?)",
                       (self.done,payload,digest(self.previous.encode()+payload)))

    def load_snapshot(self):
        row = self.db.execute("SELECT seq,payload,seal FROM snapshot WHERE id=1").fetchone()
        if row is None:
            return None
        seq, payload, stamp = row
        if (not 0 < seq <= self.done or type(payload) is not bytes or
                digest(self._row(seq)[3].encode()+payload) != stamp):
            raise ValueError("bad materialized checkpoint")
        return seq, payload

    def _row(self,seq):
        result = self.db.execute("SELECT intent,effect,done,seal FROM turns WHERE seq=?", (seq,)).fetchone()
        if result is None:
            raise ValueError("unknown action sequence")
        return result

    def row(self,seq):
        intent, effect, done, _ = self._row(seq)
        return json.loads(intent), None if effect is None else json.loads(effect), bool(done)

    def close(self):
        self.handles.close()
