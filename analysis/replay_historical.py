"""Recalculate the historical exports' duplicate counts and publication-linked precision."""

import argparse
import csv
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
HISTORICAL = ROOT / "results/historical"


def dict_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def replay(domain, model, annotations, recovered_ids):
    mp = domain == "MP"
    table = "meltpoolnet" if mp else "hea_cca"
    module = runpy.run_path(str(ROOT / "benchmarks" / table / model / "evaluate.py"))
    config, lib = module["CONFIG"], module["lib"]
    with config["reconstructed"].open(encoding="utf-8-sig", newline="") as f:
        header, *records = [
            [s.strip() for s in r] for r in csv.reader(f, skipinitialspace=True)
        ]
    keys = (
        [(recovered_ids[i], *r) for i, r in enumerate(records)]
        if domain == "HEA" and model == "gpt52"
        else [tuple(r) for r in records]
    )
    excess = len(keys) - len(set(keys))
    matches = [r for r in annotations if r["domain"] == domain and r["model"] == model]
    linked = {
        (int(r["ref_data_row"]), int(r["pred_data_row"]))
        for r in matches
        if r["publication_matches"] == "True"
    }
    if mp:
        counts = lib.evaluate(config, config["here"])[0]
        grounded = lib.evaluate(
            dict(config, pairs=[p for p in config["pairs"] if p in linked]),
            config["here"],
        )[0]
        agree = sum(tp for tp, _, _ in counts.values())
        populated = sum(tp + fp for tp, fp, _ in counts.values())
        pub_agree = sum(tp for tp, _, _ in grounded.values())
    else:
        gold = config["orig_reader"](config["original"])
        pred = config["recon_reader"](config["reconstructed"])
        agree = populated = pub_agree = 0
        for a, b in lib.parse_mapping(config["mapping"]):
            for field in lib.PROPS:
                if pred[b][field] is not None:
                    populated += 1
                    exact = pred[b][field] == gold[a][field]
                    agree += exact
                    pub_agree += exact and (a - 1, b - 1) in linked
    return dict(
        domain=domain,
        model=model,
        rows=len(records),
        duplicate_excess=excess,
        publication_pairs=len(linked),
        agree=agree,
        populated=populated,
        publication_agree=pub_agree,
        publication_precision_pct=round(100 * pub_agree / populated, 2),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path.cwd())
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=True)
    annotations = dict_rows(HISTORICAL / "mapped_paper_identity.csv")
    recovered = [
        r["archive_folder"]
        for r in dict_rows(HISTORICAL / "gpt52_hea_source_folders.csv")
    ]
    result = []
    for expected in dict_rows(HISTORICAL / "historical_metrics.csv"):
        r = replay(expected["domain"], expected["model"], annotations, recovered)
        for k, v in r.items():
            if str(v) != expected[k]:
                raise ValueError(
                    f"{r['domain']} {r['model']} {k}: recomputed {v}, expected {expected[k]}"
                )
        result.append(r)
    with (out / "historical_replayed.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(result[0]))
        writer.writeheader()
        writer.writerows(result)


if __name__ == "__main__":
    main()
