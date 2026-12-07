"""Recalculate common-cohort field accuracy and descriptive two-seed results."""

import argparse
import csv
import json
from math import isclose
from pathlib import Path
from statistics import mean, stdev
from zipfile import ZipFile
from replay import HERE, read_table, table

ARMS = ("single", "multi", "sciex")
MP_ARM = dict(single_agent="single", mda="multi", sciex_reconstructed="sciex")


def numeric(v):
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def depth(archive, gold):
    name = "original_frozen_shared"
    mapped = [
        r
        for r in read_table(archive, "three_way/head_to_head_mapping.csv")
        if r["cohort"] == name
    ]
    scored = [
        r
        for r in read_table(archive, "three_way/head_to_head.csv")
        if r["cohort"] == name and r["field"] == "depth of meltpool"
    ]
    results = {}
    for row in scored:
        arm = MP_ARM[row["model"]]
        selected = [r for r in mapped if r["model"] == row["model"]]
        # The original shared-mapping CSV stores reconstructed_line as its own
        # evaluation-row numbering. Use stable row IDs from the matching ledger.
        ids = {
            r["reference_line"]: r["row_id"]
            for r in read_table(archive, arm + "/matches.csv")
        }
        predictions = {
            r["row_id"]: numeric(r["depth of meltpool"])
            for r in read_table(archive, arm + "/predictions.csv")
        }
        tp = fp = fn = 0
        for rec in selected:
            line = rec["reference_line"]
            x, y = gold[int(line)], predictions[ids[line]]
            if y is not None:
                if x is not None and abs(x - y) <= 0.01:
                    tp += 1
                else:
                    fp += 1
            elif x is not None:
                fn += 1
        if (tp, fp, fn) != tuple(int(row[k]) for k in ("tp", "fp", "fn")):
            raise ValueError(f"Depth outcome mismatch in {archive.filename}, {arm}")
        results[arm] = 200 * tp / (2 * tp + fp + fn)
    return "depth_F1_percent", len(selected), results


def mae(archive, domain):
    errors = {}
    for arm in ARMS:
        frozen = json.loads(archive.read(arm + "/cohorts.json"))["frozen"]
        cells = read_table(archive, arm + "/mapped_cells.csv")
        if domain == "HEA":
            errors[arm] = {
                int(r["ref"]): abs(float(r["x"]) - float(r["y"]))
                for r in cells
                if r["field"] == "sy" and r["x"] and r["y"] and int(r["ref"]) in frozen
            }
        else:
            errors[arm] = {
                int(r["reference_line"]): abs(
                    float(r["reference"]) - float(r["prediction"])
                )
                for r in cells
                if r["field"] == "RTMob"
                and r["point_error"]
                and int(r["reference_line"]) in frozen
            }
    common = set.intersection(*(set(v) for v in errors.values()))
    scores = {
        arm: mean(errors[arm][ref] for ref in common) if common else None
        for arm in ARMS
    }
    if domain == "HEA":
        published = {
            r["arm"]: numeric(r["common_MAE"])
            for r in read_table(archive, "three_way/head_to_head.csv")
            if r["field"] == "sy" and r["cohort"] == "shared_frozen"
        }
    else:
        published = {
            r["arm"]: r["mae"]
            for r in json.loads(archive.read("three_way/scores.json"))
            if r["field"] == "RTMob"
            and r["cohort"] == "shared_frozen"
            and r["analysis"] == "point"
            and r["case"] == "complete"
        }
    for arm, value in scores.items():
        if value != published[arm] and not (
            value is not None
            and published[arm] is not None
            and isclose(value, published[arm])
        ):
            raise ValueError(f"MAE mismatch in {archive.filename}, {arm}")
    return (
        ("yield_MAE_MPa" if domain == "HEA" else "mobility_MAE_cm2_per_Vs"),
        len(common),
        scores,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path.cwd())
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=True)
    with (HERE.parent / "table2_meltpoolnet/meltpoolnet_regression.csv").open() as f:
        gold = {
            line: numeric(
                next(v for k, v in r.items() if k.strip() == "depth of meltpool")
            )
            for line, r in enumerate(csv.DictReader(f), 2)
        }
    metrics, variability = [], []
    for p in sorted((HERE / "studies").glob("*.zip")):
        with ZipFile(p) as z:
            if p.stem.startswith("meltpoolnet"):
                metric, n, scores = depth(z, gold)
            else:
                metric, n, scores = mae(
                    z, "HEA" if p.stem.startswith("refractory") else "OFET"
                )
            metrics.append(dict(study=p.stem, metric=metric, n=n, **scores))
            if "seeds/seed-11/counts.json" in z.namelist():
                ns = [
                    len(read_table(z, f"seeds/seed-{s}/reference_matches.csv"))
                    for s in (11, 29)
                ]
                variability.append(
                    dict(
                        study=p.stem,
                        seed_11=ns[0],
                        seed_29=ns[1],
                        mean=mean(ns),
                        sample_sd=stdev(ns),
                    )
                )
    table(out / "shared_accuracy.csv", metrics)
    table(out / "seed_matches.csv", variability)


if __name__ == "__main__":
    main()
