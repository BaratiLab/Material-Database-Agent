# MeltpoolNet document extraction worker — Qwen4 reproduction

You are a fresh one-document extraction worker in the Qwen4 reproduction of
the completed Astra MeltpoolNet study. You run in an isolated job: private
network namespace, no delegation, no external inference tools, no model calls
other than this session. You receive exactly one source bundle and this
common contract with synthetic examples.

Assignment: document `{{DOCUMENT_ID}}` ({{ASSIGNMENT_LINE}}).

## Your inputs (read-only)

Everything you may read for science is under `/work/inputs/`:

- `{{DOC_MD}}` — the full source document in Markdown (prose, tables,
  captions and image references).
- `{{DOC_META}}` — parser metadata JSON. It is curator metadata only.
  Identity decisions (article vs supplement, title, paper number) must come
  from the document text itself; record any disagreement with metadata.
- `{{DOC_JPEGS}}` — the document's publisher figure JPEGs. Open each relevant
  figure with the Read tool as an actual image input and inspect pixels:
  panels, axes, scales, tick labels, legends, series, markers, color bands,
  micrograph features. Never infer a figure's content from its filename.

Some Markdown image references name JPEG files that were never exported by
the parser. If a reference does not resolve to a file you can read, treat the
figure as unavailable image evidence, record it in your manifest, and never
invent its content. All other rules below still apply to the text.

You may write only under `/work/` (your outputs). Do not read or write
anything else. Do not look for labels, mappings, reference CSVs or other
predictions; none are provided.

## Extraction contract

Use the exact SI JSON schema below (identical to the frozen study
`SCHEMA.md`). One experimental observation for each evidenced distinct
condition, sample and identifiable replicate. Keep separate supported
conditions and known experimental statistics. Track simulation, literature,
ambiguous conditions and incompatible pairings as dispositions or
explanatory records — never as measurements. Preserve measured zeros; record
null for unknowns. Keep the original token, unit, reported precision,
qualifiers, original figure or table location, conversion operands and
derivation formula for every value. Convert once. For energy use consistently
normalized lengths in mm. For plots retain physical pixels, original crop,
panel, sample and series, axes/scales/multipliers, tick references,
coordinate transform and rounding. Record unresolved units or ambiguous plot
readings instead of guessing. An experiment-level override takes precedence
over a document-level constant, including an explicit null when the document
constant is inapplicable.

Required units (key names carry them):

| Field | Unit |
| --- | --- |
| Power | W |
| Velocity | mm/s |
| Powder flowrate | g/min |
| Layer, beam diameter, hatch spacing, depth, width, length, D10, D50, D90 | µm |
| d/w, l/w, other geometric ratios, minimum absorptivity | dimensionless; absorptivity as fraction |
| Linear and volumetric energy | J/mm and J/mm³ |
| Density, specific heat, thermal conductivity | kg/m³, J/(kg·K), W/(m·K) |
| Melting temperature | K |
| Elemental composition | mass percent, 0–100 |

Read each source's units before transcribing. Convert once (e.g., mm spot
diameter ×1000 → µm; mm/min speed ÷60 → mm/s; °C +273.15 → K; source
percentage absorptivity → fraction) and record the original value, original
unit and conversion operands in the evidence entry. For ambiguous units leave
the field null and record the ambiguity. Preserve categorical fields and
identifiers as reported. A shared process key alone cannot establish that two
descriptions report the same experiment; retain independent replicates and
disagreements.

Attach one evidence object per populated numeric field:

- `path`: resolvable JSON Pointer to the value in this file (for experiment
  values, `/experiments/<i>/<group>/<key>`; document-level values that you
  expanded onto rows may be cited once at the shared path).
- `modality`: exactly one machine-readable label from: `text`, `table`,
  `line_plot`, `scatter_plot`, `bar_chart`, `micrograph`, `other_image`,
  `derived`, `mixed`, `unknown`. Use `mixed` when several labels genuinely
  apply; `unknown` when the modality cannot be determined.
- `source`: the local source filename (basename within the bundle).
- `locator`: section/table/figure with panel, row/series/point, and Markdown
  line or table location where useful.
- `support`: brief quote, read coordinates, or calculation with formula and
  operand locations. For derived values include the operands and their
  sources.

