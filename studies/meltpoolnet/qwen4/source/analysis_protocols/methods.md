# Scoring decisions — Qwen4 MeltpoolNet reproduction (frozen 2026-12-04)

Adapted from the completed Astra run's `analysis_protocols/methods.md`
(SHA-256 `4cccdc2555cb6a8a47bacd13a9f8f5be53490743e62a71906e7537151bf1f178`,
anchor-verified) with the amendments below. Each paper ID denotes a source in
`source_papers.csv`. The supplied DOI list has 36 entries for the 37 numbered
papers. Paper 13 has a proceedings URL in the original reference. This run
preserves source-only extracted DOI values separately from supplied
bibliographic metadata.

## Extraction and units

The source JSON follows SI Section S3 (Astra `single_agent_session/SCHEMA.md`,
anchor hash `bc7b9b5e3fec77432d74365719d0329f95fa4580489d0f25cacfa074d35f9bb7`,
staged unchanged as `analysis_protocols/SCHEMA.md`). Geometric lengths, hatch,
beam and layer are in µm. The older legacy CSV converter
(`extract_inference_codex_to_csv.py`, quarantined from inference inputs)
expects mm for three process keys and would silently lose these values; the
new converter reads the SI keys directly and conversions are verified through
the actual export path. A property override in an experiment takes precedence
over the document value, including an explicit null when the document constant
is inapplicable. Original rows, source paths and per-cell citations stay in the
output. Provenance counts concern the standard numeric fields. Identifiers,
free-text labels and open-ended other ratios are excluded from these
denominators. "Distinct source paths" counts a global property once per
document, and each separately emitted experimental claim once. "Populated
numeric cells" counts the values after shared properties are expanded onto
experiment rows.

Corpus limitation carried from the supplied Marker rendition: 151 image
references in 30 documents name JPEG files the parser never exported. All 442
exported JPEGs resolve within their own document. Workers treat an unresolved
reference as unavailable image evidence and record it in the source-inspection
manifest; its content is never inferred. The identical corpus (byte-verified)
served the Astra run, so inputs remain comparable.

## Pairing and cohorts

Pairing uses source paper ID, canonicalized material name (original alias
table preserved), and common numerical power (W), speed (mm/s) and layer
thickness (µm). Both layers may be absent; layer is accepted missing only
where both sides lack it. Power and velocity are required numeric on both
sides. Numerical closeness uses `math.isclose` with relative and absolute
tolerance 1e-5. Scored properties and row order are excluded from pairing.
Only mutual unique candidates within the entire supplied-paper subset are
used: the full eligible candidate graph is constructed and an edge is accepted
only when it has degree one on both sides. All candidates, ties, ambiguous
rows, duplicates, cross-document candidates and source-supported explanations
are exported. This conservative automatic rule can miss valid manual matches,
including separately identifiable samples with identical process keys.
Conditions without experimental measurements may still match on process
variables. A shared process key alone cannot establish that two descriptions
report the same experiment.

Historical reconstructed row numbers are model-specific and are discarded for
current matches. The published 100 original GPT-5.2 reference IDs are frozen
in mapping order using the Table 2 helper's header-based index convention
(1-based file lines, header = 1; `meltpoolnet_lib.mapping_header_based`).
Reference populations: the original regression CSV holds 1,796 data records
read by column name with the archived evaluator's whitespace trimming; the
manuscript cohort is 789 records including six for the absent papers 29 and
40; coverage is reported for both the 789 benchmark records and the 783
supplied-paper records.

Three scored views per arm: (1) the matched part of the frozen 100; (2) up to
100 rows randomly drawn from independently sorted unique matches, resetting
`random.Random(20261202)` for each independently seeded draw; (3) an
all-match coverage and score view. Shortfalls from 100 are reported with exact
eligible frames and ordered draws.

## Table 2 comparator

