"""Validate the distributed compact ZIP and install only the three example datasets."""
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SRC = HERE / "src"
PACKAGE = "IDDCD-3.0-Alpha-227-handoff"
ARCHIVE = HERE.parent / "downloads" / (PACKAGE + ".zip")
SHA256 = "ea3dd99c4f54f067480fc77b0a48bb0ce83397443c03c91a415bfb4f2ab3fc39"
MEMBERS = {
    "cases226.json.gz": "2d7d29ddff4cc312739f5cf4749f01348d1f9d4b3bbddb4b5d4d3052339e113a",
    "forecast225.jsonl.gz": "a45e0bdaafeb2b93d3cd4d716b1a269f84d62339f8ade24b85fc31d9e2ff215e",
    "replay226.jsonl.gz": "28ca5f435446a05f097cd6efb01b480a940daab5445216e3eb04e44404a8ccfa"
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_existing(file, expected):
    if file.is_symlink() or not file.is_file() or sha(file.read_bytes()) != expected:
        raise ValueError(f"文件与交接版不同，已保留原件 {file}")


def prepare():
    if SRC.is_symlink() or not SRC.is_dir():
        raise ValueError("找不到本地 src 目录，或该目录为符号链接")
    check_existing(ARCHIVE, SHA256)
    pending = {}
    with ZipFile(ARCHIVE) as bundle:
        for name, expected in MEMBERS.items():
            data = bundle.read(f"{PACKAGE}/src/{name}")
            if sha(data) != expected:
                raise ValueError(f"示例数据校验失败 {name}")
            file = SRC / name
            if file.exists() or file.is_symlink():
                check_existing(file, expected)
            else:
                pending[file] = data
    for file, data in pending.items():
        with NamedTemporaryFile(dir=SRC) as temp:
            temp.write(data)
            temp.flush()
            os.link(temp.name, file)
        check_existing(file, MEMBERS[file.name])
    print(f"交接包和 {len(MEMBERS)} 份样例与回放数据校验通过。本次补齐 {len(pending)} 份。")


if __name__ == "__main__":
    try:
        prepare()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"准备失败。{error}") from error
