# MeltpoolNet paper-based SciEx reconstruction — Qwen4 reproduction

Run a MeltpoolNet adaptation of the published SciEx framework (Li et al.,
arXiv:2512.10004v2) exactly as reconstructed in the completed Astra study:
retrieval–extraction–verification (REV) over document-local semantic indexes,
with evaluator-side grounding and deterministic aggregation. Operate as a
single fresh Qwen4 session (Qwen/Qwen4-35B-A3B, high thinking preserved). No
subagents, no delegation, no external model calls, no network tools, no
retrieval of anything outside this job directory. The host discovery stage
verified the author release separately; its data, and any historical queries,
embeddings, visual annotations, source-specific readings or predictions, are
NOT part of your inputs and must not be sought.

Work only inside this job directory (`/work`). Your inputs:
- `/work/inputs/` — the 39 source documents (read-only): 39 Marker Markdown
  files, 39 parser metadata JSONs (curator metadata only; identity decisions
  come from the text), 442 publisher JPEGs.
- `/work/SCHEMA.md` — the frozen original-variable SI schema.
- `/work/UNITS.md` — the frozen unit table.
- `/work/retrieve.py` — the verified generic retrieval mechanics (immutable;
  do not edit; verify its hash in your manifest). Run it with
  `/opt/sciex/bin/python` (pinned Linux Python 3.10 runtime: onnxruntime
  1.23.2, tokenizers 0.23.3; encoder sentence-transformers/all-MiniLM-L6-v2
  at revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41, assets in
  `/work/method/encoder/` with pinned SHA-256 verified by the build step).
- No reference labels, other model predictions or external lookup exist here.

Process ALL 39 independent documents to completion. Use disk checkpoints;
continue across context compaction; never restart the history. You may
generate scripts for table parsing and calibration and reuse templates.

## Stage 1 — visual preprocessing

For each document inspect the supplied image pixels (open the original JPEGs
as actual image inputs; you may crop/zoom with python3/PIL into `/work/work/`
for detail, preserving the link between each actual view and the indexed
original bytes). Classify each image scientific vs decorative and write
`/work/work/visuals.jsonl` with one JSON object per input image: `doc`
(e.g. `1/file1`), `filename`, `scientific` (boolean), `caption` (source caption
text when available), `caption_line` (the original 1-based Markdown line or
null), `axes`, `legend`,
`data_points` (list of readable points/series with calibrated values,
scale/multiplier factors, uncertainty where legible, or empty). Capture
figure context, captions, axes, scale factors, legends, named series and
readable values. Never invent illegible values. Work in document batches and
append your observations. Once all 442 JPEGs are classified, run
`/opt/sciex/bin/python /work/retrieve.py catalog` to freeze the original
filename and source-caption links for the evaluator.

## Stage 2 — indexing

Index finished batches: `/opt/sciex/bin/python /work/retrieve.py build [DOC]`.
The index uses Markdown-block segmentation with overlapping 135-word text
windows and header-preserving six-line table windows; chunk IDs record the
starting source line and passage number; scientific figure objects link to
original filenames. Record actual runtime versions and platform
(`/opt/sciex/bin/python /work/retrieve.py versions`) in your manifest.

## Stage 3 — REV rounds (3 per document, top 5 each round)

For each document run exactly three ordered rounds:

1. Round 1: retrieve high-value process/measurement evidence
   (`/opt/sciex/bin/python /work/retrieve.py query DOC 'targeted query' --round 1`
   returns exactly the top five hits, logs the query, vector index hash,
   ranking and scores to `/work/work/retrieval.jsonl`, and prints the hits).
2. Extract tentative numeric records from the retrieved evidence into a draft
   `/work/work/rev/DOC/round1.json` (the five hit objects, exactly) and a
   draft prediction `/work/predictions/DOC/inference.txt` (strict JSON per
   SCHEMA.md).
3. Rounds 2 and 3: generate the next query from the PRECEDING COMMITTED
   DRAFT's actual missing fields and conflicts. Pass `--round 2` or `--round 3`
   to the same query command. The recorder saves the exact preceding draft,
   binary query vector, index digest and returned hit bytes before revision. Save
   the hits to `/work/work/rev/DOC/round2.json` and `round3.json`; verify and
   revise the committed draft. Each round's five hits must be written
   verbatim to the round file before the draft is revised.

Do not read whole source articles to bypass retrieval; source text is
permitted at preprocessing to link captions, and at verification to inspect
the specific retrieved evidence and cited images. Targets include both
process conditions and experimentally supported geometry. Keep image-derived
extraction wherever legible; do not substitute predictions, material defaults
or inferred combinations for reported conditions.

Every numeric claim in a committed draft must have an evidence entry with
`path` (JSON Pointer), `modality` (text, table, line_plot, scatter_plot,
bar_chart, micrograph, other_image, derived, mixed, unknown), `source`
(original basename), `locator`, `support` (value, unit, conversion or
operands), and — for retrieved support — the `chunk_id` of the retrieved
segment. Derived claims must carry typed operands: a `support` object with
`formula` and `operands` (list of JSON Pointers to evidenced operand paths)
or directly retrieved evidence. Each admitted numeric claim must be verifiable
against actual retrieved support, an explicitly linked figure, or a
derivation with evidenced operands. Handle document-level shared values and
experiment-level overrides. Normalize equivalent material designations; keep
conflicts and replicates distinguishable. Record per-document verification,
missingness and provenance in `/work/work/`.

## Stage 4 — completion

Write `/work/manifest.json`: counts and SHA-256 of all 39 outputs; per
document the three round files, query list and retrieval event count;
`retrieve.py` hash; runtime versions and platform; encoder asset hashes;
image-inspection ledger (originals opened, crops made and their link to the
indexed asset, or "not inspected" with reason); dangling image references
encountered (151 known across 30 documents); dispositions; parser-metadata
disagreements; validation results. Validate every output (strict JSON, finite
values, SI field keys, pointer resolvability, all 39 documents). Keep the
extracted corpus blind. This is a paper-based reconstruction; restrict claims
to executed stages. Stop only once all documents have been processed.
Finish with a one-paragraph summary of rounds executed (must total 117),
documents completed, and limitations.
