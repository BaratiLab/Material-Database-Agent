# Material Database Agent

Material Database Agent extracts materials measurements from research articles and figures. This repository contains the PDF conversion server, extraction protocols, frozen predictions, and code used to evaluate the results.

## Explore the studies

Each link opens one study on GitHub. Within a study, `single/`, `multi/`, and `sciex/` contain the predictions and scores for single-agent MDA, document-worker MDA, and the SciEx reconstruction. Open `source/` for the protocols and scoring implementation.

| Dataset | GPT-6.2 Astra High | GPT-6.2 Sol High | Qwen4-35B-A3B |
|---|---|---|---|
| MeltpoolNet · process conditions and melt-pool geometry | [Astra](studies/meltpoolnet/astra62/) | [Sol](studies/meltpoolnet/sol62/) | [Qwen4](studies/meltpoolnet/qwen4/) |
| Refractory HEA/CCA · alloy mechanical properties | [Astra](studies/hea_cca/astra62/) | [Sol](studies/hea_cca/sol62/) | [Qwen4](studies/hea_cca/qwen4/) |
| P3HT OFET · polymer transistor devices | [Astra](studies/ofet/astra62/) | [Sol](studies/ofet/sol62/) | [Qwen4](studies/ofet/qwen4/) |

For example, the Astra multi-agent OFET extraction released [413 device records](studies/ofet/astra62/multi/predictions.csv). Its [assignment table](studies/ofet/astra62/multi/matches.csv) identifies the 32 unique matches to reference devices. The [study guide](studies/) explains the file layout, record identifiers and audit denominators.

## Reproduce the results

From the repository root, run the following with Python 3.10 or later. The table analyses use the standard library and the data in this checkout. They run offline.

```bash
python3 analysis/reproduce.py --output build/
```

Add `--figures` to regenerate the [MeltpoolNet paired-property plot](results/figures/historical_meltpool_pairs.pdf), the [HEA/CCA plot](results/figures/historical_hea_pairs.pdf), and their underlying CSVs. That option requires Matplotlib. Compare the output with the published [coverage](results/coverage.csv), [shared-cohort accuracy](results/shared_accuracy.csv), [source audits](results/source_audits.csv) and [seed comparisons](results/seed_matches.csv). [Analysis commands and metric definitions](analysis/)

## Extract from new papers

The [extraction guide](docs/extraction.md) explains how to configure the [Marker MCP server](marker_pdfs/), convert PDFs and assign documents to extraction agents. The [source inventories](data/publications/) identify the papers used in the benchmarks.

## Original benchmarks

The [MeltpoolNet](benchmarks/meltpoolnet/) and [HEA/CCA](benchmarks/hea_cca/) benchmarks contain the five historical model exports, the original reference tables, the 100-pair mappings and each model’s evaluator. The [historical audit](results/historical/) checks duplicates and paper attribution. The [bulk-modulus workbook](data/bulk_modulus/) contains the separate text-only benchmark.

The manuscript cites [the frozen code release](https://github.com/BaratiLab/Material-Database-Agent/tree/fe9b63e2087888fbb9b7e76aa3e913c1bdc77529). The current layout preserves its study IDs, data and scoring conventions.
