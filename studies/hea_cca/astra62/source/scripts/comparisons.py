import json,statistics,tempfile
from collections import defaultdict
from pathlib import Path
from score import *
ARMS=['single','multi','sciex']
def shared(arms):
    target=OUT/('three_way' if len(arms)==3 else 'direct_pair');target.mkdir(exist_ok=True)
    mappings={arm:{int(k):v for k,v in load(OUT/arm/'mapping.json').items()} for arm in arms}
    cc={arm:load(OUT/arm/'cell_errors.json') for arm in arms}
    ref=reference();common=set.intersection(*(set(d) for d in mappings.values()))
    ids={'shared_frozen':sorted(i for i in common if ref[i]['historical']),'shared_sample':sample(common)}
    matrix=[];roster=[]
    for cohort,lines in ids.items():
        for i in lines:roster.append(dict(cohort=cohort,ref=i,**{arm:mappings[arm][i] for arm in arms}))
        for k in PROPS:
            eligible={arm:{c['ref'] for c in cc[arm] if c['field']==k and c['ref'] in lines and c['error'] is not None} for arm in arms}
            shared_ids=sorted(set.intersection(*eligible.values()))
            for arm in arms:
                own=endpoint_table(OUT/arm,cohort,lines,mappings[arm],cc[arm])[PROPS.index(k)]
                same=endpoint_table(OUT/arm,cohort,shared_ids,mappings[arm],cc[arm])[PROPS.index(k)]
                assert same['n']==len(shared_ids)
                matrix.append(dict(cohort=cohort,cohort_n=len(lines),shortfall=100-len(lines),field=k,arm=arm,available_n=own['n'],available_MAE=own['MAE'],common_n=same['n'],common_MAE=same['MAE'],numeric_ref_lines=string(shared_ids)))
    table(target/'head_to_head.csv',matrix);table(target/'row_mappings.csv',roster,['cohort','ref',*arms]);write(target/'cohorts.json',dict(common_all=sorted(common),**ids))
    return matrix
def pilot():
    sub='pilot/multi_document';dest=OUT/sub;dest.mkdir(parents=True,exist_ok=True)
    f=next((OUT/'multi/frozen/4').glob('inference.txt'))
    rows,raw,err=aggregate(sub,[f],[4],dest);ref=reference();mp,edges=match(ref,rows);cc=paired(ref,rows,mp)
    write(dest/'mapping.json',mp);write(dest/'cell_errors.json',cc);write(dest/'table3.json',endpoint_table(dest,'all_unique',sorted(mp),mp,cc));write(dest/'counts.json',dict(raw_rows=raw,scored_rows=len(rows),unique=len(mp)))
    summary=[];samples=defaultdict(list)
    for run in ['multimodal1','multimodal2','multimodal3','markdown','multi_document']:
        base=OUT/'pilot'/run;c=load(base/'counts.json')
        row=dict(run=run,**{k:c[k] for k in ('raw_rows','scored_rows','unique')})
        for z in load(base/'table3.json'):
            if z['cohort']=='all_unique':
                row[z['field']+'_n']=z['n'];row[z['field']+'_MAE']=z['MAE']
        for k,v in row.items():
            if run.startswith('multimodal') and k!='run' and v is not None:samples[k].append(v)
        summary.append(row)
    table(OUT/'pilot/per_repeat.csv',summary)
    table(OUT/'pilot/repeat_statistics.csv',[dict(metric=k,available_repeats=len(samples[k]),mean=statistics.mean(samples[k]) if samples[k] else None,sample_SD=statistics.stdev(samples[k]) if len(samples[k])>1 else None) for k in summary[0] if k!='run'])
    fields=[]
    from score import summary as summarize_field
    for row in summary:
        run=row['run'];cells=load(OUT/'pilot'/run/'cell_errors.json')
        for k in KEYS:
            fields.append(dict(run=run,field=k,**summarize_field([c for c in cells if c['field']==k])))
    table(OUT/'pilot/per_repeat_fields.csv',fields)
    stats=[]
    for k in KEYS:
        for metric in ('TP','FP','FN','precision','recall','F1','n','MAE'):
            vv=[r[metric] for r in fields if r['run'].startswith('multimodal') and r['field']==k and r[metric] is not None]
            stats.append(dict(field=k,metric=metric,available_repeats=len(vv),mean=statistics.mean(vv) if vv else None,sample_SD=statistics.stdev(vv) if len(vv)>1 else None))
    table(OUT/'pilot/field_repeat_statistics.csv',stats)
    return summary
if __name__=='__main__':
    shared(ARMS);shared(ARMS[:2]);pilot()
