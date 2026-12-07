"""Generate diagnostic plots and a reproducible sample for independent source review.

Adapted from the verified Astra diagnostics.py (no anchor; historical reference
meltpoolnet_astra62_high_revision/diagnostics.py). Unchanged: modality totals
with distinct source paths, exact-duplicate excess signature, paper 12/19
overlap ledger, the 20261202 audit draw stream (rows then cells), and paired
scatter plots. Amendments: all-match cohort included in scatter export; the
Codex-harness telemetry() function is removed and replaced by
analysis_protocols/code/telemetry/collect_telemetry.py, which reads native
Claude Code session events and the serving ledger instead of Codex sqlite.
"""
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from evaluate import ROOT, save


def records(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def diagnostics(run):
    out = ROOT/'results'/run
    rows = records(out/'extracted.csv')
    cells = records(out/'cell_evidence.csv')
    # Paper constants propagated to several rows count once in the distinct-claim view.
    cell_counts = Counter()
    distinct = defaultdict(set)
    for cell in cells:
        modality = cell['modality']
        cell_counts[modality] += 1
        doc = cell['row_id'].rsplit('/', 1)[0]
        citations = json.loads(cell['citations'])
        original_paths = {(e.get('source_document', doc), e.get('raw_path', cell['path'])) for e in citations}
        for source_doc, source_path in original_paths or {(doc, cell['path'])}:
            distinct[modality].add((source_doc, source_path, cell['value']))
    save(out/'modality_totals.csv', [dict(modality=m, populated_numeric_cells=n, distinct_source_paths=len(distinct[m]))
                                     for m, n in cell_counts.most_common()])
    counts = Counter()
    for row in rows:
        # Preserve sample identifiers so separately labelled replicates are distinct.
        fingerprint = tuple((k, v.strip().casefold()) for k, v in row.items()
                          if k not in ('row_id', 'document', 'paper', 'Dois') and v)
        counts[fingerprint] += 1
    duplicated = sum(n-1 for n in counts.values())
    # Duplicate groups with sample identity: the signature retains sample_id and
    # extracted values, so separately labelled replicates stay distinct.
    groups = defaultdict(list)
    for row in rows:
        fingerprint = tuple((k, v.strip().casefold()) for k, v in row.items()
                          if k not in ('row_id', 'document', 'paper', 'Dois') and v)
        groups[fingerprint].append(dict(row_id=row['row_id'], paper=row['paper ID'],
                                        sample_id=row.get('sample_id', ''), material=row.get('Material', '')))
    dup_groups = [dict(size=len(v), members=v) for v in groups.values() if len(v) > 1]
    dup_groups.sort(key=lambda g: -g['size'])
    (out/'duplicate_groups.json').write_text(json.dumps(dup_groups, indent=1))
    (out/'duplicates.json').write_text(json.dumps(dict(
        rows=len(rows), excess_exact_duplicates=duplicated,
        percent=100*duplicated/len(rows) if rows else None,
        signature='all fields except row_id, document, paper, Dois; sample identity retained',
        duplicate_group_count=len(dup_groups),
        detail='duplicate_groups.json',
        ), indent=2))
    overlap = []
    for paper in ('12', '19'):
        by_condition = defaultdict(lambda: defaultdict(list))
        for r in rows:
            if r['paper ID'] == paper and r['Power'] and r['Velocity']:
                by_condition[(float(r['Power']), float(r['Velocity']))][r['document']].append(r['row_id'])
        for (power, speed), groups_ in by_condition.items():
            if len(groups_) > 1:
                overlap.append(dict(paper=paper, power_W=power, velocity_mm_s=speed,
                                    candidate_row_groups=json.dumps(groups_)))
    save(out/'main_supplement_overlaps.csv', overlap, ('paper', 'power_W', 'velocity_mm_s', 'candidate_row_groups'))
    rng = random.Random(20261202)
    # Two independent simple random samples, without replacement, of output rows and numeric cells.
    prompt_sample = {'frame': {'rows': len(rows), 'cells': len(cells)},
                     'row_existence': rng.sample(rows, min(30, len(rows))),
                     'numeric_value_support': rng.sample(cells, min(60, len(cells)))}
    (out/'audit_sample.json').write_text(json.dumps(prompt_sample, indent=2))
    for cohort_dir in (out, out/'matched_100', out/'all_matches'):
        if cohort_dir.exists():
            scatter(cohort_dir)


def scatter(out):
    comparable = records(out/'mapped_cells.csv')
    paired = defaultdict(list)
    for c in comparable:
        if c['reference'] and c['extracted']:
            paired[c['field']].append((float(c['reference']), float(c['extracted'])))
    if paired:
        with PdfPages(out/'paired_properties.pdf') as pdf:
            for field, values in sorted(paired.items()):
                fig, ax = plt.subplots(figsize=(5, 5), layout='constrained')
                x, y = zip(*values)
                ax.scatter(x, y, alpha=.55)
                limits = min(min(x), min(y)), max(max(x), max(y))
                ax.plot(limits, limits, '--', color='.4')
                ax.set(title=f'{field}   (n = {len(values)})', xlabel='MeltpoolNet reference',
                       ylabel='Qwen4 extraction', aspect='equal')
                pdf.savefig(fig)
                plt.close(fig)


if __name__ == '__main__':
    import sys
    diagnostics(sys.argv[1] if len(sys.argv) > 1 else 'mda')
