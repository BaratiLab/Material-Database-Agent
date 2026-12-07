"""OFET application of the paired-MAE methodology. All joins use named columns."""
import collections
import itertools
import math
import random
import re
import statistics
import unicodedata
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from common import ROOT, FIELDS, NUMERIC, csv_rows, read, save, write_csv
from aggregate import mod, canonical
from match import run as make_mapping
RESULT=ROOT/'results'
ARMS=['single','multi','sciex']
REF={(int(r['reference_csv_record']),r['field']):r for r in csv_rows(ROOT/'setup/reference_analysis/reference_cells.csv')}
FROZEN=[int(r['reference_csv_record']) for r in csv_rows(ROOT/'setup/frozen_reference_100.csv')]
RULES=read(ROOT/'protocol/reference_conventions.json')
UNITS={'RTMob':'cm²/(V·s)','Mn':'kg/mol','RR':'percentage points','InitConc':'mg/mL'}
ANALYSES=('point','bound_inclusive','measured')

def numeric(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)

def scalar(f,mode):
    if not f:return None
    q=f.get('qualifier')
    if q=='point' and numeric(f.get('value')):
        if mode=='measured' and (f.get('status') not in ('measured','reported','digitized') or f.get('conflict') or f.get('conflicted') or f.get('unresolved')):return None
        return f['value']
    if mode=='bound_inclusive' and q in ('lower','upper','range'):
        for v in [f.get('first_boundary'),f.get('lower'),f.get('upper')]:
            if numeric(v):return v
    return None

def pair(f,ref,mode):
    x=scalar(f,mode)
    if x is None or ref['kind'] not in (('point','bound') if mode=='bound_inclusive' else ('point',)):return None
    if mode=='measured' and ref['measured_uncensored_eligible']!='1':return None
    return x,float(ref['numeric_normalized'])

def label(x):
    return re.sub(r'\s+',' ',unicodedata.normalize('NFKC',str(x)).strip().casefold().replace('‐','-').replace('–','-'))
def category(k,x):
    norm=label(x)
    if k=='Depo':norm=norm.replace('-',' ')
    table={'RR':'rr_text_aliases','Solv1':'solvent_aliases_canonical_to_labels','Depo':'deposition_aliases_canonical_to_labels'}[k]
    for key,labels in RULES[table].items():
        if norm in {label(z) for z in [key,*labels]}:return key
    return norm
def diag(k,f,r):
    present=r['kind']!='missing'
    if not f:return 'FN' if present else 'excluded'
    if not present:return 'FP'
    if r['kind'] in ('text','category'):
        return 'TP' if f.get('value') is not None and category(k,f['value'])==category(k,r['diagnostic_reference']) else 'FP'
    sign={'upper':'<=' if f.get('upper_inclusive') else '<','lower':'>=' if f.get('lower_inclusive') else '>'}.get(f.get('qualifier'),'')
    if sign!=r['bound_direction'] or f.get('qualifier') not in ('point','upper','lower'):return 'FP'
    x=scalar(f,'bound_inclusive')
    if x is None:return 'FP'
    q=Decimal(r['quantum']); y=Decimal(r['diagnostic_reference'])
    return 'TP' if Decimal(str(x)).quantize(q,rounding=ROUND_HALF_UP)==y.quantize(q,rounding=ROUND_HALF_UP) else 'FP'

def sample(ids):
    return random.Random(20261202).sample(sorted(ids),min(100,len(ids)))

def frames(ids,shared=False):
    ids=set(ids)
    prefix='shared_' if shared else ''
    return {prefix+'frozen':[v for v in FROZEN if v in ids],prefix+'sample':sample(ids),prefix+'all':sorted(ids)}

def summary_metric(rows):
    c=collections.Counter(r['code'] for r in rows);t,p,n=c['TP'],c['FP'],c['FN']
    errors=[x['point_error'] for x in rows if x['point_error'] is not None]
    return dict(TP=t,FP=p,FN=n,both_empty=c['excluded'],frame_n=len(rows),precision=t/(t+p) if t+p else None,recall=t/(t+n) if t+n else None,
        F1=2*t/(2*t+p+n) if 2*t+p+n else None,numeric_n=len(errors),MAE=statistics.fmean(errors) if errors else None)

def score_table(dest,arms,data,cohorts,shared):
    scores=[]
    for cohort,ids in cohorts.items():
        for k,analysis in itertools.product(NUMERIC,ANALYSES):
            available={a:{i:pair(data[a][i]['fields'][k],REF[i,k],analysis) for i in ids} for a in arms}
            common=[i for i in ids if all(available[a][i] is not None for a in arms)]
            for a in arms:
                for case in (('available','complete') if shared else ('available',)):
                    valid=common if case=='complete' else [i for i,v in available[a].items() if v is not None]
                    errors=[abs(available[a][i][0]-available[a][i][1]) for i in valid]
                    scores.append(dict(arm=a,cohort=cohort,field=k,unit=UNITS[k],analysis=analysis,case=case,matched_n=len(ids),
                        ids=valid,n=len(valid),mae=statistics.fmean(errors) if errors else None,errors=errors))
    save(dest/'cohorts.json',cohorts);save(dest/'scores.json',scores)

