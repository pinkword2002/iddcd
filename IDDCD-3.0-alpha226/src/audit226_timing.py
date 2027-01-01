"""Post-result descriptive timing, prompted by the identical long-swap S40.

Count the first actual change with vs without permission, irrespective of
severity. No new testing, subsetting of the main outcomes or confidence claim.
"""
from base64 import b64decode
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
from struct import iter_unpack

ROOT = Path(__file__).resolve().parent


def difference(left, right):
    def sequence(episode):
        for code, mask, _, held, _, _ in iter_unpack("<6I", b64decode(episode["log"], validate=True)):
            yield (held, mask, code & 7)
    pairs = list(zip(sequence(left), sequence(right), strict=True))
    if len(pairs) != 94:
        raise ValueError("short episode")
    counts = Counter(windows=1, severityChanged=int(left["acute"] != right["acute"]))
    for i, tag in enumerate(("hold", "mask", "command")):
        t = next((t for t, (x, y) in enumerate(pairs, 1) if x[i] != y[i]), 0)
        counts[tag+"By8"] = int(1 <= t <= 8)
        counts[tag+"By48"] = int(1 <= t <= 48)
        counts[tag+"LateOnly"] = int(t > 48)
        counts[tag+"Any"] = int(t != 0)
    if not counts["holdBy48"] and counts["severityChanged"]:
        raise ValueError("outcome preceded treatment")
    return counts


def main():
    archive = ROOT / "audit226.jsonl.gz"
    summary = json.loads((ROOT / "audit226.json").read_bytes())
    if sha256(archive.read_bytes()).hexdigest() != summary["archive"]:
        raise ValueError("changed archive")
    totals = {kind: Counter() for kind in summary["rates"]}
    with gzip.open(archive, "rt", encoding="utf8") as f:
        for row in f:
            record = json.loads(row)
            for episode in record["history"]["adaptive226"]["episodes"]:
                x = episode["output"]["adaptive226"]["paths"]
                y = episode["output"]["noopen226"]["paths"]
                for k in totals:
                    totals[k].update(difference(x[k], y[k]))
    for kind, counts in totals.items():
        data = summary["counts"][kind]["adaptive226"]
        if counts["windows"] != 960 or any(counts[s+"Any"] != data[s+"Diff"]
                                           for s in ("hold", "mask", "command")):
            raise ValueError("window mismatch")
    print(json.dumps(totals, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
