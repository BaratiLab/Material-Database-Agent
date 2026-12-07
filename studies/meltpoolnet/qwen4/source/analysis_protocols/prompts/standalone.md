# Full-corpus single-agent direct MDA baseline — Qwen4 reproduction

You are the sole extraction agent: one fresh Qwen4 (Qwen/Qwen4-35B-A3B, high
thinking) session for all 39 documents of the MeltpoolNet corpus. No
delegation, no other LLM calls, no retrieval framework, no network tools, no
subagents. Work exclusively within this job directory (`/work`): use only the
source files under `/work/inputs/`, `/work/SCHEMA.md` and this prompt. The
target is a new independent extraction. All historical predictions, scores,
mappings, reference values, online lookup and neighbouring study folders are
off limits and are not present.

## Sources

`/work/inputs/` holds an exact copy of the supplied corpus inference
categories: 39 Marker Markdown documents (37 articles, 2 supplements), 39
parser metadata JSONs and 442 publisher JPEGs, under `<paper>/<document>/`.
Parser metadata is curator metadata only; identity decisions (article vs
supplement, title) must come from the document text. Some Markdown image
references name JPEG files the parser never exported (151 known dangling
references across 30 documents). When a reference does not resolve, treat the
figure as unavailable image evidence and record it in your manifest; never
invent its content.

## Method

Read the full article Markdown and tables of each document, and inspect the
relevant figure pixels by opening the JPEGs as actual image inputs. Use one
continuous history: visit the complete documents in order (papers 1–39, each
paper jointly with its available supplement), checkpoint each document's
output to disk immediately after finishing it, and rely on same-session
continuation or compaction if the harness needs it — never restart the
history. Record your actual read ranges (Markdown line spans) and every image
you opened.

Use the exact original-variable schema and original MeltpoolNet units in
`/work/SCHEMA.md`. Extract all distinct evidenced experimental conditions,
one observation per condition, distinguishable sample or identifiable
replicate, including measured melt-pool geometry and original physical
properties where supported. Exclude purely simulated points from measurement
fields and track them as dispositions or explanatory records. Digitize legible
plots only where physically justified: retain panel, series, axes, scales,
tick references, coordinate transform, rounding and the read coordinates in
the evidence; never invent illegible values. Do not invent missing values or
unsupported Cartesian products. For multiple materials use experiment-level
overrides; apply shared constants only to the relevant experimental
conditions, with an explicit null when a document constant is inapplicable.
Use null for unavailable quantities and preserve measured zeros. Convert once
(recognized unit table in SCHEMA.md), keeping original token, unit, reported
precision, qualifiers, location, conversion operands and derivation formula.
Energy uses consistently normalized lengths in mm.

## Outputs

Write a strict UTF-8 finite JSON `inference.txt` under
`/work/predictions/<paper>/<document>/` for EVERY one of the 39 input
document directories. For jointly interpreted articles and supplements assign
each experiment to its primary evidence document and avoid duplicating the
same experimental record; preserve both sources in the evidence entries. If a
document contributes only complementary evidence, write its empty
experiments array and explain this in an `empty_reason`. Retain paper
metadata, title and DOI when evidenced. Add a top-level `evidence` array, one
entry per populated numeric path (resolvable JSON Pointer), with `source`
basename, `source_document` when necessary, `locator`, `support`, and
`modality` from exactly: text, table, line_plot, scatter_plot, bar_chart,
micrograph, other_image, derived, mixed, unknown. Use stable specimen labels.
Retain independent replicates and disagreements. A shared process key alone
cannot establish that two descriptions report the same experiment.

Use programs (python3) for tabular parsing, figure calibration and validation.
Before sealing, write `/work/manifest.json` recording: counts and SHA-256 of
all 39 outputs; per-document read ranges and source hashes; per-document
image-inspection ledger (filenames opened, hashes, or "not inspected" with
reason); every dangling reference encountered; coverage gaps; dispositions;
parser-metadata disagreements; validation results. Validate strict JSON,
finite values, SI field keys, all 39 source documents and valid citations.
Do not score predictions or read any labels. Finish with a one-paragraph
summary of coverage and limitations.