For the five Table 2 fields reproduce the original comparator through
`meltpoolnet_lib.py` (anchor hash `c4f7a3f41215abf247fcbd923768cb6cd19653177ba300f486e292c5bec79c7e`)
with the historical same-unit convention. Absolute tolerance is 0.01 µm for
beam D, Hatch spacing and depth of meltpool; relative tolerance is 1%
(`match_rel(0.01)`, including the helper's near-zero both-sides rule) for
E (J/mm) and d/w. A wrong populated pair is one FP. A prediction with no
corresponding reference value is FP; a missing prediction with a present
reference value is FN; both-empty cells are excluded. P = TP/(TP+FP),
R = TP/(TP+FN), F1 = 2PR/(P+R); scores are percentages; empty denominators
are blank. Paired melting-temperature MAE is in kelvin over pairs where both
sides report a value, with n and per-arm available numeric pairs reported;
common-numeric memberships and counts are published for melting temperature.
MAE comparisons use identical numeric pairs. Additional numeric-field
diagnostics and the original exploratory tolerances (0.01 absolute in the
column unit) are reported with explicit status and denominator.

Missing predictions have unknown extraction modality. Modality-specific FN
counts therefore cannot measure recall of all source content in that modality.
Global constants are attributed to the cited extraction modality where
available. Report reference equality separately from source support.

## Duplicates, audits and pilot

Exact-duplicate excess counts repeated same-paper rows after excluding
source-document identifiers, title and DOI. The signature retains sample
identity and extracted values; this historical signature misses the same
experiment described differently, and two indistinguishable unlabelled
replicates may collide; report it with sample identity. Candidate overlap
ledgers are published for both article/supplement pairs (papers 12 and 19);
reportable same-paper power/speed overlaps are distinguished from exact
duplicates.

An independent source audit samples up to 30 output rows and then up to 60
populated numeric cells from the same stream, using the historical ordering of
output rows and populated standard numeric cells, `random.Random(20261202)`
reset independently per arm, without replacement. One fresh independent
reviewer per arm checks source support for experimental identity, claims,
citations, source pixels, units, precision and derivation operands, recording
supported, contradicted, unsupported and indeterminate verdicts plus
independent citation-support and fabrication flags with exact locators.
Reference disagreements, unsupported claims and affirmative evidence of
fabrication are distinguished. Intervals preserve the historical methods:
two-sided 95% Wilson score intervals (no finite-population correction) for
standalone, and equal-tailed finite-population hypergeometric inversion
(2.5% per tail) for multi-agent MDA and SciEx. Sampled counts, denominators
and 95% intervals are reported for all verdicts, unsupported-only rows,
unsupported-or-contradicted rows, fabricated numeric cells and
provenance-linked precision. Draws, verdict joins and intervals are
independently replayed.

Paper 12 is a controlled article-plus-supplement pilot: three independent
joint full-context multimodal trials and one joint Markdown-only trial on
`12/file12` and `12/supp12`, all five configurations scored on the same 14
paper-12 reference rows. The text-only trial keeps the exact two Markdown
texts with written captions and tables and withholds all image inputs and
parser metadata; zero actual image returns must be verified. Fresh histories
and identical generation settings across trials; a trial's seed is recorded
only when exposed. Report emitted and uniquely matched rows, per-field Table
2 counts and metrics, paired temperature errors with numeric counts, modality
and provenance results, same-reference and common-numeric comparisons, and
overlap or tied cases. Report the mean and sample SD of each comparable
observed statistic across the three multimodal repeats with explicit available
sample counts, and unavailable values for empty denominators or too few
repeats. The pilot addresses one paper and its supplement; it is not an
estimate for the entire corpus. Seed 20261202 is reserved for evaluation and
audit sampling only.

## Three-way comparison and Qwen4 runtime amendments

The three arms (standalone MDA, multi-agent MDA, paper-based SciEx
reconstruction) are compared on shared frozen IDs and separately sampled
shared corpus IDs. Historical Astra comparisons remain descriptive and use
that run's own mappings and receipts. The Qwen4 run uses the frozen active
profile (`analysis_protocols/qwen4/EFFECTIVE_PROFILE.md`): self-hosted vLLM
serving of Qwen/Qwen4-35B-A3B (official FP8 derivative), high thinking
preserved, 1,048,576-token deployment context, 32,000-token output cap. The
inference interface does not expose a per-request generation seed; sampling
seeds in evaluation are unrelated to generation. Self-hosted deployment has
no applicable API price: cost reporting uses measured time, token usage and
local resource measurements, with API-equivalent price marked unavailable.
Per-request cache-token splits exposed by this deployment are recorded as
available; remote memory and unexposed categories are recorded as
unavailable.
