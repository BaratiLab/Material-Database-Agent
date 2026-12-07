"""Generate diagnostic plots and a reproducible sample for independent source review."""
import csv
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
    out=ROOT/'results'/run
    rows=records(out/'extracted.csv')
    cells=records(out/'cell_evidence.csv')
    # Paper constants propagated to several rows count once in the distinct-claim view.
    cell_counts=Counter()
    distinct=defaultdict(set)
    for cell in cells:
        modality=cell['modality']
        cell_counts[modality]+=1
        doc=cell['row_id'].rsplit('/',1)[0]
        citations=json.loads(cell['citations'])
        original_paths={(e.get('source_document',doc),e.get('raw_path',cell['path'])) for e in citations}
        for source_doc,source_path in original_paths or {(doc,cell['path'])}:
            distinct[modality].add((source_doc,source_path,cell['value']))
    save(out/'modality_totals.csv',[dict(modality=m,populated_numeric_cells=n,distinct_source_paths=len(distinct[m]))
                                   for m,n in cell_counts.most_common()])
    counts=Counter()
    for row in rows:
        # Preserve sample identifiers so separately labelled replicates are distinct.
        fingerprint=tuple((k,v.strip().casefold()) for k,v in row.items()
                          if k not in ('row_id','document','paper','Dois') and v)
        counts[fingerprint]+=1
    duplicated=sum(n-1 for n in counts.values())
    (out/'duplicates.json').write_text(json.dumps(dict(rows=len(rows),excess_exact_duplicates=duplicated,
        percent=100*duplicated/len(rows) if rows else None),indent=2))
    overlap=[]
    for paper in ('12','19'):
        by_condition=defaultdict(lambda:defaultdict(list))
        for r in rows:
            if r['paper ID']==paper and r['Power'] and r['Velocity']:
                by_condition[(float(r['Power']),float(r['Velocity']))][r['document']].append(r['row_id'])
        for (power,speed),groups in by_condition.items():
            if len(groups)>1:
                overlap.append(dict(paper=paper,power_W=power,velocity_mm_s=speed,
                                    candidate_row_groups=json.dumps(groups)))
    save(out/'main_supplement_overlaps.csv',overlap,('paper','power_W','velocity_mm_s','candidate_row_groups'))
    (out/'audit_frame_rows.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    (out/'audit_frame_cells.json').write_text(json.dumps(cells,ensure_ascii=False,indent=2))
    rng=random.Random(20261202)
    # Two independent simple random samples, without replacement, of output rows and numeric cells.
    prompt_sample={'row_existence':rng.sample(rows,min(30,len(rows))),
                   'numeric_value_support':rng.sample(cells,min(60,len(cells)))}
    (out/'audit_sample.json').write_text(json.dumps(prompt_sample,indent=2))
    for cohort_dir in (out,out/'matched_100'):
        scatter(cohort_dir)


def scatter(out):
    comparable=records(out/'mapped_cells.csv')
    paired=defaultdict(list)
    for c in comparable:
        if c['reference'] and c['extracted']:
            paired[c['field']].append((float(c['reference']),float(c['extracted'])))
    if paired:
        with PdfPages(out/'paired_properties.pdf') as pdf:
            for field, values in sorted(paired.items()):
                fig,ax=plt.subplots(figsize=(5,5),layout='constrained')
                x,y=zip(*values)
                ax.scatter(x,y,alpha=.55)
                limits=min(min(x),min(y)),max(max(x),max(y))
                ax.plot(limits,limits,'--',color='.4')
                ax.set(title=f'{field}   (n = {len(values)})',xlabel='MeltpoolNet reference',ylabel='Sol extraction',
                       aspect='equal')
                pdf.savefig(fig)
                plt.close(fig)



if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arm')
    diagnostics(parser.parse_args().arm)
