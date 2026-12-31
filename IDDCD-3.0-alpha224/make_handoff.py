"""Build a portable Alpha 224 → 225 research handoff, or verify it offline."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
LABEL = "IDDCD-3.0-Alpha-225-handoff"
LIST = "HANDOFF.sha256"
MANIFEST = "src/SHA256SUMS224"
EXPECTED = "bf5737c1b78c65f1c016caa605da84653e3a0780030eb25d0e0f57d4b522e574"
FIXTURES = {"attribution220.jsonl.gz", "audit220.jsonl.gz", "develop221.jsonl.gz",
            "fork223.jsonl.gz", "horizon224_v224.jsonl.gz"}


def members():
    raw = (HERE / MANIFEST).read_bytes()
    if sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("研究清单校验失败")
    output = {MANIFEST: raw}
    for line in raw.decode("utf-8").splitlines():
        checksum, name = line.split("  ", 1)
        if name.endswith(".gz") and name not in FIXTURES:
            continue
        path = "src/" + name
        raw_file = (HERE / path).read_bytes()
        if sha256(raw_file).hexdigest() != checksum:
            raise ValueError(f"原始研究文件不符 {path}")
        output[path] = raw_file
    for path in ("handoff/START-HERE.md", "handoff/IDDCD-3.0-Handoff-Alpha-225.md",
                 "make_handoff.py"):
        output[path] = (HERE / path).read_bytes()
    return output


def checksums(items):
    return "".join(sha256(items[p]).hexdigest() + "  " + p + "\n"
                   for p in sorted(items)).encode("utf-8")


def build(items, archive):
    items[LIST] = checksums(items)
    archive.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=archive.parent) as folder:
        tmp = Path(folder) / archive.name
        with ZipFile(tmp, "w") as z:
            for path in sorted(items):
                entry = ZipInfo(LABEL + "/" + path, (2026, 12, 31, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                z.writestr(entry, items[path], compress_type=ZIP_DEFLATED, compresslevel=6)
        with ZipFile(tmp) as z:
            if len(z.namelist()) != len(items) or z.testzip() is not None:
                raise ValueError("交接包校验失败")
        try:
            archive.hardlink_to(tmp)
        except FileExistsError:
            if tmp.read_bytes() != archive.read_bytes():
                raise ValueError(f"输出文件已经存在且内容不同，保留原件 {archive}")
    print(sha256(archive.read_bytes()).hexdigest(), archive.name)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="在解压后的交接包中核对全部文件")
    cli.add_argument("--out", type=Path, default=HERE.parent / "downloads" / (LABEL + ".zip"))
    args = cli.parse_args()
    try:
        items = members()
        if args.check:
            if (HERE / LIST).read_bytes() != checksums(items):
                raise ValueError("交接包清单不符")
            print(f"已核对 {len(items)} 个文件。请先读 handoff/START-HERE.md")
        else:
            build(items, args.out)
    except (ValueError, OSError) as exc:
        cli.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
