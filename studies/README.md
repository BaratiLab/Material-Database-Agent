# Controlled extraction studies

Choose a study from the [domain and backbone matrix](../README.md#explore-the-studies). The [index](index.csv) maps each published study ID to its directory. The three extraction arms use the same source material within a study. Deprecation of earlier endpoints and rate limits on the Qwen-3.5-397B service prevented the full comparison from being repeated with the original models. The controlled studies used newer hosted Astra and Sol models and locally served Qwen4.

| Inside a study | What to open |
|---|---|
| `single/`, `multi/`, `sciex/` | `predictions.csv` for released records, `matches.csv` for unique reference assignments, `locators.csv` for source pointers, and `audit.csv` for the individual audit judgments |
| `three_way/` | Comparisons on common records and field-specific numeric intersections |
| `pilot/` | Document-splitting, image-access and repeated-reading trials on individual papers |
| `telemetry/` | Available runtime, resource and cost measurements |
| `source/` | Protocols, prompts and the original study-specific scorer code, preserved with its native directory conventions |
| `manifest.csv` | Original file paths, byte sizes and SHA-256 checksums |

Start with the [OFET scoring code and protocols](ofet/astra62/source/), [MeltpoolNet document-worker output](meltpoolnet/astra62/multi/), or [HEA/CCA Qwen4 study](hea_cca/qwen4/).

Prediction rows have stable IDs. HEA/CCA includes the scientific export and normalized scorer values. OFET retains six device fields. MeltpoolNet retains numeric and categorical measurements, row IDs, document IDs and DOIs. A single cited location can support several cells. Use the modality counts from each arm when counting evidence types.

The [offline analyses](../analysis/) run on this release. The preserved study-specific code records how the original experiments were performed and may reference the native study workspace. Fresh extraction or re-adjudication needs the source articles and supplements. Article text, figures and native session histories are excluded from this distribution.
