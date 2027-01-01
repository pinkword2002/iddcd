"""Six synthetic cases for the tests. No formal outcomes or user journals."""
from argparse import ArgumentParser
from contextlib import contextmanager
import gzip
from hashlib import sha256
import json

from data219 import HERE, jsonline
from check218 import require


DATA = HERE / "cases226.json.gz"
RUN = HERE / ".runtime"
EXPECTED = {
    "dev_main": (32600121, 271488, "334c64d1997fea7101051c23d17bdfc8c4a23aaae1fc9a9baef61abe481523a9"),
    "dev_guard": (32600122, 237562, "f7e0fdeb27d738fdfcf0331b6355876fa7cbeb0cf7ec5b016c33d0ef01cae9b7"),
    "life32600200": (32600200, 319723, "2b4a4f2ce43d1a17c5347cbb74a19e33f01dc7df551b6bc2acd1b3612b073c21"),
    "life32600201": (32600201, 350480, "a7f6ac02f89decd96e0ddc21864d7cd0056937ad9a460d51283907222ceb7447"),
    "life32600202": (32600202, 337755, "2c780f543adee869adb3a13f1b98950f1fd56b0db5dceaa1f010f2f4a9115935"),
    "life32600203": (32600203, 353815, "0c811f5f13517ab53d79bd6b026ad9cc10bd8437d4ec58bd9a28f55ef361aa57"),
}


def validate(rows):
    require(rows.keys() == EXPECTED.keys(), "unexpected development case")
    historic = json.loads((HERE / "hazard226_lock.json").read_bytes())["development_files"]
    for name, (seed, length, digest) in EXPECTED.items():
        raw = rows[name].encode("utf-8")
        require(len(raw) == length and sha256(raw).hexdigest() == digest and
                json.loads(raw)[0][0] == seed, "wrong development trace", name)
        if name.startswith("life"):
            require(historic[str(seed)] == digest, "wrong hazard case", seed)
    return rows


def check():
    with gzip.open(DATA, "rb") as handle:
        return validate(json.load(handle))


def path(name):
    target = RUN / (name + ".json")
    require(not RUN.is_symlink() and not target.is_symlink(), "unsafe test path", name)
    return target


def archive():
    rows = validate({k: path(k).read_bytes().decode("utf-8") for k in EXPECTED})
    with DATA.open("xb") as f:
        with gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as z:
            z.write((jsonline(rows) + "\n").encode("utf-8"))


@contextmanager
def stage():
    """Supply absent fixtures to the unchanged test modules, then drop only these copies."""
    rows = check()
    RUN.mkdir(exist_ok=True)
    created = {}
    try:
        for name in EXPECTED:
            file = path(name)
            raw = rows[name].encode("utf-8")
            if file.exists():
                require(file.is_file() and file.read_bytes() == raw,
                        "different local fixture, use a clean copy", name)
            else:
                with file.open("xb") as handle:
                    handle.write(raw)
                created[name] = (file.stat().st_ino, raw)
        yield
    finally:
        for name, (inode, raw) in created.items():
            file = path(name)
            if file.is_file() and file.stat().st_ino == inode and file.read_bytes() == raw:
                file.unlink()


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--write", action="store_true", help="collect six original development traces")
    if p.parse_args().write:
        archive()
    print(len(check()), "development fixtures verified")
