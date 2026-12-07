"""Count matches and audit outcomes in the nine frozen study bundles."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


def read_table(archive, name):
    return list(csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig"))))


def verify(archive):
    manifest = read_table(archive, "manifest.csv")
    if set(archive.namelist()) != {r["file"] for r in manifest} | {"manifest.csv"}:
        raise ValueError(f"Unexpected archive contents in {archive.filename}")
    for row in manifest:
        body = archive.read(row["file"])
        if (
            len(body) != int(row["bytes"])
            or hashlib.sha256(body).hexdigest() != row["sha256"]
        ):
            raise ValueError(f"Checksum mismatch for {archive.filename}, {row['file']}")


def table(path, data):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path.cwd())
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    coverage, audits = [], []
    yes = {"true", "yes"}
    for path in sorted((HERE / "studies").glob("*.zip")):
        with ZipFile(path) as archive:
            verify(archive)
            for arm in ("single", "multi", "sciex"):
                counts = json.loads(archive.read(arm + "/counts.json"))
                matches = read_table(archive, arm + "/matches.csv")
                if (
                    len({r["reference_line"] for r in matches}) != counts["unique"]
                    or len(matches) != counts["unique"]
                ):
                    raise ValueError(f"Reference count mismatch for {path.stem}, {arm}")
                predictions = read_table(archive, arm + "/predictions.csv")
                row_ids = {r["row_id"] for r in predictions}
                if (
                    len(row_ids) != len(predictions)
                    or len(predictions) != counts["released_rows"]
                ):
                    raise ValueError(
                        f"Prediction count mismatch for {path.stem}, {arm}"
                    )
                for ledger in (matches, read_table(archive, arm + "/locators.csv")):
                    if any(r["row_id"] not in row_ids for r in ledger):
                        raise ValueError(
                            f"Unresolved prediction ID in {path.stem}, {arm}"
                        )
                coverage.append(
                    dict(
                        study=path.stem,
                        arm=arm,
                        **counts,
                        coverage_pct=round(
                            100 * counts["unique"] / counts["reference"], 3
                        ),
                    )
                )
                draws = read_table(archive, arm + "/audit.csv")
                rows = [r for r in draws if r["kind"] == "row"]
                cells = [r for r in draws if r["kind"] == "cell"]
                audits.append(
                    dict(
                        study=path.stem,
                        arm=arm,
                        rows=len(rows),
                        cells=len(cells),
                        unsupported_rows=sum(
                            r["verdict"] == "unsupported" for r in rows
                        ),
                        contradicted_rows=sum(
                            r["verdict"] == "contradicted" for r in rows
                        ),
                        unresolved_rows=sum(
                            r["verdict"] == "indeterminate" for r in rows
                        ),
                        unsupported_cells=sum(
                            r["verdict"] == "unsupported" for r in cells
                        ),
                        contradicted_cells=sum(
                            r["verdict"] == "contradicted" for r in cells
                        ),
                        fabricated_cells=sum(
                            r["fabricated"].lower() in yes for r in cells
                        ),
                        fabrication_indeterminate=sum(
                            r["fabricated"].lower() == "indeterminate" for r in cells
                        ),
                        affirmative_locator=sum(
                            r["citation_supported"].lower() in yes for r in cells
                        ),
                        supported_and_linked=sum(
                            r["verdict"] == "supported"
                            and r["citation_supported"].lower() in yes
                            for r in cells
                        ),
                    )
                )
    if len(coverage) != 27:
        raise ValueError("Expected nine study bundles with three arms each")
    table(output / "revision_coverage.csv", coverage)
    table(output / "revision_audits.csv", audits)


if __name__ == "__main__":
    main()
