"""Reassemble and verify the 16 IDDCD 3.0 Alpha 239 data parts offline."""
import argparse
import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, BadZipFile

ARCHIVE = "IDDCD-3.0-Alpha-239-data.zip"
FULL_HASH = "37c134e13474620d80c996419870c96596b0ac492bc2bacac83065dfa31a160f"
PARTS = (
    (15750000, "04b47725a8c1fb3cf31767a633bf9266fcfa4559a7c26cb14bfd8b72f17ef30e"),
    (15750000, "ffd6cd0ba52e61aa260a0e0d39c86c000045f22a5a7177597981797d80c1f9db"),
    (15750000, "1878e9822e8e1634d1c57217684a7c747856e603f9b29a184283c98535b829fe"),
    (15750000, "136d54b0e86bf358d837e46a40fe9b44d6a6856d275beef534ddbfd04b26c2ab"),
    (15750000, "91681ac7037e35b78cfd8a6c4fc35369ec04d2ea33e65c4be1a2ff076876edd7"),
    (15750000, "740610737f5f6e33154d9a0f7c393829cc9ab2480f650804c39afe94ad81513f"),
    (15750000, "7d5cd0d67429a4bacceaf9b2870bba82d04a67c42c2ff25751966f99a3dc7940"),
    (15750000, "18c577bc53aae557279eea729ecf041a599abd854f4eb9c71cd819d4e56f277d"),
    (15750000, "41379bfff208678ba22de66dda50f85e3109f15905807224890b6fe9ef2f0d39"),
    (15750000, "c97f7bac458321dc732f3e2741bcf274a18881c8da32f9c20b3befbfb0e83f93"),
    (15750000, "f8b0c26fa8f2f732cb65cf8ba74f907b0cddc34baa4a30fa6b1679b2ddaa60e3"),
    (15750000, "c2646e6fca0b240664473e69737c9219b55c32d54aa4eba78339a3c36fd83a41"),
    (15750000, "2bc2feff77feaee73385134e6723819d17a25135c47ebc9dbbf709389c51ac22"),
    (15750000, "7fbbb4df09b4f38246398f37fa207c31a8b77a9bb9792c6cb92c1ff350fa0927"),
    (15750000, "ab010f2d5cb88dfcf8f53551851abb1d79c6eaae87cdc54d3e6efb9c7d1aa795"),
    (15576009, "e7ddeb448cf2de383e2c57e580b6e377c183b1f2309002362f5e876b83c9d4fe"),
)
DOWNLOADS = Path(__file__).resolve().parent.parent / "downloads"


def verify(path):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != FULL_HASH:
            raise ValueError(f"SHA-256 mismatch: {path}. Existing files are preserved.")
    with ZipFile(path) as z:
        failed = z.testzip()
        if failed:
            raise ValueError(f"Invalid ZIP member: {failed}")


def join(folder, dst):
    if dst.exists():
        verify(dst)
        return "Already verified"
    dst.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dst.parent) as tmp:
        combined = Path(tmp) / ARCHIVE
        with combined.open("xb") as out:
            for i, (size, expected) in enumerate(PARTS, start=1):
                path = folder / f"{ARCHIVE}.part{i:02d}"
                if path.stat().st_size != size:
                    raise ValueError(f"Part size mismatch: {path}")
                h = hashlib.sha256()
                with path.open("rb") as f:
                    while block := f.read(1024 * 1024):
                        h.update(block)
                        out.write(block)
                if h.hexdigest() != expected:
                    raise ValueError(f"Part SHA-256 mismatch: {path}")
        verify(combined)
        # Publish the verified bytes without replacing any concurrent writer's file.
        os.link(combined, dst)
    return "Assembled and verified"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parts", type=Path, default=DOWNLOADS / ARCHIVE[:-4],
                   help="Folder containing part01 through part16")
    p.add_argument("--out", type=Path, default=DOWNLOADS / ARCHIVE,
                   help="Output ZIP (never overwrites a different file)")
    args = p.parse_args()
    try:
        status = join(args.parts, args.out)
    except (ValueError, OSError, BadZipFile) as error:
        p.exit(1, f"Cannot assemble {ARCHIVE}: {error}\n")
    print(f"{status}   {args.out}\nSHA-256   {FULL_HASH}")
