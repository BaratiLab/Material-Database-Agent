# Data and scoring for the revised Material Database Agent benchmarks

Nine studies compare a single-agent reader, document-level MDA and a paper-based reconstruction of SciEx. Each study used one backbone and one domain. The domain denominators are 783 MeltpoolNet records with supplied papers, 338 HEA/CCA records verified in their numbered source folders and 218 P3HT OFET device records. The five-backbone historical comparisons retain the original per-model frozen mappings.

## Reproduce the figures and tables

Run the following commands from this directory with Python 3.10 or newer. The table commands use only the standard library. The plotting command requires Matplotlib and uses its noninteractive backend.

```sh
python3 replay.py --output /tmp/mda-replay
python3 replay_shared.py --output /tmp/mda-replay
python3 replay_historical.py --output /tmp/mda-replay
python3 replay_historical_audit.py --output /tmp/mda-replay
python3 plot_historical_pairs.py --output /tmp/mda-replay
```

- [Revision coverage](revision_coverage.csv) counts unique reference assignments for each of the 27 arms. The replay verifies the bundle manifest and compares its assignment count with the original study total. Raw rows precede eligibility or grounding filters. Released rows are the scientific export used for matching.
- [Shared-cohort accuracy](shared_accuracy.csv) reports depth F1, yield-strength MAE and room-temperature mobility MAE. The replay scores the frozen MeltpoolNet assignments against the original reference and recalculates HEA/CCA and OFET point errors on the common numeric intersection of all three frozen cohorts. Each field score is checked against the original study result. A blank MAE has zero common numerical observations.
- [Source-audit counts](revision_audits.csv) count the sampled judgments for released rows and numeric cells. For an unsupported-row percentage divide by audited rows. For fabrication and supported-with-locator percentages divide by audited cells. Allow indeterminate outcomes in each denominator. The release gives the affirmative locator flag and the stricter conjunction of a supported value and an affirmative locator separately. For Sol HEA/CCA SciEx they are 59 and 56 of 60, respectively. The Qwen4 HEA/CCA SciEx arm had only 17 rows and 36 populated numeric cells to review.
- [Seed comparisons](seed_matches.csv) contain the observed counts and sample SD for Qwen4 on MeltpoolNet paper 24, HEA/CCA paper 4 and OFET paper 1. Each seed was used once on the indicated paper. Independent unseeded repeats and Markdown-only trials have their own records in the bundles.
- [Historical calculations](historical/) include the ten legacy exports’ row counts, exact duplicates, paper-identity checks and independently reviewed historical samples. Each of the ten historical runs contributed four sampled output rows and four separately selected numeric cells. The files include the 40 row decisions and 40 cell decisions, per-model Wilson intervals and population-weighted estimates. The archival GPT-5.2 HEA/CCA aggregation discarded the source folder column. The preserved 463-row folder lookup restores its grouping during replay. The five historical SI model-level totals and the domain cost allocations have different status: domain allocations are character-weighted estimates. Scope and counts are in the [allocation file](historical/resource_allocation_scenario.csv).
- The historical plots and their numeric pairs use the released model-specific parsers on the 100 frozen pairs per model. Columns give backbones, rows give properties, and axes show the reference and extracted values in the same units. Each property has common axis limits for all five backbones. Numeric coverage varies by property and model. Both correctly and incorrectly attributed numeric pairs are plotted. Repeated records can overlap.

## Study bundles

Each [study archive](studies/) contains three arm directories and a SHA-256 manifest. For example, open `studies/ofet_astra62_high_revision.zip` and read `multi/predictions.csv` for the 413 eligible endpoint records, `multi/matches.csv` for their 32 unique reference matches, or `multi/locators.csv` to locate evidence for individual claims. To inspect an archive without unpacking it:

```sh
unzip -l studies/ofet_astra62_high_revision.zip
unzip -p studies/ofet_astra62_high_revision.zip multi/counts.json
```

The frozen prediction exports carry stable row IDs. HEA/CCA includes both the reported values and the normalized `scoring_values.csv`. OFET retains all six display fields and adds the scientific row and paper IDs. MeltpoolNet retains the numeric/categorical columns, stable row IDs, source-document IDs and DOIs; free-form sample descriptions and title text are omitted. The locator tables carry file/panel/text pointers when a prediction supplied them. An evidence pointer can recur in several cells, and a cell can have multiple pointers. Use the original per-arm modality counts to compare source types. The arm directories also contain the released assignment list, per-field metrics, the adjudication for each audit draw and mapped-cell evaluation records. Different domains and study versions evaluated different mapped-cell frames. Read the per-study protocol and cohort fields before pooling those data.

The `source/` directory in each archive preserves model- and domain-specific matching/scoring source and scientific protocols. Original scripts reference the study’s native directory layout and its document, evaluation and CLI inputs. The top-level replay commands operate directly on the compact public release. They reuse frozen assignments and audit judgments and run without credentials, model calls or copies of the article PDFs. A fresh extraction or independent source review requires separately obtaining the articles and supplements. Author-distributed full documents, figure crops, source quotations and native session histories are excluded. Scientific values, annotations, document locators and aggregate resource records are included.

## Source publication inventories

The P3HT reference records come from the [OFET Database maintained by Nils Persson and colleagues](https://github.com/Imperssonator/OFET-Database). Its README gives the original dataset citation.

- [MeltpoolNet papers](sources/meltpoolnet_publications.csv) includes the proceedings paper identified by source URL.
- [HEA/CCA bibliography and supplied-folder checks](sources/hea_publications.csv) distinguishes the reference publication DOI from the paper in the supplied folder.
- [OFET paper inventory](sources/ofet_publications.csv) preserves the workbook DOI and the publication identity used for scoring, including corrected DOIs.
