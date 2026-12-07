"""Deterministic paper-level scientific export from sealed document-local arrays and decisions."""
import argparse
import collections
import copy
import csv
import json
import shutil
from pathlib import Path
from common import DOCS, FIELDS, ROOT, inventory, read, save, sha, utc, write_csv

def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)

def condition_value(c):
    return [c.get('value'),c.get('unit')] if isinstance(c,dict) else c

def signature(r):
    return canonical([r['paper_id'],r['disposition'],r['specimen'],r['description'],{k:condition_value(v) for k,v in r['conditions'].items()},
                  [[f.get(k) for k in ('display','value','qualifier','lower','upper','unit')] if f else None for f in [r['fields'][k] for k in FIELDS]]])

def dup(rows):
    c=collections.Counter(signature(x) for x in rows)
    return dict(n=len(rows),distinct=len(c),excess=len(rows)-len(c),percent=100*(len(rows)-len(c))/len(rows) if rows else None,
        duplicates=[dict(signature=s,count=n) for s,n in c.items() if n>1])

def mod(f):
    modes=set(e.get('modality','unknown') for e in f.get('evidence',[]))
    if f.get('status')=='derived':return 'derived'
    return next(iter(modes)) if len(modes)==1 else 'mixed' if modes else 'unknown'

def seal(name):
    dest = ROOT / "results" / name
    docs = [r["document_id"] for r in DOCS if not name.startswith("pilot/") or r["document_id"].startswith("P02-")]
    by_paper = dict.fromkeys(d.split("-")[0] for d in docs)
    workspace = ROOT / "sessions" / (name if name != "multi" else "reconcile")
    links = []
    for doc in docs:
        for filename in ("inference.txt", "manifest.json", "coverage.json"):
            if not (dest / "native" / doc / filename).is_file():
                raise ValueError(f"Missing accepted checkpoint {name} {doc} {filename}")
        if not read(dest / "native" / doc / "coverage.json")["complete"]:
            raise ValueError(f"Incomplete native evidence for {name} {doc}")
    for paper in by_paper:
        path = workspace / "out" / (paper + "-links.json")
        group = [doc for doc in docs if doc.startswith(paper + "-")]
        if not path.exists() and len(group) > 1:
            raise ValueError(f"Missing explicit paper reconciliation: {name} {paper}")
        if path.exists():
            native = read(path)
            if not isinstance(native, list):
                raise ValueError(f"Expected strict reconciliation decision array: {path}")
            links.extend(native)
    if (dest / "decisions_native.json").exists() and links != read(dest / "decisions_native.json"):
        raise ValueError("Decision snapshot differs")
    save(dest / "decisions_native.json", links)
    if name == "sciex" and not (dest / "rounds").exists():
        shutil.copytree(workspace / "out/rounds", dest / "rounds")
    return docs

