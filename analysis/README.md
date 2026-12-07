# Analysis commands

Run `python3 analysis/reproduce.py --output build/` from the repository root to reproduce the comparison tables. Add `--figures` for the paired plots. Each analysis can also run on its own with the same `--output` option.

| Script | Output or purpose |
|---|---|
| [replay.py](replay.py) | Verifies study manifests, prediction IDs and assignments, then generates [coverage](../results/coverage.csv) and [source-audit counts](../results/source_audits.csv) for 27 arms. |
| [replay_shared.py](replay_shared.py) | Recomputes [field accuracy](../results/shared_accuracy.csv) on shared frozen records and [match-count variability](../results/seed_matches.csv) on the three two-seed studies. |
| [replay_historical.py](replay_historical.py) | Recomputes duplicate counts and publication-linked agreement from the ten [historical benchmark exports](../benchmarks/). |
| [replay_historical_audit.py](replay_historical_audit.py) | Replays [audit proportions and intervals](../results/historical/) from the retained row and cell decisions. |
| [plot_historical_pairs.py](plot_historical_pairs.py) | Generates two PDFs and the paired-value CSVs for all five historical models. Requires Matplotlib. |

## Reading the measurements

Coverage counts unique reference assignments. Raw rows precede eligibility or grounding filters. Field accuracy uses records matched by all three arms for the same model. A blank mean absolute error indicates zero common numeric pairs. A two-seed sample SD describes the two observations on the selected article.

Audit rates use the audited row or cell denominator, retaining indeterminate judgments. An affirmative locator flag and a value supported at that locator are separate columns. For the Sol HEA/CCA SciEx arm they are 59 and 56 of 60 cells, respectively. The Qwen4 HEA/CCA SciEx audit covers all 17 released rows and 36 populated numeric cells.

The [historical review](../results/historical/) sampled four rows and four separately selected numeric cells per model and domain. Publication-linked agreement also checks the prediction’s paper identity. The GPT-5.2 HEA/CCA source-folder lookup restores the identifiers lost in aggregation. [Cost allocations](../results/historical/resource_allocation_scenario.csv) estimate domain totals by source-text size. The paired plots preserve field-specific numeric denominators and use common reference-unit axes across models.
