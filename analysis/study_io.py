"""Read the study index and validate the frozen files used by the analyses."""

import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDIES = ROOT / "studies"


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def studies():
    for row in read_table(STUDIES / "index.csv"):
        yield row["study"], row["dataset"], STUDIES / row["directory"]


def verify(directory):
    manifest = read_table(directory / "manifest.csv")
    expected = {row["file"] for row in manifest} | {"manifest.csv"}
    actual = {
        path.relative_to(directory).as_posix()
        for path in directory.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    if actual != expected:
        raise ValueError(f"Study contents differ from the release manifest in {directory}")
    for row in manifest:
        path = directory / row["file"]
        data = path.read_bytes()
        if len(data) != int(row["bytes"]) or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError(f"Checksum mismatch for {path}")


def write_table(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
