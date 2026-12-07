"""Score a completed run using a fixed cohort and export cell-level audit data."""
import argparse
import csv
import hashlib
import json
import math
import re
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REF = ROOT / 'evaluator_inputs'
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


def read_outputs(run, out):
    results, provenance = [], []
    documents = sorted(p.parent.relative_to(ROOT/'meltpoolnet_dataset')
                       for p in (ROOT/'meltpoolnet_dataset').glob('*/*/*.md'))
    for doc in documents:
        data = json.loads((run/doc/'inference.txt').read_text())
        evidence = defaultdict(list)
        for e in data.get('evidence', []):
            evidence[e['path']].append(e)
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
    save(out/'extracted.csv',results,('row_id','paper ID','document','paper','Dois','sample_id','Material','Process','Sub-process',
                                     *(v for fields in GROUPS.values() for v in fields.values())))
    save(out/'cell_evidence.csv',provenance,('row_id','field','value','path','modality','citations'))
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


def calculate(run):
    out=ROOT/'results'/run.name
    out.mkdir(parents=True,exist_ok=True)
    rows,cells=read_outputs(run,out)
    exports=('extracted.csv','cell_evidence.csv')
    (out/'pre_evaluation_exports.sha256').write_text(''.join(
        f'{hashlib.sha256((out/name).read_bytes()).hexdigest()}  {name}\n' for name in exports))
    originals={i:{k.strip():v.strip() for k,v in r.items()} for i,r in enumerate(
        csv.DictReader((REF/'meltpoolnet_regression.csv').open()),2)}
    frozen=[i+1 for i,_ in metrics.mapping_header_based(REF/'gpt52/row_mapping_original_to_reconstructed.csv',
                                                          'row_meltpoolnet_regression','row_extracted_data_codex')]
    bypaper=defaultdict(list)
    for r in rows:
        bypaper[r['paper ID']].append(r)
    ids={p.name for p in (ROOT/'meltpoolnet_dataset').iterdir() if p.is_dir() and p.name.isdigit()}
    candidates={i:[b for b in bypaper[a['paper ID']] if candidate(a,b)] for i,a in originals.items() if a['paper ID'] in ids}
    frequency=Counter(b['row_id'] for bs in candidates.values() for b in bs)
    aligned={i:bs[0] for i,bs in candidates.items() if len(bs)==1 and frequency[bs[0]['row_id']]==1}
    save(out/'mapping.csv',[dict(reference_line=i,in_frozen_100=i in frozen,
            status='matched' if i in aligned else 'ambiguous' if bs else 'unmatched',
            candidates=json.dumps([b['row_id'] for b in bs])) for i,bs in candidates.items()])
    modality={(c['row_id'],c['field']):c['modality'] for c in cells}
    additional = random.Random(20261202).sample(sorted(aligned),min(100,len(aligned)))
    save(out/'frozen_reference_ids.csv',[dict(draw_order=j,reference_line=i,
        row_id=aligned[i]['row_id'] if i in aligned else None) for j,i in enumerate(frozen,1)])
    assert len(originals)==1796 and len(candidates)==783 and len(frozen)==len(set(frozen))==100
    summarize(out, frozen, aligned, originals, modality, cells)
    extra_out=out/'matched_100'
    extra_out.mkdir(exist_ok=True)
    save(extra_out/'sample.csv',[dict(reference_line=i,row_id=aligned[i]['row_id']) for i in additional])
    summarize(extra_out, additional, aligned, originals, modality, cells)
    (out/'coverage.json').write_text(json.dumps(dict(extracted_rows=len(rows),manuscript_reference_rows=789,
        supplied_paper_reference_rows=len(candidates),uniquely_matched_rows=len(aligned),
        frozen_target_rows=len(frozen),frozen_matched_rows=len(set(frozen)&aligned.keys()),
        frozen_shortfall=len(frozen)-len(set(frozen)&aligned.keys()), matched_sample_size=len(additional),
        matched_sample_shortfall=100-len(additional)),indent=2))


def summarize(out, cohort, aligned, originals, modality, cells):
    entries=[]
    for i in cohort:
        if i not in aligned:
            continue
        b=aligned[i]
        for field in [f for g in GROUPS.values() for f in g.values()]:
            x,y=map(metrics.parse_float,(originals[i].get(field),b.get(field)))
            if x is None and y is None:
                continue
            compare=metrics.match_rel(.01) if field in ('E (J/mm)','d/w') else metrics.match_abs(.01)
            label='FN' if y is None else 'TP' if x is not None and compare(x,y) else 'FP'
            entries.append(dict(reference_line=i,row_id=b['row_id'],field=field,reference=x,
                                extracted=y,modality=modality.get((b['row_id'],field),'unknown'),outcome=label))
    save(out/'mapped_cells.csv',entries,('reference_line','row_id','field','reference','extracted','modality','outcome'))
    counts=Counter((c['field'],c['modality']) for c in cells)
    save(out/'extracted_modality_counts.csv',[dict(field=f,modality=m,n=n) for (f,m),n in sorted(counts.items())])
    scores=[]
    for f in [f for g in GROUPS.values() for f in g.values()]:
        field_entries=[e for e in entries if e['field']==f]
        for m in ['all']+sorted({e['modality'] for e in field_entries}):
            subset=[e for e in field_entries if m=='all' or e['modality']==m]
            n=Counter(e['outcome'] for e in subset)
            tp,fp,fn=(n[k] for k in ('TP','FP','FN'))
            def pct(num,den):
                return 100*num/den if den else None
            errors=[abs(e['reference']-e['extracted']) for e in subset if None not in (e['reference'],e['extracted'])]
            scores.append(dict(field=f,modality=m,tp=tp,fp=fp,fn=fn,precision=pct(tp,tp+fp),
                               recall=pct(tp,tp+fn),f1=pct(2*tp,2*tp+fp+fn),paired_n=len(errors),
                               mae=sum(errors)/len(errors) if errors else None))
    save(out/'field_metrics.csv',scores)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('run',type=Path)
    calculate(parser.parse_args().run.resolve())
