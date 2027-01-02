"""Alpha 215 focus gate and isolated MemFS v2 projection.

Only a validated IDDCD checkpoint may call export215. A projection never becomes
an action, an additional observation, or a substitute for the checkpoint.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile


def _gaps(values):
    v = tuple(values)
    if len(v) != 5 or not all(type(a) in (int, float) and 0 <= a <= 1
                              and math.isfinite(a) for a in v):
        raise ValueError("expected five need gaps in [0, 1]")
    return tuple(map(float, v))


def _ids(values, lo, hi, limit):
    if isinstance(values, (str, bytes, set, dict)):
        raise ValueError("expected ordered integer IDs")
    ids = tuple(values)
    if len(ids) > limit or not all(type(i) is int and lo <= i <= hi for i in ids):
        raise ValueError("out-of-scope IDs or capacity exceeded")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate ID")
    return ids


def focus215(gaps, previous=None, *, capacity=2):
    """IDDCD's bounded context policy. The two-slot default is experimental.

    Old topics get a small retention bonus when still useful. A newly urgent
    need can always displace a nonurgent one, and urgent ties use raw gaps.
    No labels, projected outcomes or mutable world state enter this ranking.
    """
    g = _gaps(gaps)
    last = _ids(() if previous is None else previous, 0, 4, 5)
    if type(capacity) is not int or not 0 <= capacity <= 5:
        raise ValueError("focus capacity outside [0, 5]")

    def rank(i):
        urgent = g[i] >= .745
        bonus = .025 if not urgent and g[i] >= .055 and i in last else 0.
        return (not urgent, -(g[i] + bonus), -g[i], i)
    return tuple(sorted(range(5), key=rank)[:capacity])


def _scope(agent, epoch, seq):
    if (type(agent) is not str or not re.fullmatch(r"[\w.-]{1,96}", agent)
            or agent in (".", "..")):
        raise ValueError("invalid subject identifier")
    if not all(type(i) is int and 0 <= i <= 2**53-1 for i in (epoch, seq)):
        raise ValueError("invalid epoch or sequence")


def _record(agent, epoch, seq, gaps, focus, refs):
    _scope(agent, epoch, seq)
    return dict(agent=agent, epoch=epoch, seq=seq, gaps=list(_gaps(gaps)),
                focus=list(_ids(focus, 0, 4, 5)), refs=list(_ids(refs, 1, seq, 64)))


def _json(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _files(record):
    """Root files compile into context. Only deferred memory holds receipt IDs."""
    def block(name, description, keys):
        payload = _json({k: record[k] for k in keys})
        return f"---\nname: {name}\ndescription: {description}\n---\n{payload}\n"

    return {
        "MEMORY.md": "Consult episodes/ only to trace a prior decision in the local ledger.\n",
        "persona.md": block("persona", "Local individual and environment epoch.",
                            ("agent", "epoch")),
        "focus.md": block("focus", "Latest settled tick, five needs and active slots.",
                          ("seq", "gaps", "focus")),
        "episodes/MEMORY.md": "receipts.md indexes previously verified local events. "
                              "Check their authorization in the ledger before use.\n",
        "episodes/receipts.md": block("receipts", "Candidate IDs only. No new evidence.",
                                     ("refs",)),
    }


def _env():
    # Never reuse an outer repository's index/worktree or network credentials.
    allowed = ("PATH", "SystemRoot", "WINDIR", "LANG", "LC_ALL")
    return {**{key: os.environ[key] for key in allowed if key in os.environ},
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0", "GIT_NO_REPLACE_OBJECTS": "1"}


def _git(root, *args):
    result = subprocess.run(["git", *args], cwd=root, env=_env(), text=True,
                            encoding="utf-8", capture_output=True, timeout=15)
    if result.returncode:
        raise RuntimeError(f"private MemFS Git failed ({args[0]})")
    return result.stdout.strip()


def _check_compile(compile):
    if type(compile) is not bool and compile != "npm":
        raise ValueError("compile must be True, False or 'npm'")


@contextmanager
def _locked(path, agent, epoch, create):
    """A dedicated local projection, never the project or a live Letta home."""
    import fcntl  # The optional Git exporter is supported on POSIX.
    p = Path(path)
    if p.is_symlink():
        raise ValueError("a private directory is required")
    if create:
        p.mkdir(mode=0o700, parents=True, exist_ok=True)
    p = p.resolve(strict=True)
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        metadata = p / ".git"
        marker = metadata / "IDDCD_215"
        sig = _json(["iddcd215", agent, epoch])
        if create and not any(p.iterdir()):
            _git(p, "init", "-q", "--initial-branch=main")
            marker.write_text(sig, encoding="utf-8")
        if (metadata.is_symlink() or not metadata.is_dir() or marker.is_symlink()
                or not marker.is_file() or marker.stat().st_size > 1024
                or marker.read_text(encoding="utf-8") != sig):
            raise ValueError("unmanaged repository or subject/epoch mismatch")
        if _git(p, "remote"):
            raise ValueError("remote-backed projection not permitted")
        if _git(p, "status", "--porcelain=v1", "--untracked-files=all", "--ignored"):
            raise ValueError("dirty projection; preserve it and export into a clean directory")
        yield p
    finally:
        os.close(fd)


def _current(root, agent, epoch):
    revision = _git(root, "rev-parse", "--verify", "HEAD")
    payload = {}
    if (root / "episodes").is_symlink():
        raise ValueError("untrusted deferred directory")
    for f in ("MEMORY.md", "persona.md", "focus.md", "episodes/MEMORY.md",
              "episodes/receipts.md"):
        fp = root / f
        if fp.is_symlink() or not fp.is_file() or fp.stat().st_size > 4096:
            raise ValueError("untrusted projection file")
        blob = _git(root, "rev-parse", "--verify", f"{revision}:{f}")
        if _git(root, "hash-object", "--no-filters", "--", f) != blob:
            raise ValueError("working file disagrees with committed revision")
        payload[f] = fp.read_bytes().decode("utf-8")
    if set(_git(root, "ls-tree", "-r", "--name-only", revision).splitlines()) != set(payload):
        raise ValueError("unexpected projection tree")
    try:
        core = json.loads(payload["focus.md"].splitlines()[-1])
        deferred = json.loads(payload["episodes/receipts.md"].splitlines()[-1])
        record = _record(agent, epoch, core["seq"], core["gaps"], core["focus"],
                         deferred["refs"])
    except (IndexError, KeyError, ValueError, TypeError) as exc:
        raise ValueError("malformed projection") from exc
    if payload != _files(record):
        raise ValueError("projection schema mismatch")
    return dict(record, revision=revision)


def _validated(root, record, compile):
    if compile is False:
        return record
    validator = "npm" if compile == "npm" else "source"
    script = Path(__file__).resolve().with_name("letta_check215.mjs")
    result = subprocess.run(["node", str(script), str(root), validator],
                            input=_json(record), encoding="utf-8", cwd=script.parent,
                            env=_env(), capture_output=True, timeout=45)
    if result.returncode:
        raise RuntimeError("Letta MemFS validation failed: " + result.stderr[:550])
    packet = json.loads(result.stdout)
    if (packet["revision"] != record["revision"] or packet["focus"] != record["focus"]
            or packet["validator"] != validator):
        raise ValueError("compiled view disagrees with the local projection")
    return dict(record, letta=packet)


def export215(path, *, agent, epoch, seq, gaps, focus, refs=(), compile=False):
    """Commit a projection, rejecting backward or conflicting writes.

    This is a derived local view. In case of interrupted export, the canonical
    IDDCD log remains intact. Export again to an empty directory if dirty.
    """
    _check_compile(compile)
    record = _record(agent, epoch, seq, gaps, focus, refs)
    with _locked(path, agent, epoch, True) as p:
        if _git(p, "branch", "--list"):
            old = _current(p, agent, epoch)
            if seq < old["seq"]:
                raise ValueError("stale projection")
            if seq == old["seq"]:
                if any(old[key] != value for key, value in record.items()):
                    raise ValueError("conflicting same-tick context")
                return _validated(p, old, compile)
        files = _files(record)
        (p / "episodes").mkdir(mode=0o700, exist_ok=True)
        for filename, body in files.items():
            dst = p / filename
            with tempfile.NamedTemporaryFile("w", dir=p / ".git", delete=False,
                                             encoding="utf-8") as temp:
                temp.write(body)
            os.replace(temp.name, dst)
        _git(p, "add", "--", *files)
        _git(p, "-c", "user.name=IDDCD-215", "-c", "user.email=local@iddcd.invalid",
             "commit", "--only", "-qm", f"Project settled checkpoint {seq}", "--", *files)
        return _validated(p, _current(p, agent, epoch), compile)


def read215(path, *, agent, epoch, seq, revision=None, compile=False):
    """Read only the current matching view. Pin revision to the trusted export."""
    _check_compile(compile)
    _scope(agent, epoch, seq)
    with _locked(path, agent, epoch, False) as p:
        record = _current(p, agent, epoch)
        if record["seq"] != seq or (revision is not None and revision != record["revision"]):
            raise ValueError("unexpected tick or revision")
        return _validated(p, record, compile)
