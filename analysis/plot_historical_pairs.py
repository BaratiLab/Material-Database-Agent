"""Plot the numeric pairs from the ten original evaluators. Requires matplotlib."""

import argparse
import csv
import math
import runpy
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "gpt54": "GPT-5.4",
    "gpt52": "GPT-5.2",
    "claude": "Opus 4.6",
    "glm": "GLM 5V Turbo",
    "qwen": "Qwen-3.5-397B",
}
FIELDS = {
    "MP": {
        "beam D": "Beam diameter\n(µm)",
        "Hatch spacing": "Hatch spacing\n(µm)",
        "E (J/mm)": "Linear energy\n(J/mm)",
        "depth of meltpool": "Pool depth\n(µm)",
        "d/w": "Depth / width",
        "melting T": "Melting T\n(K)",
    },
    "HEA": {
        "sigma_y": "Yield strength\n(MPa)",
        "sigma_max": "Maximum strength\n(MPa)",
        "epsilon": "Strain\n(%)",
        "E": "Young’s modulus\n(GPa)",
    },
}


def numeric_pairs(domain, model):
    """Return numeric pairs with one-based reference and prediction data-row IDs."""
    table = "meltpoolnet" if domain == "MP" else "hea_cca"
    module = runpy.run_path(str(ROOT / "benchmarks" / table / model / "evaluate.py"))
    config, lib = module["CONFIG"], module["lib"]
    if domain == "HEA":
        original = config["orig_reader"](config["original"])
        predicted = config["recon_reader"](config["reconstructed"])
        for gold, output in lib.parse_mapping(config["mapping"]):
            for field in FIELDS[domain]:
                x, y = original[gold][field], predicted[output][field]
                if x is not None and y is not None:
                    yield field, gold - 1, output - 1, x, y
        return
    original, predicted = [
        lib.load_csv(config[k]) for k in ("original", "reconstructed")
    ]
    for field, spec in {**config["fields"], "melting T": config["melting"]}.items():
        oi = lib.col_index(original[0], spec["ocol"])
        pi = lib.col_index(predicted[0], spec["rcol"])
        # Historical scale functions multiply the reference by either 1 or 0.001.
        # Undo this conversion on predictions so every model uses reference units.
        factor = spec.get("scale", lib.scale_identity)(1)
        for gold, output in config["pairs"]:
            x = lib.parse_float(original[gold][oi])
            y = lib.parse_float(predicted[output][pi])
            if x is not None and y is not None:
                yield field, gold, output, x, y / factor


def draw(domain, out, identities):
    colors = ("#226580", "#bb5329")
    records = []
    for model in MODELS:
        for field, ref, pred, x, y in numeric_pairs(domain, model):
            if not (math.isfinite(x) and math.isfinite(y)):
                continue
            same = identities[domain, model, ref, pred]
            records.append((field, model, ref, pred, x, y, same))
    stem = "historical_meltpool_pairs" if domain == "MP" else "historical_hea_pairs"
    with (out / (stem + ".csv")).open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            (
                "field",
                "model",
                "reference_data_row",
                "prediction_data_row",
                "reference",
                "extracted",
                "same_publication",
            )
        )
        writer.writerows(records)
    height = 1.50 * len(FIELDS[domain]) + 0.86
    fig, axes = plt.subplots(len(FIELDS[domain]), len(MODELS), figsize=(9.2, height))
    fig.subplots_adjust(
        left=0.14, right=0.985, top=0.95, bottom=0.80 / height, wspace=0.25, hspace=0.32
    )
    for i, (field, label) in enumerate(FIELDS[domain].items()):
        field_values = [r for r in records if r[0] == field]
        lo = min(min(r[4:6]) for r in field_values)
        hi = max(max(r[4:6]) for r in field_values)
        pad = max((hi - lo) * 0.055, 0.001)
        limits = (lo - pad, hi + pad)
        ticks = MaxNLocator(nbins=3, steps=[1, 2, 2.5, 5, 10]).tick_values(*limits)
        ticks = [t for t in ticks if limits[0] <= t <= limits[1]]
        for j, (model, name) in enumerate(MODELS.items()):
            ax = axes[i, j]
            data = [r for r in field_values if r[1] == model]
            ax.plot(limits, limits, color="#798085", lw=0.85, zorder=0)
            for match, marker, color in [
                (True, "o", colors[0]),
                (False, "x", colors[1]),
            ]:
                group = [r for r in data if r[-1] == match]
                if group:
                    ax.scatter(
                        [r[4] for r in group],
                        [r[5] for r in group],
                        marker=marker,
                        color=color,
                        s=12,
                        alpha=0.72,
                        linewidths=0.8,
                    )
            ax.set(xlim=limits, ylim=limits, xticks=ticks, yticks=ticks, aspect="equal")
            ax.tick_params(labelsize=7.5, length=2.2, width=0.55, pad=2)
            for spine in ax.spines.values():
                spine.set_color("#a8aeb0")
                spine.set_linewidth(0.55)
            ax.text(
                0.045,
                0.95,
                f"n = {len(data)}",
                transform=ax.transAxes,
                va="top",
                fontsize=7.4,
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.8, pad=0.5),
            )
            if not j:
                ax.set_ylabel(label, fontsize=8.6)
            if not i:
                ax.set_title(name, fontsize=9.8, pad=5)
    fig.text(
        0.55,
        0.48 / height,
        "Reference value (horizontal)   ·   Extracted value (vertical)",
        ha="center",
        fontsize=9,
    )
    items = [
        Line2D(
            [],
            [],
            linestyle="none",
            marker="o",
            markersize=4,
            color=colors[0],
            label="Matching publication",
        )
    ]
    if domain == "HEA":
        items.append(
            Line2D(
                [],
                [],
                linestyle="none",
                marker="x",
                markersize=5,
                color=colors[1],
                label="Different or unverified publication",
            )
        )
    items.append(Line2D([], [], color="#798085", lw=0.9, label="Identity"))
    fig.legend(
        handles=items,
        loc="lower center",
        bbox_to_anchor=(0.55, 0.015 / height),
        ncol=len(items),
        frameon=False,
        fontsize=8.6,
    )
    fig.savefig(out / (stem + ".pdf"), metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path.cwd())
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=True)
    with (ROOT / "results/historical/mapped_paper_identity.csv").open() as f:
        identities = {
            (
                r["domain"],
                r["model"],
                int(r["ref_data_row"]),
                int(r["pred_data_row"]),
            ): r["publication_matches"] == "True"
            for r in csv.DictReader(f)
        }
    for domain in FIELDS:
        draw(domain, out, identities)


if __name__ == "__main__":
    main()
