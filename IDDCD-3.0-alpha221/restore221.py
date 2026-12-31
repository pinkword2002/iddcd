"""Reconstruct the original Alpha 221 research directory or ZIP, offline."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SRC = ROOT / "src"
NAME = "IDDCD-3.0-Alpha-221"
RAW = ("matrix221.jsonl.gz", "retention221.jsonl.gz", "sustained221.jsonl.gz")
ZIP_SHA256 = "951c3cd84a1fb1aa847500ec68875ff61488a2b22809aec2a6b54c0bd6061f83"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest(path):
    items = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        value, name = line.split("  ", 1)
        if (len(value) != 64 or name in items or not name or "\\" in name
                or ":" in name or name.startswith("/") or ".." in name.split("/")
                or Path(name).as_posix() != name):
            raise ValueError(f"清单条目异常 {name!r}")
        items[name] = value
    return items


def verify(path, expected):
    if path.is_symlink() or not path.is_file() or digest(path) != expected:
        raise ValueError(f"缺少文件或校验失败 {path}")


def assemble(folder):
    parts = manifest(DATA / "PARTS.sha256")
    for name, value in parts.items():
        verify(DATA / name, value)
    full = manifest(DATA / "SHA256SUMS221")
    portable = manifest(SRC / "SHA256SUMS221")
    if len(full) != 638 or set(full) - set(RAW) != set(portable) - {"PORTABLE221"}:
        raise ValueError("完整包与回放包的文件清单不一致")
    folder.mkdir()
    used = {"SHA256SUMS221"}
    for name, value in full.items():
        dest = folder / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if name in RAW:
            sequence = sorted(k for k in parts if k.startswith(name + ".part"))
            if not sequence or sequence != [f"{name}.part{i:03}" for i in range(1, len(sequence) + 1)]:
                raise ValueError(f"分卷不连续 {name}")
            with dest.open("xb") as out:
                for piece in sequence:
                    with (DATA / piece).open("rb") as inp:
                        shutil.copyfileobj(inp, out, length=1024 * 1024)
            used.update(sequence)
            print(f"{name}  {len(sequence)} 卷", flush=True)
        else:
            if portable[name] != value or not (SRC / name).resolve().is_relative_to(SRC.resolve()):
                raise ValueError(f"来源不一致 {name}")
            shutil.copyfile(SRC / name, dest)
        verify(dest, value)
    if used != set(parts):
        raise ValueError("分卷清单有多余记录")
    shutil.copyfile(DATA / "SHA256SUMS221", folder / "SHA256SUMS221")
    print(f"已核对 {len(full)} 份原始文件", flush=True)
    subprocess.run([sys.executable, "-BES", "verify221.py", "--quick"], cwd=folder, check=True)


def main():
    parser = argparse.ArgumentParser(description="在新目录中离线还原 IDDCD 3.0 Alpha 221，校验每份原始文件。")
    parser.add_argument("--out", type=Path, default=Path.cwd(), help="输出位置，默认当前目录")
    parser.add_argument("--zip", action="store_true", help="生成原版 ZIP，默认生成源码目录")
    opts = parser.parse_args()
    base = opts.out.resolve()
    target = base / (NAME + (".zip" if opts.zip else ""))
    if target.exists() or target.is_symlink():
        parser.error(f"目标已存在，请另选输出位置  {target}")
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".restore221-", dir=base) as scratch:
        temp = Path(scratch)
        folder = temp / NAME
        assemble(folder)
        result = folder
        if opts.zip:
            subprocess.run([sys.executable, "-BES", "build221.py", "full", "--out", str(temp)],
                           cwd=folder, check=True)
            result = temp / target.name
            if digest(result) != ZIP_SHA256:
                print("ZIP 字节摘要与原包不同。各文件内容已核对，压缩库版本可影响 ZIP 编码。", file=sys.stderr)
            else:
                print("ZIP 与原始研究包的 SHA-256 一致。")
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
        result.rename(target)
    print(target)


if __name__ == "__main__":
    main()
