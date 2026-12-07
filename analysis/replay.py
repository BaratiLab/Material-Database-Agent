"""Count matches and audit outcomes in the nine frozen studies."""

import argparse
import json
from pathlib import Path

from study_io import read_table, studies, verify, write_table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path.cwd())
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    coverage, audits = [], []
    yes = {"true", "yes"}
    for study_id, _, directory in studies():
        verify(directory)
        for arm in ("single", "multi", "sciex"):
            counts = json.loads((directory / arm / "counts.json").read_text())
            matches = read_table(directory / arm / "matches.csv")
            if (
                len({r["reference_line"] for r in matches}) != counts["unique"]
                or len(matches) != counts["unique"]
            ):
                raise ValueError(f"Reference count mismatch for {study_id}, {arm}")
            predictions = read_table(directory / arm / "predictions.csv")
            row_ids = {r["row_id"] for r in predictions}
            if (
                len(row_ids) != len(predictions)
                or len(predictions) != counts["released_rows"]
            ):
                raise ValueError(
                    f"Prediction count mismatch for {study_id}, {arm}"
                )
            for ledger in (matches, read_table(directory / arm / "locators.csv")):
                if any(r["row_id"] not in row_ids for r in ledger):
                    raise ValueError(
                        f"Unresolved prediction ID in {study_id}, {arm}"
                    )
            coverage.append(
                dict(
                    study=study_id,
                    arm=arm,
                    **counts,
                    coverage_pct=round(
                        100 * counts["unique"] / counts["reference"], 3
                    ),
                )
            )
            draws = read_table(directory / arm / "audit.csv")
            rows = [r for r in draws if r["kind"] == "row"]
            cells = [r for r in draws if r["kind"] == "cell"]
            audits.append(
                dict(
                    study=study_id,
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
        raise ValueError("Expected nine studies with three arms each")
    write_table(output / "coverage.csv", coverage)
    write_table(output / "source_audits.csv", audits)


if __name__ == "__main__":
    main()
