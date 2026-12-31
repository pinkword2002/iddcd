"""Restore and validate the archived Alpha 224 research project, offline."""
import argparse
import hashlib
from pathlib import Path
import shutil
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
SRC = HERE / "src"
DATA = HERE / "data"
SUMS = "SHA256SUMS224"
LABEL = "IDDCD-3.0-Alpha-224-research"
ZIP_HASH = "c0c2a83dc87427fad35958d5e7316d06edb28524b794a473bb6c2b2da9cf569d"
SPLIT = {"runs223.jsonl.gz": 3, "runs224.jsonl.gz": 8}


def check(file, expected):
    if file.is_symlink() or not file.is_file():
        raise ValueError(f"文件缺失或为符号链接 {file}")
    with file.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"摘要不符，保留原文件 {file}")


def manifest(file, checksum):
    check(file, checksum)
    pairs = [line.split("  ", 1) for line in file.read_text(encoding="utf-8").splitlines()]
    entries = {name: value for value, name in pairs}
    if len(entries) != len(pairs):
        raise ValueError(f"重复条目 {file}")
    return entries


def install(tmp, target, expected):
    check(tmp, expected)
    # A hard link installs the verified file atomically without overwriting another file.
    try:
        target.hardlink_to(tmp)
    except FileExistsError:
        check(target, expected)


def restore():
    files = manifest(SRC / SUMS, "bf5737c1b78c65f1c016caa605da84653e3a0780030eb25d0e0f57d4b522e574")
    parts = manifest(DATA / "PARTS.sha256", "2f04b8997c9727a7cd27cb4d2f5d66a9a614d3a87113df51d24b3a520d78c5cb")
    check(DATA / "README-archive.txt", "1b183f48a898f9e98a28ca68f4a67f9305008f69d5dd93c88188c7db5b0b75e3")
    for name, digest in parts.items():
        check(DATA / name, digest)
    for name, digest in files.items():
        target = SRC / name
        if not target.resolve().is_relative_to(SRC):
            raise ValueError(f"文件路径异常 {name}")
        if name not in SPLIT or target.exists() or target.is_symlink():
            check(target, digest)
    for name, count in SPLIT.items():
        target = SRC / name
        if not target.exists():
            with tempfile.TemporaryDirectory(dir=SRC) as work:
                tmp = Path(work) / name
                with tmp.open("wb") as output:
                    for index in range(1, count + 1):
                        part = f"{name}.part{index:03d}"
                        if part not in parts:
                            raise ValueError(f"清单缺少分卷 {part}")
                        with (DATA / part).open("rb") as stream:
                            shutil.copyfileobj(stream, output)
                install(tmp, target, files[name])
        check(target, files[name])
    print(f"已核对 {len(parts)} 个分卷、{len(files)} 个研究文件及归档说明。")
    return files


def archive(files, output):
    if output.exists() or output.is_symlink():
        check(output, ZIP_HASH)
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output.parent) as work:
            tmp = Path(work) / (LABEL + ".zip")
            with ZipFile(tmp, "w") as zip_file:
                def add(name, file):
                    info = ZipInfo(f"{LABEL}/{name}", (2026, 12, 30, 0, 0, 0))
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    zip_file.writestr(info, file.read_bytes(), compress_type=ZIP_DEFLATED,
                                      compresslevel=6)
                add("README.md", DATA / "README-archive.txt")
                for name in [*files, SUMS]:
                    add("experiment/" + name, SRC / name)
            install(tmp, output, ZIP_HASH)
    print(ZIP_HASH, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", nargs="?", type=Path,
                        const=HERE.parent / "downloads" / (LABEL + ".zip"),
                        help="另生成原研究包，可指定输出路径。")
    args = parser.parse_args()
    try:
        members = restore()
        if args.zip is not None:
            archive(members, args.zip)
    except (OSError, ValueError) as error:
        parser.exit(1, f"还原失败 {error}\n")