def export(dest,docs):
    rows=[];status=[]
    for doc in docs:
        dd=dest/'native'/doc
        rr=read(dd/'inference.txt');mm=read(dd/'manifest.json')
        assert mm['count']==len(rr) and mm['document_id']==doc
        for ix,r in enumerate(rr):
            r['native_pointer']=f'native/{doc}/inference.txt#/{ix}'
            assert r['document_id']==doc and set(r['fields'])==set(FIELDS)
            r['source_rows']=[r['row_id']]
        rows+=rr
        status.append(dict(document_id=doc,completed=True,empty=not rr,count=len(rr),dispositions=dict(collections.Counter(r['disposition'] for r in rr)),array_sha256=sha(dd/'inference.txt')))
    working={r['row_id']:copy.deepcopy(r) for r in rows}
    assert len(working)==len(rows)
    removed={};decisions=[]
    for link in read(dest/'decisions_native.json'):
        action=link.get('action');u=link.get('from_row');v=link.get('to_row')
        record=dict(native=link,applied_fields=[],alternate_support=[],conflicts=[])
        decisions.append(record)
        if action=='reject':
            record['decision']='rejected by evidence review';continue
        if action not in ('merge','propagate') or u not in working or v not in working:
            record['decision']='unresolved action or row';continue
        ru,rv=working[u],working[v]
        if ru['paper_id']!=rv['paper_id'] or not link.get('basis') or not link.get('evidence') or u==v or u in removed or v in removed:
            record['decision']='ineligible or unresolved link';continue
        evidence=link['evidence'] if isinstance(link['evidence'],list) else []
        if ru['document_id']!=rv['document_id'] and not {ru['document_id'],rv['document_id']}<={e.get('document_id') for e in evidence if isinstance(e,dict)}:
            record['decision']='both document operands required';continue
        if rv['disposition']!='eligible':
            record['decision']='destination is not an eligible device';continue
        if action=='merge':
            if ru['disposition'] not in ('eligible','repeated_description'):
                record['decision']='source is material context or a separate noneligible observation';continue
            for k in FIELDS:
                a,b=ru['fields'][k],rv['fields'][k]
                if a and b and any(a.get(j)!=b.get(j) for j in ('value','unit','lower','upper','qualifier')):
                    record['conflicts'].append(dict(field=k,source=a,destination=b))
            if record['conflicts']:
                record['decision']='conflicting observations preserved';continue
        for k in FIELDS if action=='merge' else link.get('fields',[]):
            if k not in FIELDS:continue
            a,b=ru['fields'][k],rv['fields'][k]
            if not a:continue
            if not b:
                rv['fields'][k]=copy.deepcopy(a);record['applied_fields'].append(k)
            elif all(a.get(j)==b.get(j) for j in ('value','unit','lower','upper','qualifier')):
                record['alternate_support'].append(k)
                for e in a['evidence']:
                    if e not in b['evidence']:b['evidence'].append(e)
            else:
                record['conflicts'].append(dict(field=k,source=a,destination=b))
        if action=='merge' and not record['conflicts']:
            removed[u]=v;rv['source_rows']+=ru['source_rows']
            for k,c in ru['conditions'].items():rv['conditions'].setdefault(k,c)
            record['decision']='merged'
        else:record['decision']='transferred supported fields' if record['applied_fields'] else 'no new field'
    eligible=[r for k,r in working.items() if k not in removed and r['disposition']=='eligible']
    occurrences=[];displays=[];normalized=[]
    native={r['row_id']:r for r in rows}
    for line,r in enumerate(eligible,2):
        r['csv_line']=line
        displays.append({k:f['display'] if f else '' for k,f in r['fields'].items()})
        normalized.append(dict(csv_line=line,row_id=r['row_id'],paper_id=r['paper_id'],**{k:canonical(v) for k,v in r['fields'].items()}))
        for k,f in r['fields'].items():
            if not f:continue
            owners=[dict(row_id=x['row_id'],pointer=x['native_pointer']+'/fields/'+k) for x in native.values() if x['paper_id']==r['paper_id'] and x['fields'][k] and x['fields'][k].get('claim_id')==f.get('claim_id')]
            ev=f['evidence']
            claim=canonical([k,f['raw'],[(e.get('document_id'),e.get('source'),e.get('locator'),e.get('detail')) for e in ev]])
            occurrences.append(dict(csv_line=line,row_id=r['row_id'],paper_id=r['paper_id'],field=k,claim_id=f.get('claim_id'),source_signature=claim,modality=mod(f),owners=owners,evidence=ev))
    write_csv(dest/'predictions.csv',displays,FIELDS)
    with (dest/'predictions.csv').open(newline='') as fp:assert list(csv.DictReader(fp))==displays
    write_csv(dest/'scoring.csv',normalized,['csv_line','row_id','paper_id',*FIELDS])
    save(dest/'scoring.json',eligible);save(dest/'merge_log.json',decisions)
    save(dest/'claim_occurrences.json',occurrences);save(dest/'documents.json',status)
    save(dest/'all_paper_rows.json',[r for k,r in working.items() if k not in removed])
    provenance=[]
    for k,mode in sorted({(x['field'],x['modality']) for x in occurrences}):
        xs=[x for x in occurrences if (x['field'],x['modality'])==(k,mode)]
        provenance.append(dict(field=k,modality=mode,occurrences=len(xs),distinct_claims=len({x['source_signature'] for x in xs})))
    save(dest/'provenance_counts.json',provenance)
    save(dest/'extraction_summary.json',dict(documents=len(status),failed=0,empty=sum(d['empty'] for d in status),pre_merge_rows=len(rows),
        dispositions=dict(collections.Counter(r['disposition'] for r in rows)),eligible=len(eligible),raw_duplicates=dup(rows),eligible_duplicates=dup(eligible),
        merges=removed,cross_document_transferred_fields=sum(len(x['applied_fields']) for x in decisions if str(x['native'].get('from_row',''))[:8]!=str(x['native'].get('to_row',''))[:8]),populated_occurrences=len(occurrences)))

def freeze_arm(name):
    dest=ROOT/'results'/name
    if (dest/'prediction_freeze.json').exists():
        f=read(dest/'prediction_freeze.json')
        for rel,h in f['files'].items():assert sha(dest/rel)==h,rel
        return
    docs=seal(name)
    export(dest,docs)
    save(dest/'prediction_freeze.json',dict(utc=utc(),files=inventory(dest),documents=docs))
    for rel in [*read(dest/'prediction_freeze.json')['files'],'prediction_freeze.json']:
        (dest/rel).chmod(0o444)

if __name__=='__main__':
    import sys
    for name in sys.argv[1:]:freeze_arm(name)