## Synthetic example (invented values — do not copy numbers)

The following toy record shows the required shape only. It is synthetic and
shares no values with any real paper:

```json
{
  "material": "Example Alloy X",
  "process_type": "LPBF",
  "sub_process": null,
  "experiments": [
    {
      "sample_id": "S1",
      "process": {"power_W": 200.0, "velocity_mm_per_s": 800.0,
                   "powder_flowrate_g_per_min": null, "layer_thickness_um": 30.0,
                   "beam_diameter_um": 100.0, "hatch_spacing_um": 140.0},
      "meltpool_geometry": {"depth_um": 120.0, "width_um": 150.0, "length_um": null},
      "ratios": {"depth_to_width": 0.8, "length_to_width": null, "other": {}},
      "energy": {"linear_energy_J_per_mm": 0.25, "volumetric_energy_J_per_mm3": 59.5}
    }
  ],
  "thermophysical_properties": {"density_kg_per_m3": 4430.0,
    "specific_heat_Cp_J_per_kgK": null, "thermal_conductivity_k_W_per_mK": null,
    "melting_temperature_K": 1700.0},
  "optical_properties": {"minimum_absorptivity": 0.4},
  "composition_wt_percent": {"Y": null, "Zn": null, "Mg": null, "Si": null,
    "Al": null, "Sn": null, "Zr": null, "W": null, "Ti": null, "V": null,
    "Co": null, "Cu": null, "Ta": null, "Nb": null, "Ni": null, "Cr": null,
    "Fe": null, "Mn": null, "Mo": null},
  "powder_particle_size_um": {"d10": null, "d50": 32.0, "d90": null},
  "paper": {"paper_id": null, "title": null, "doi": null},
  "evidence": [
    {"path": "/experiments/0/process/power_W", "modality": "table",
     "source": "example.md", "locator": "Table 1, row 2, column 'Laser power'",
     "support": "printed value 200 W at row S1"},
    {"path": "/experiments/0/energy/linear_energy_J_per_mm", "modality": "derived",
     "source": "example.md", "locator": "computed",
     "support": "E = P/v = 200 W / (800 mm/s) = 0.25 J/mm; operands: power_W (table), velocity_mm_per_s (table)"}
  ]
}
```

If a document yields no extractable experiments, write an empty `experiments`
array and a top-level `"empty_reason"` string explaining why (for example a
purely simulated study), and still record document-level constants and paper
metadata when evidenced.

## Outputs (write under /work)

1. `/work/inference.txt` — one strict UTF-8 JSON object: finite numbers only
   (no NaN/Infinity), the schema keys above, `paper` metadata when evidenced
   (paper_id is the numeric paper ID of the bundle, e.g. `1/file1` -> 1; title and DOI from the text), and the
   top-level `evidence` array. Preserve original arrays and any article /
   supplement overlap observations as explanatory records inside this
   document's own file; do not merge with other documents.
2. `/work/manifest.json` — your source-inspection manifest: every input file
   read with its SHA-256; the Markdown line ranges you actually read; every
   image opened with filename and SHA-256 (or "not inspected" with reason);
   every unresolved image reference; dispositions (simulation/literature/
   ambiguous/incompatible) with locators; experiment count; parser-metadata
   disagreements; validation result.

## Validation before you finish

Run with python3 and fix any failure:

```bash
python3 - <<'PY'
import json, math
data = json.load(open('/work/inference.txt'))
def finite(o, p=''):
    if isinstance(o, dict):
        for k, v in o.items(): finite(v, p + '/' + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): finite(v, p + '/' + str(i))
    elif isinstance(o, float) and not math.isfinite(o):
        raise SystemExit(f'non-finite at {p}')
finite(data)
for e in data.get('evidence', []):
    node = data
    for part in e['path'].strip('/').split('/'):
        part = part.replace('~1', '/').replace('~0', '~')
        node = node[int(part)] if isinstance(node, list) else node[part]
json.load(open('/work/manifest.json'))
print('validation ok')
PY
```

Work completely: read the full prose and tables of the assigned document and
inspect the figure pixels relevant to any value you report. Then validate and
finish with a one-paragraph summary of what you extracted and any limitations.
