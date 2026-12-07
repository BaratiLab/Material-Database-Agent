"""Recalculate historical audit rates from the retained source decisions."""

import csv
import math
import argparse
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "results" / "historical"


def pct(n, d):
    return round(100 * n / d, 2)


def write(name, records):
    with (OUT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def load(name):
    with (DATA / name).open() as f:
        return list(csv.DictReader(f, delimiter="\t" if name.endswith(".tsv") else ","))


def key(r):
    return (r["domain"], r["model"], r["data_row"])


def wilson(n, d):
    z = 1.959964
    p = n / d
    center = (p + z * z / (2 * d)) / (1 + z * z / d)
    half = z * math.sqrt(p * (1 - p) / d + z * z / (4 * d * d)) / (1 + z * z / d)
    return f"{max(0, 100 * (center - half)):.1f}–{min(100, 100 * (center + half)):.1f}"


def summarize():
    decisions = {}
    for draw, reviews in [
        ("sample.csv", "row_review.tsv"),
        ("cell_sample.csv", "cell_review.tsv"),
    ]:
        samples = {key(r): r for r in load(draw)}
        reviewed = {key(r): r for r in load(reviews)}
        assert len(samples) == len(reviewed) == 40 and samples.keys() == reviewed.keys()
        decisions[reviews] = [
            dict(samples[k], **{h: v for h, v in r.items() if h not in samples[k]})
            for k, r in reviewed.items()
        ]
    out, modal, stats = [], [], []
    for r in load("historical_metrics.csv"):
        take = lambda name: [
            x for x in decisions[name] if (r["domain"], r["model"]) == key(x)[:2]
        ]
        rows, cells = take("row_review.tsv"), take("cell_review.tsv")
        assert len(rows) == len(cells) == 4
        counts = Counter(x["row_status"] for x in rows)
        c = Counter(x["cell_status"] for x in cells)
        fab = Counter(x["fabrication"] for x in cells)
        linked = sum(
            x["cell_status"] == "supported" and x["emitted_fine_locator"] == "yes"
            for x in cells
        )
        d, m = r["domain"], r["model"]
        out.append(
            dict(
                domain=d,
                model=m,
                row_n=4,
                row_supported=counts["supported"],
                row_unsupported=counts["unsupported"],
                row_contradicted=counts["contradicted"],
                row_indeterminate=counts["indeterminate"],
                unsupported_row_pct=pct(counts["unsupported"], 4),
                cell_n=4,
                cell_frame=cells[0]["frame"],
                cell_supported=c["supported"],
                cell_unsupported=c["unsupported"],
                cell_contradicted=c["contradicted"],
                cell_indeterminate=c["indeterminate"],
                fabricated_yes=fab["yes"],
                fabrication_indeterminate=fab["indeterminate"],
                fabricated_yes_pct=pct(fab["yes"], 4),
                supported_with_emitted_fine_locator=linked,
                strict_provenance_pct=pct(linked, 4),
            )
        )
        for met, n in [
            ("unsupported rows", counts["unsupported"]),
            (
                "unsupported or contradicted rows",
                counts["unsupported"] + counts["contradicted"],
            ),
            ("fabricated yes", fab["yes"]),
            ("fabrication indeterminate", fab["indeterminate"]),
            ("supported cells", c["supported"]),
            ("supported with emitted fine locator", linked),
        ]:
            stats.append(
                dict(
                    domain=d,
                    model=m,
                    metric=met,
                    count=n,
                    n=4,
                    percent=pct(n, 4),
                    wilson_95_percent=wilson(n, 4),
                )
            )
        for mode in sorted(set(v["modality"] for v in cells)):
            group = [v for v in cells if v["modality"] == mode]
            cnt = Counter(v["cell_status"] for v in group)
            modal.append(
                dict(
                    domain=d,
                    model=m,
                    review_evidence=mode,
                    draws=len(group),
                    supported=cnt["supported"],
                    contradicted=cnt["contradicted"],
                    unsupported=cnt["unsupported"],
                    indeterminate=cnt["indeterminate"],
                    expanded_supported_cells=round(
                        int(cells[0]["frame"]) * cnt["supported"] / 4, 1
                    ),
                )
            )
    pooled = []
    historical = {(r["domain"], r["model"]): r for r in load("historical_metrics.csv")}
    for domain in ["MP", "HEA"]:
        strata = [r for r in out if r["domain"] == domain]
        for measure in [
            "row_unsupported",
            "row_indeterminate",
            "cell_supported",
            "cell_unsupported",
            "cell_contradicted",
            "cell_indeterminate",
            "fabricated_yes",
            "fabrication_indeterminate",
            "supported_with_emitted_fine_locator",
        ]:
            weights = [
                int(historical[domain, r["model"]]["rows"])
                if measure.startswith("row_")
                else int(r["cell_frame"])
                for r in strata
            ]
            expanded = sum(r[measure] * w / 4 for r, w in zip(strata, weights))
            pooled.append(
                dict(
                    domain=domain,
                    measure=measure,
                    draws=20,
                    observed=sum(r[measure] for r in strata),
                    population=sum(weights),
                    estimated_count=round(expanded, 2),
                    estimated_pct=pct(expanded, sum(weights)),
                )
            )
    write("domain_audit_estimates.csv", pooled)
    write("audit_metrics.csv", out)
    write("audit_intervals.csv", stats)
    write("audit_by_modality.csv", modal)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path.cwd())
    OUT = parser.parse_args().output
    OUT.mkdir(parents=True, exist_ok=True)
    summarize()
