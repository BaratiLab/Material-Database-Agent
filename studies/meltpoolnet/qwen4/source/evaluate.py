"""Score a completed Qwen4 run using frozen cohorts and export cell-level audit data.

Adapted from the verified Astra evaluator (anchor SHA-256
dd7f3bbbfb90da01bca97e54ab68955ae9ee5ed62191c70e4c552fa5ecff31c4). Group
mappings, material aliases, pairing comparator, sampling seed and scoring
tolerances are unchanged. Amendments: explicit reference populations (1,796
total / 789 manuscript / 783 supplied), an all-match coverage and score view,
ordered-draw exports and coverage shortfalls.

Index conventions (original Table 2 helper): logical reference lines are
1-based file lines with header = 1; meltpoolnet_lib list indices are
logical_line - 1. The frozen 100 original GPT-5.2 reference IDs are taken in
mapping order via metrics.mapping_header_based. Historical reconstructed row
indices are discarded for current matches.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import re
import random
import runpy
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REF = ROOT.parent / 'Material-Database-Agent/result_reproducibility/table2_meltpoolnet'
if not (REF / 'meltpoolnet_lib.py').exists():
    # Restored-copy replay: the frozen external references are bundled inside
    # the recovery archive (reference_exports/, hashes receipted in the
    # recovery inventory) when the live read-only tree is not mounted.
    REF = ROOT / 'reference_exports'
sys.path.insert(0, str(REF))
import meltpoolnet_lib as metrics

GROUPS = {
    'process': dict(power_W='Power', velocity_mm_per_s='Velocity',
                    powder_flowrate_g_per_min='powder flowrate', layer_thickness_um='layer thickness',
                    beam_diameter_um='beam D', hatch_spacing_um='Hatch spacing'),
    'meltpool_geometry': dict(depth_um='depth of meltpool', width_um='width of melt pool',
                              length_um='length of melt pool'),
    'ratios': dict(depth_to_width='d/w', length_to_width='l/w'),
    'energy': dict(linear_energy_J_per_mm='E (J/mm)', volumetric_energy_J_per_mm3='E (J/mm3)'),
    'thermophysical_properties': dict(density_kg_per_m3='density', specific_heat_Cp_J_per_kgK='Cp',
                                     thermal_conductivity_k_W_per_mK='k', melting_temperature_K='melting T'),
    'optical_properties': dict(minimum_absorptivity='minimum absorptivity'),
    'powder_particle_size_um': dict(d10='D10', d50='D50', d90='D90'),
    'composition_wt_percent': {s: s+(' (wt.%)' if s in ('Ni','Cr','Fe','Mn','Mo') else ' (wt%)')
                               for s in 'Y Zn Mg Si Al Sn Zr W Ti V Co Cu Ta Nb Ni Cr Fe Mn Mo'.split()}
}


def save(path, records, columns=()):
    cols = dict.fromkeys(columns)
    for record in records:
        cols.update(dict.fromkeys(record))
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(cols))
        w.writeheader()
        w.writerows(records)


def evidence_pointer(entry):
    path = entry.get('path', entry.get('pointer'))
    if not isinstance(path, str) or not path.startswith('/'):
        raise ValueError('Evidence entry has no JSON Pointer')
    if 'pointer' in entry and entry['pointer'] != path:
        raise ValueError('Evidence entry contains conflicting JSON Pointers')
    return path


def read_outputs(run, out):
    results, provenance = [], []
    documents = sorted(p.parent.relative_to(ROOT/'meltpoolnet_dataset')
                       for p in (ROOT/'meltpoolnet_dataset').glob('*/*/*.md'))
    for doc in documents:
        data = json.loads((run/doc/'inference.txt').read_text())
        evidence = defaultdict(list)
        for e in data.get('evidence', []):
            path = evidence_pointer(e)
            evidence[path].append({**e, 'path':path})
        for i, exp in enumerate(data['experiments']):
            key = f'{doc}/{i}'
            row = {'row_id': key, 'paper ID': doc.parts[0], 'document': str(doc),
                   'paper': data['paper'].get('title'), 'Dois': data['paper'].get('doi'),
                   'sample_id': exp.get('sample_id')}
            for name, col in [('material','Material'),('process_type','Process'),('sub_process','Sub-process')]:
                row[col] = exp.get(name,data.get(name))
            for group, fields in GROUPS.items():
                common = data.get(group) or {}
                local = exp.get(group) or {}
                for k, col in fields.items():
                    val = local.get(k, common.get(k))
                    row[col] = val
                    if metrics.parse_float(val) is None:
                        continue
                    ptr = (f'/experiments/{i}' if k in local else '') + f'/{group}/{k}'
                    matches = evidence[ptr]
                    modalities = sorted({str(m.get('modality','unknown')) for m in matches})
                    provenance.append(dict(row_id=key,field=col,value=val,path=ptr,
                                           modality='+'.join(modalities) or 'unknown',
                                           citations=json.dumps(matches,ensure_ascii=False)))
            for k,v in (exp.get('ratios',{}).get('other') or {}).items():
                row['ratio: '+k]=v
            results.append(row)
    save(out/'extracted.csv',results)
    save(out/'cell_evidence.csv',provenance)
    return results, provenance


def material(value):
    s = re.sub('[^a-z0-9]', '', str(value).lower())
    for key, aliases in {
        'ti6al4v':['ti6al4v','ti64','titaniumgrade5'], 'alsi10mg':['alsi10mg'],
        'ticin718':['ticreinforced','ticinconel','ticin718','inconel71825wttic'],
        'in718':['inconel718','in718','alloy718'], 'in625':['inconel625','in625','alloy625','nickel625'],
        '316l':['316l'], '304l':['304l'], '174ph':['174ph'],
        'hastelloyx':['hastelloyx'], 'invar36':['invar36'],'k403':['k403'], 'ti45al':['ti45al'], 'al25fe':['al25fe'], 'in738lc':['in738lc','inconel738lc'],
        'tungsten':['tungsten'], '4140':['4140'], 'cu':['hcpcu','highconductivitypurecopper','purecopper']
    }.items():
        if any(a in s for a in aliases):
            return key
    return s


def candidate(a,b):
    if material(a['Material']) != material(b['Material']):
        return False
    for k in ('Power','Velocity','layer thickness'):
        x,y = map(metrics.parse_float,(a[k],b[k]))
        if k=='layer thickness' and x is None and y is None:
            continue
        if x is None or y is None or not math.isclose(x,y,rel_tol=1e-5,abs_tol=1e-5):
            return False
    return True


def reference_populations():
    originals = {i: {k.strip(): v.strip() for k, v in r.items()} for i, r in enumerate(
        csv.DictReader((REF/'meltpoolnet_regression.csv').open()), 2)}
    ids = {p.name for p in (ROOT/'meltpoolnet_dataset').iterdir() if p.is_dir() and p.name.isdigit()}
    manuscript = {i for i, a in originals.items() if a['paper ID'].isdigit() and int(a['paper ID']) <= 40}
    supplied = {i for i, a in originals.items() if a['paper ID'] in ids}
    return originals, ids, manuscript, supplied


def seal_scoring_inputs(output, paths):
    entries = []
    for path in sorted(set(paths)):
        digest = hashlib.sha256()
        with path.open('rb') as source:
            for chunk in iter(lambda: source.read(1 << 20), b''):
                digest.update(chunk)
        entries.append({'path':path.relative_to(ROOT).as_posix(),
                        'size':path.stat().st_size,'sha256':digest.hexdigest()})
    destination = output/'PRE_SCORE_SEAL.json'
    stamp = datetime.now(timezone.utc)
    if destination.is_file():
        previous = json.loads(destination.read_text())
        if previous['entries'] == entries:
            return
        archive = output/f'PRE_SCORE_SEAL.previous-{stamp.strftime("%Y%m%dT%H%M%S.%fZ")}.json'
        destination.rename(archive)
    staged = destination.with_suffix('.tmp')
    staged.write_text(json.dumps({'sealed_utc':stamp.isoformat(),'entries':entries}, indent=2)+'\n')
    staged.replace(destination)


def standalone_coverage(output):
    verify_reads = runpy.run_path(str(ROOT/'analysis_protocols/qwen4/verify-standalone-reads.py'))['verify']
    report = verify_reads()
    logs = ROOT/'logs/qwen4'
    session_ids = {p.read_text().strip() for p in (logs/'standalone').glob('*/session-id')}
    requests = []
    for line in (logs/'messages-metadata.jsonl').open():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get('client_session_uuid') in session_ids and entry.get('route') == '/v1/messages':
            requests.append(entry)
    responses = [entry for entry in requests if entry.get('response_model')]
    expected_model = 'Qwen/Qwen4-35B-A3B'
    request_models_verified = bool(responses) and all(
        entry.get('model') == expected_model and entry['response_model'] == expected_model
        for entry in responses)
    delivered_images = {digest for entry in responses for digest in entry.get('inline_image_sha256', [])}
    publisher_hashes = set()
    inventory = json.loads((ROOT/'analysis_protocols/corpus-inventory.json').read_text())
    for path, entry in inventory.items():
        if path.lower().endswith(('.jpg', '.jpeg')):
            publisher_hashes.add(entry['sha256'])
    predictions = ROOT/'single_agent_session/predictions'
    missing_predictions = [doc for doc in report['documents'] if not (predictions/doc/'inference.txt').is_file()]
    missing_coverage = [doc for doc, result in report['documents'].items() if result['missing_ranges']]
    report.update(session_ids=sorted(session_ids),request_models_verified=request_models_verified,
                  distinct_inline_image_hashes=len(delivered_images),
                  exact_publisher_image_hashes=sorted(delivered_images & publisher_hashes),
                  missing_predictions=missing_predictions,missing_coverage=missing_coverage)
    report['passed'] = (len(session_ids) == 1 and request_models_verified and bool(delivered_images & publisher_hashes)
                        and not missing_predictions and not missing_coverage
                        and (ROOT/'single_agent_session/manifest.json').is_file())
    output.mkdir(parents=True, exist_ok=True)
    (output/'coverage_check.json').write_text(json.dumps(report, indent=2)+'\n')
    return report['passed']


def calculate(run):
    out = ROOT/'results'/run.name
    out.mkdir(parents=True, exist_ok=True)
    if run.name == 'single_agent' and not standalone_coverage(out):
        raise ValueError('Standalone native source coverage is incomplete. See results/single_agent/coverage_check.json.')
    mda_proof = ROOT/'logs/qwen4/mda/final-verification/native-verification.json'
    if run.name == 'mda' and (not mda_proof.is_file() or not json.loads(mda_proof.read_text())['passed']):
        raise ValueError('MDA native source coverage is incomplete.')
    rows, cells = read_outputs(run, out)
    sealed_paths = [*run.rglob('inference.txt'), *run.rglob('manifest.json'),
                    out/'extracted.csv', out/'cell_evidence.csv']
    if run.name == 'single_agent':
        sealed_paths.extend((ROOT/'single_agent_session/manifest.json', out/'coverage_check.json'))
    elif run.name == 'sciex_reconstructed':
        raw = ROOT/'sciex_run/reconstruction/predictions'
        sealed_paths.extend(raw.rglob('inference.txt'))
        sealed_paths.extend(raw.rglob('manifest.json'))
    elif run.name == 'mda':
        sealed_paths.append(mda_proof)
        for path in run.rglob('run_receipt.json'):
            receipt = json.loads(path.read_text())
            native = ROOT/receipt['attempt']
            sealed_paths.extend((native/'inference.txt', native/'manifest.json', path))
            canonicalization = receipt.get('schema_canonicalization')
            if canonicalization:
                sealed_paths.append(ROOT/canonicalization['original'])
    seal_scoring_inputs(out, sealed_paths)
    originals, ids, manuscript, supplied = reference_populations()
    frozen = [i+1 for i, _ in metrics.mapping_header_based(REF/'gpt52/row_mapping_original_to_reconstructed.csv',
                                                          'row_meltpoolnet_regression', 'row_extracted_data_codex')]
    bypaper = defaultdict(list)
    for r in rows:
        bypaper[r['paper ID']].append(r)
    candidates = {i: [b for b in bypaper[a['paper ID']] if candidate(a, b)]
                  for i, a in originals.items() if i in supplied}
    frequency = Counter(b['row_id'] for bs in candidates.values() for b in bs)
    aligned = {i: bs[0] for i, bs in candidates.items() if len(bs) == 1 and frequency[bs[0]['row_id']] == 1}
    save(out/'mapping.csv', [dict(reference_line=i, in_frozen_100=i in frozen,
            status='matched' if i in aligned else 'ambiguous' if bs else 'unmatched',
            candidates=json.dumps([b['row_id'] for b in bs])) for i, bs in candidates.items()])
    modality = {(c['row_id'], c['field']): c['modality'] for c in cells}
    additional = random.Random(20261202).sample(sorted(aligned), min(100, len(aligned)))
    summarize(out, frozen, aligned, originals, modality, cells)
    extra_out = out/'matched_100'
    extra_out.mkdir(exist_ok=True)
    save(extra_out/'sample.csv', [dict(reference_line=i, row_id=aligned[i]['row_id']) for i in additional])
    summarize(extra_out, additional, aligned, originals, modality, cells)
    all_out = out/'all_matches'
    all_out.mkdir(exist_ok=True)
    save(all_out/'sample.csv', [dict(reference_line=i, row_id=aligned[i]['row_id']) for i in sorted(aligned)])
    summarize(all_out, sorted(aligned), aligned, originals, modality, cells)
    (out/'coverage.json').write_text(json.dumps(dict(
        extracted_rows=len(rows),
        total_reference_records=len(originals),
        manuscript_reference_rows=len(manuscript),
        supplied_paper_reference_rows=len(supplied),
        absent_paper_reference_rows=len(manuscript - supplied),
        eligible_candidate_rows=len(candidates),
        uniquely_matched_rows=len(aligned),
        ambiguous_rows=sum(1 for bs in candidates.values() if len(bs) > 1),
        unmatched_rows=sum(1 for bs in candidates.values() if not bs),
        frozen_target_rows=len(frozen),
        frozen_matched_rows=len(set(frozen) & aligned.keys()),
        frozen_shortfall=len(frozen) - len(set(frozen) & aligned.keys()),
        sampled_rows=len(additional),
        sampled_shortfall=100 - len(additional),
        all_match_view_rows=len(aligned),
        melting_temperature_numeric_pairs=sum(
            1 for i in aligned
            for x, y in [(metrics.parse_float(originals[i].get('melting T')),
                          metrics.parse_float(aligned[i].get('melting T')))]
            if x is not None and y is not None),
        indent=2)))


def summarize(out, cohort, aligned, originals, modality, cells):
    entries = []
    for i in cohort:
        if i not in aligned:
            continue
        b = aligned[i]
        for field in [f for g in GROUPS.values() for f in g.values()]:
            x, y = map(metrics.parse_float, (originals[i].get(field), b.get(field)))
            if x is None and y is None:
                continue
            compare = metrics.match_rel(.01) if field in ('E (J/mm)', 'd/w') else metrics.match_abs(.01)
            label = 'FN' if y is None else 'TP' if x is not None and compare(x, y) else 'FP'
            entries.append(dict(reference_line=i, row_id=b['row_id'], field=field, reference=x,
                                extracted=y, modality=modality.get((b['row_id'], field), 'unknown'), outcome=label))
    save(out/'mapped_cells.csv', entries, ('reference_line', 'row_id', 'field', 'reference', 'extracted', 'modality', 'outcome'))
    counts = Counter((c['field'], c['modality']) for c in cells)
    save(out/'extracted_modality_counts.csv', [dict(field=f, modality=m, n=n) for (f, m), n in sorted(counts.items())])
    scores = []
    for f in [f for g in GROUPS.values() for f in g.values()]:
        field_entries = [e for e in entries if e['field'] == f]
        for m in ['all'] + sorted({e['modality'] for e in field_entries}):
            subset = [e for e in field_entries if m == 'all' or e['modality'] == m]
            n = Counter(e['outcome'] for e in subset)
            tp, fp, fn = (n[k] for k in ('TP', 'FP', 'FN'))
            def pct(num, den):
                return 100*num/den if den else None
            errors = [abs(e['reference']-e['extracted']) for e in subset if None not in (e['reference'], e['extracted'])]
            scores.append(dict(field=f, modality=m, tp=tp, fp=fp, fn=fn, precision=pct(tp, tp+fp),
                               recall=pct(tp, tp+fn), f1=pct(2*tp, 2*tp+fp+fn), paired_n=len(errors),
                               mae=sum(errors)/len(errors) if errors else None))
    save(out/'field_metrics.csv', scores)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run', type=Path)
    calculate(parser.parse_args().run.absolute())