def scatter(dest,data,name):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    for k in NUMERIC:
        points=[p for i,r in data.items() if (p:=pair(r['fields'][k],REF[i,k],'point'))]
        views=['linear','log'] if k=='RTMob' else ['linear']
        for view in views:
            eligible=[(y,x) for x,y in points if view=='linear' or x>0 and y>0]
            fig,ax=plt.subplots(figsize=(5.2,4.6),layout='constrained')
            if eligible:
                x,y=zip(*eligible);ax.scatter(x,y,s=24,alpha=.72,color='#006c80')
                lo=min(min(x),min(y));hi=max(max(x),max(y))
                if lo==hi:lo,hi=(lo*.9,hi*1.1) if lo>0 else (-1,1)
                ax.plot([lo,hi],[lo,hi],color='gray',lw=1,ls='--')
            if view=='log':ax.set(xscale='log',yscale='log')
            ax.set_xlabel(f'Compiled {k} ({UNITS[k]})');ax.set_ylabel(f'Extracted {k} ({UNITS[k]})')
            ax.set_title(f'{name} · {k} · n = {len(eligible)}')
            if not eligible:ax.text(.5,.5,'No paired numeric values',transform=ax.transAxes,ha='center')
            d=dest/'scatter';d.mkdir(exist_ok=True)
            fig.savefig(d/f'{k}_{view}.png',dpi=160);plt.close(fig)
            if view=='log':
                save(d/'mobility_log_frame.json',dict(point_pairs=len(points),plotted=len(eligible),zero_pairs=sum(x==0 or y==0 for x,y in points),
                    negative_pairs=sum(x<0 or y<0 for x,y in points),matched_rows=len(data),outside_point_frame=len(data)-len(points),
                    bounded_or_ranged=sum((r['fields'][k] or {}).get('qualifier') in ('upper','lower','range') or REF[i,k]['kind']=='bound' for i,r in data.items())))

def arm(name):
    dest=RESULT/name;pairs=make_mapping(dest)
    byline={r['csv_line']:r for r in read(dest/'scoring.json')}
    data={p['reference_line']:byline[p['csv_line']] for p in pairs}
    cohorts=frames(data);score_table(dest,[name],{name:data},cohorts,False)
    cells=[]
    for i,r in data.items():
        for k,f in r['fields'].items():
            ref=REF[i,k];p=pair(f,ref,'point') if k in NUMERIC else None
            cells.append(dict(reference_line=i,csv_line=r['csv_line'],row_id=r['row_id'],paper_id=r['paper_id'],field=k,
                predicted=f,reference=ref['csv_raw'],reference_status=ref['status'],reference_normalized=ref['numeric_normalized'] or ref['diagnostic_reference'],
                code=diag(k,f,ref),modality=mod(f) if f else 'unknown',point_error=abs(p[0]-p[1]) if p else None))
    save(dest/'cell_errors.json',cells)
    metrics=[]
    for k in FIELDS:
        subsets=[r for r in cells if r['field']==k]
        for m in ['all','text','table','line plot','scatter plot','bar chart','micrograph','other image','derived','mixed','unknown']:
            metrics.append(dict(field=k,modality=m,**summary_metric(subsets if m=='all' else [r for r in subsets if r['modality']==m])))
    save(dest/'field_metrics.json',metrics)
    dis=read(dest/'mapping_dispositions.json');pops={k:dict(collections.Counter(x['status'] for x in v)) for k,v in dis.items()}
    exact_rows={int(z['reference_csv_record']) for z in csv_rows(ROOT/'setup/reference_analysis/reference_rows.csv') if z['publication_decision'].lower().startswith('exact')}
    if name.startswith('pilot/'):
        exact_rows &= {i for i,k in REF if REF[i,k]['paper_id']=='P02'}
    total=len(dis['reference'])
    save(dest/'coverage.json',dict(**pops,unique=len(data),kinds=dict(collections.Counter(p['kind'] for p in pairs)),full_reference=total,
        full_coverage=len(data)/total,verified_represented=total,verified_coverage=len(data)/total,exact_doi_represented=len(exact_rows),
        exact_doi_matched=len(set(data)&exact_rows),frozen_matched=len(cohorts['frozen']),frozen_shortfall=100-len(cohorts['frozen']),
        corpus_sample_shortfall=100-len(cohorts['sample'])))
    scatter(dest,data,name)
    return data

def main():
    assert (RESULT/'predictions_frozen.json').is_file()
    data={n:arm(n) for n in ARMS}
    for name,arms in [('direct_pair',ARMS[:2]),('three_way',ARMS)]:
        dest=RESULT/name;common=set.intersection(*(set(data[a]) for a in arms))
        fr=frames(common,True);score_table(dest,arms,data,fr,True)
        save(dest/'coverage.json',dict(shared_eligible=len(common),shared_frozen=len(fr['shared_frozen']),frozen_shortfall=100-len(fr['shared_frozen']),sample_shortfall=100-len(fr['shared_sample'])))
        write_csv(dest/'reference_ids.csv',[dict(reference_line=i,**{a:data[a][i]['csv_line'] for a in arms}) for i in sorted(common)],['reference_line',*arms])
    for n in ('multimodal1','multimodal2','multimodal3','markdown'):arm('pilot/'+n)

if __name__=='__main__':main()

