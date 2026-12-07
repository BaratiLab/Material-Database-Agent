"""Aggregate closed extractions, map to the supplied reference and independently check Table 3."""
import csv, hashlib, itertools, json, math, random, re, shutil, statistics, sys, tempfile
from collections import Counter, defaultdict
from pathlib import Path
from prepare import R,S,write,digest,inventory
sys.path.insert(0,str(S/'historical'))
import hea_lib
KEYS='comp ref phase rho HV test sy smax eps E'.split()
NUM='rho HV sy smax eps E'.split()
PROPS='sy smax eps E'.split()
UNITS=dict(zip(NUM,['g/cm³','HV','MPa','MPa','%','GPa']))
HK=dict(zip(hea_lib.PROPS,PROPS))
HEAD=[v.strip() for v in next(csv.reader((S/'historical/table_1.csv').open()))]
OUT=R/'results'
def load(p):
    def reject(s):raise ValueError(s)
    return json.loads(Path(p).read_text(),parse_constant=reject)
def table(path,rows,keys=None):
    rows=list(rows);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys or list(rows[0]),quoting=csv.QUOTE_ALL)
        w.writeheader();w.writerows(rows)
def string(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def number_text(x):
    s=str(x or '') if not isinstance(x,(int,float)) else str(x)
    s=s.replace('−','-').replace(' ',' ').replace(' ',' ')
    sup='⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹'
    s=re.sub(r'[×x·]\s*10(['+sup+r']+)',lambda m:'e'+m[1].translate(str.maketrans(sup,'+-0123456789')),s)
    s=re.sub(r'\s*[×x·]\s*10\s*\^\s*\{?([-+]?\d+)\}?',r'e\1',s)
    s=re.sub(r'(?<=\d)\s+(?=e[-+]?\d)','',s,flags=re.I)
    s=re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))','',s)
    # Single decimal comma in a scalar, as in the density entry (2,9).
    return re.sub(r'(?<=\d),(?=\d{1,2}(?:\D|$))','.',s)
def numeric(x):
    if x is None:return None
    token=re.search(r'[-+]?(?:[0-9]*\.[0-9]+|[0-9]+)(?:[eE][-+]?[0-9]+)?',number_text(x))
    return float(token.group()) if token else None
def score_num(c):
    if not c:return None
    display=str(c.get('display',''));v=c.get('value')
    if numeric(display) is None:return None
    # Published-compatible first boundary or first alternative for qualified cells.
    if re.search(r'[<>≤≥]|\d\s*(?:–|—|\bto\b|[-])\s*\d',display) or c.get('lower') is not None or c.get('upper') is not None or c.get('alternatives') or re.search(r'\d\s*\(\s*\d',display):return numeric(display)
    return float(v) if isinstance(v,(int,float)) and math.isfinite(v) else numeric(display)
def formula(s):
    """Gorsse grouped atomic-percent notation gives a group's TOTAL percentage."""
    s=str(s).translate(str.maketrans('₀₁₂₃₄₅₆₇₈₉','0123456789'))
    s=re.sub(r'</?sub>|\s+','',s)
    toks=re.findall(r'[A-Z][a-z]?|\d*\.?\d+|[()]',s)
    if ''.join(toks)!=s:return {}
    idx=0
    def group():
        nonlocal idx
        values=Counter()
        while idx<len(toks) and toks[idx]!=')':
            tok=toks[idx];idx+=1
            if tok=='(':
                block=group()
                if idx>=len(toks) or toks[idx]!=')' or not block:raise ValueError
                idx+=1;tot=sum(block.values());block={e:v/tot for e,v in block.items()}
            elif tok[0].isupper():block={tok:1.}
            else:raise ValueError
            c=1
            if idx<len(toks) and re.fullmatch(r'\d*\.?\d+',toks[idx]):c=float(toks[idx]);idx+=1
            for e,v in block.items():values[e]+=v*c
        return values
    try:
        a=group()
        if idx!=len(toks):return {}
        return {e:v/sum(a.values()) for e,v in a.items() if v>0}
    except (ValueError,ZeroDivisionError):return {}
def phase_set(values):
    if isinstance(values,str):values=[values]
    terms=[]
    for val in values or []:
        s=str(val).strip().lower().replace('operatornameim','im')
        for pat,repl in [(r'face[ -]cent[e]?red cubic|face.centered.cubic','fcc'),(r'body.cent[e]?red.cubic|body.centered.cubic','bcc'),(r'hexagonal.close.packed','hcp'),(r'intermetallic(?: compounds?| phases?)?s?','im'),(r'b\s+2','b2')]:s=re.sub(pat,repl,s)
        terms.extend(re.sub(r'\s+','',t) for t in re.split(r'\s*(?:\+|,|;|/|\band\b)\s*',s) if t.strip())
    return sorted(set(terms))
def mode(cell):
    ms={e.get('modality','unknown') for e in (cell or {}).get('evidence',[])}
    return next(iter(ms)) if len(ms)==1 else ('mixed' if ms else 'unknown')
def value(row,k):return (row['fields'].get(k) or {}).get('display','')
def normalize(row):
    fr=row.get('fractions') or formula(value(row,'comp'))
    if fr and all(isinstance(v,(int,float)) and math.isfinite(v) and v>=0 for v in fr.values()) and sum(fr.values())>0:
        return {k:v/sum(fr.values()) for k,v in fr.items() if v>0}
    return {}
def reference():
    rows={}
    for z in load(S/'reference_identity.json'):
        v=dict(zip(KEYS,z['raw']))
        rows[z['line']]=dict(**z,values=v,fractions=formula(v['comp']),test=z['test_xml'] if z['test_repaired'] else v['test'])
    return rows
def actual_files(name):
    if name=='multi':return sorted((R/'sessions/workers').glob('*/out/*/inference.txt'),key=lambda p:int(p.parent.name))
    return sorted((R/'sessions'/name/'out').glob('*/inference.txt'),key=lambda p:int(p.parent.name))
def aggregate(name,files,expected,result):
    ids=[int(p.parent.name) for p in files]
    assert len(set(ids))==len(ids) and set(ids)==set(expected),(name,ids,expected)
    freeze=result/'frozen';freeze.mkdir(parents=True,exist_ok=True)
    rows=[];allrows=[];err=[];excluded=[];seen=set();docs=[]
    for p in files:
        doc=int(p.parent.name);where=freeze/str(doc);where.mkdir(exist_ok=True)
        for f in (p,p.parent/'manifest.json'):
            tgt=where/f.name
            if tgt.exists():assert digest(tgt)==digest(f),tgt
            else:shutil.copy2(f,tgt)
        data=load(where/'inference.txt');manifest=load(where/'manifest.json')
        assert isinstance(data,list) and (data or manifest.get('empty_reason')),(name,doc,'empty reason')
        sources={f.name for f in (R/'supplied_copy'/str(doc)).rglob('*') if f.is_file() and (f.suffix in ('.md','.jpeg') or f.name.endswith('_meta.json'))}
        docs.append(dict(doc_id=doc,count=len(data),manifest=manifest))
        for row in data:
            assert str(row['doc_id'])==str(doc) and row['row_id'] not in seen,(doc,row.get('row_id'))
            seen.add(row['row_id']);fields=row['fields'];assert set(fields)==set(KEYS),(doc,set(fields))
            for k,c in fields.items():
                if c is None:continue
                if not isinstance(c,dict) or not isinstance(c.get('display'),str):raise ValueError((doc,k,c))
                ev=c.get('evidence',[])
                if not ev:err.append([row['row_id'],k,'missing evidence'])
                for e in ev:
                    if Path(str(e.get('file',''))).name not in sources or not e.get('locator') or not e.get('quote'):
                        err.append([row['row_id'],k,'unresolved evidence',e])
                if k in NUM and c.get('value') is not None and not isinstance(c['value'],(int,float)):
                    err.append([row['row_id'],k,'non-scalar typed value',c['value']])
            allrows.append(row)
            reasons=[]
            if row['disposition']!='room_temperature':reasons.append(row['disposition'])
            if len(normalize(row))<3:reasons.append('fewer than three resolved constituents')
            if not any(numeric(value(row,k)) is not None for k in NUM):reasons.append('no numeric property')
            if reasons:excluded.append(dict(row_id=row['row_id'],reasons=reasons));continue
            rows.append(row)
    write(result/'prediction_freeze.json',inventory(freeze));write(result/'documents.json',docs)
    write(result/'all_observations.json',allrows);write(result/'excluded.json',excluded);write(result/'validation_findings.json',err)
    write(result/'sidecar.json',{str(i):r for i,r in enumerate(rows,2)})
    data=[dict(zip(HEAD,[value(r,k) for k in KEYS])) for r in rows];table(result/'predictions.csv',data,HEAD)
    with (result/'predictions.csv').open(newline='') as f:assert list(csv.DictReader(f))==data
    typed=[]
    for r in rows:
        values={HEAD[j]:value(r,k) for j,k in enumerate(KEYS)}
        for k in NUM:
            n=score_num(r['fields'][k]);values[HEAD[KEYS.index(k)]]='' if n is None else repr(n)
        typed.append(values)
    table(result/'scoring_values.csv',typed,HEAD)
    return rows,len(allrows),len(err)
def ranks(edges,group,other):
    selections={};flag={}
    for key,options in itertools.groupby(sorted(edges,key=lambda e:e[group]),key=lambda e:e[group]):
        o=list(options)
        for metric in ['approx','test_gap','l1']:
            best=min(x[metric] for x in o);o=[x for x in o if x[metric]<=best+(1e-6 if metric=='l1' else 0)]
        use=False
        if len(o)>1 and all(x['hv_diff'] is not None for x in o):
            so=sorted(o,key=lambda x:x['hv_diff'])
            if so[1]['hv_diff']-so[0]['hv_diff']>1:o=[so[0]];use=True
        selections[key]=[x[other] for x in o];flag[key]=use
    return selections,flag
def match(ref,rows):
    edges=[]
    for n,r in enumerate(rows,2):
        q=normalize(r);test=value(r,'test').strip().upper()
        for i,t in ref.items():
            if not t['identity_represented'] or int(r['doc_id']) not in t['refs'] or int(r['doc_id']) in (71,78):continue
            p=t['fractions'];rt=t['test']
            if not q or p.keys()!=q.keys() or (rt and test and rt!=test):continue
            ds=[abs(p[k]-q[k]) for k in p];l1=sum(ds);mx=max(ds);approx=int(mx>0.00050000001)
            if approx and (mx>0.01000000001 or l1>0.04000000001):continue
            a,b=score_num(r['fields']['HV']),numeric(t['values']['HV'])
            edges.append(dict(ref=i,pred=n,row_id=r['row_id'],approx=approx,test_gap=int(not(rt and test)),l1=l1,max_diff=mx,hv_diff=abs(a-b) if a is not None and b is not None else None))
    rf,rh=ranks(edges,'ref','pred');pr,ph=ranks(edges,'pred','ref')
    mapping={i:ns[0] for i,ns in rf.items() if len(ns)==1 and pr[ns[0]]==[i]}
    for e in edges:
        i,n=e['ref'],e['pred'];e['selected']=mapping.get(i)==n;e['hardness_conditioned']=e['selected'] and (rh[i] or ph[n])
        e['reason']='mutual unique preference' if e['selected'] else ('competing preferred candidates' if n in rf[i] and i in pr[n] else 'lower ranked or nonmutual')
    return mapping,edges
def parsed(s):
    s=number_text(s).strip().replace('−','-').replace('≤','<=').replace('≥','>=')
    m=re.search(r'[-+]?\d*\.?\d+(?:[Ee][-+]?\d+)?',s)
    if not m:return {}
    t=m.group();mant=t.lower().split('e')[0];power=int(t.lower().split('e')[1]) if 'e' in t.lower() else 0
    return dict(number=float(t),tol=max(1e-8,0.5*10**(power-len(mant.partition('.')[2]))),bound=next((v for v in ('<=','>=','<','>') if v in s[:m.start()]),''),parenthesized=s.startswith('('),alternates=[float(a) for a in re.findall(r'\(\s*([-+]?\d*\.?\d+)\s*\)',s[m.end():])])
def diagnostic(k,t,row):
    s=t['values'][k];p=value(row,k);cell=row['fields'][k]
    if not p:return 'FN' if s else 'empty'
    if not s:return 'FP'
    if k=='comp':
        f=normalize(row);g=t['fractions'];ok=f.keys()==g.keys() and bool(f) and max(abs(f[e]-g[e]) for e in f)<=.00050000001
    elif k=='ref':ok=set(map(int,re.findall(r'\d+',p)))==set(t['refs'])
    elif k=='phase':ok=phase_set(row.get('phase_set') or p)==phase_set(s)
    elif k=='test':ok=p.strip().upper()==s.strip().upper()
    else:
        a,b=parsed(s),parsed(p)
        if not a or not b:return 'FP'
        lb=b['bound']
        if not lb and cell.get('value') is None:
            if cell.get('lower') is not None and cell.get('upper') is None:lb='>'
            if cell.get('upper') is not None and cell.get('lower') is None:lb='<'
        approx_est=b['parenthesized'] or (cell.get('status')=='calculated' and k in ('rho','E'))
        alt=b['alternates'] or [numeric(v.get('value') if isinstance(v,dict) else v) for v in cell.get('alternatives') or []]
        ok=abs(a['number']-score_num(cell))<=a['tol']+1e-10 and a['bound']==lb and a['parenthesized']==approx_est and (not a['alternates'] or (len(a['alternates'])==len(alt) and all(y is not None and abs(x-y)<=a['tol'] for x,y in zip(a['alternates'],alt))))
    return 'TP' if ok else 'FP'
def measured(s,cell):
    a=parsed(s);b=parsed(cell['display'])
    if not a or not b:return False
    if a['bound'] or b['bound'] or a['parenthesized'] or b['parenthesized']:return False
    if cell.get('lower') is not None or cell.get('upper') is not None:return False
    if re.search(r'\d\s*[-–—]\s*\d',s+' '+cell['display']):return False
    return cell.get('status') in ('measured','digitized','reported') and not re.search(r'calculat|estimate|simulation|theory',str(cell.get('qualifier') or ''),re.I)
def summary(cells):
    n=Counter(c['outcome'] for c in cells);tp,fp,fn=(n[s] for s in ('TP','FP','FN'))
    ae=[c['error'] for c in cells if c['error'] is not None]
    div=lambda a,b:a/b if b else None
    return dict(TP=tp,FP=fp,FN=fn,precision=div(tp,tp+fp),recall=div(tp,tp+fn),F1=div(2*tp,2*tp+fp+fn),n=len(ae),MAE=statistics.mean(ae) if ae else None)
def paired(ref,rows,mapping):
    out=[]
    for i,n in sorted(mapping.items()):
        t=ref[i];r=rows[n-2]
        for k in KEYS:
            p=value(r,k);s=t['values'][k];c=r['fields'][k]
            x=numeric(s) if k in NUM else None;y=score_num(c) if k in NUM else None
            out.append(dict(ref=i,pred=n,row_id=r['row_id'],field=k,reference=s,prediction=p,x=x,y=y,error=abs(x-y) if x is not None and y is not None else None,typed_prediction=(c or {}).get('value'),reference_tokens=parsed(s) if k in NUM else None,prediction_tokens=parsed(p) if k in NUM else None,modality=mode(c),outcome=diagnostic(k,t,r),measured_uncensored=bool(k in NUM and c and measured(s,c))))
    return out
def sample(ids):return random.Random(20261202).sample(sorted(ids),min(100,len(ids)))
def endpoint_table(result,label,ids,mapping,cells):
    out=[]
    byfield={k:[c for c in cells if c['field']==k and c['ref'] in ids and c['error'] is not None] for k in PROPS}
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'map';p.write_text(''.join(f"original_line={i}, reconstructed_line={mapping[i]}\n" for i in ids))
        reader=hea_lib.make_header_reader({h:HEAD[KEYS.index(k)] for h,k in HK.items()},True,parser=hea_lib.codex_num)
        m,counts,n=hea_lib.evaluate(dict(original=S/'historical/table_1.csv',reconstructed=result/'scoring_values.csv',mapping=p,orig_reader=reader,recon_reader=reader))
    for h,k in HK.items():
        cc=byfield[k];assert len(cc)==counts[h] and (not cc or math.isclose(statistics.mean(c['error'] for c in cc),m[h],abs_tol=1e-8))
        z=[c['error'] for c in cc if c['measured_uncensored']]
        out.append(dict(cohort=label,reference_rows=len(ids),field=k,n=counts[h],MAE=m[h],measured_n=len(z),measured_MAE=statistics.mean(z) if z else None,verified_with='hea_lib.evaluate'))
    return out
def plots(result,cells):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(2,3,figsize=(13,8),constrained_layout=True)
    labels=dict(rho='Density',HV='Vickers hardness',sy='Yield strength',smax='Maximum strength',eps='Strain',E="Young’s modulus")
    for ax,k in zip(axs.flat,NUM):
        cc=[c for c in cells if c['field']==k and c['error'] is not None]
        x=[c['x'] for c in cc];y=[c['y'] for c in cc]
        lo=min(x+y,default=0);hi=max(x+y,default=1)
        ax.plot([lo,hi],[lo,hi],lw=1,color='0.5');ax.scatter(x,y,s=17,alpha=.65,color='#235c83')
        ax.set(xlabel=f'Reference ({UNITS[k]})',ylabel=f'Predicted ({UNITS[k]})',title=f'{labels[k]} · n = {len(cc)}');ax.set_aspect('equal',adjustable='box')
    fig.savefig(result/'paired_scatter.png',dpi=165);plt.close(fig)
def analyze(name):
    ref=reference();result=OUT/name;result.mkdir(parents=True,exist_ok=True)
    ids=[4] if name.startswith('pilot/') else [d['id'] for d in load(S/'documents.json')]
    rows,total,errors=aggregate(name,actual_files(name),ids,result)
    mapping,edges=match(ref,rows);pairs=paired(ref,rows,mapping)
    write(result/'candidates.json',edges);write(result/'mapping.json',mapping);write(result/'cell_errors.json',pairs)
    candidates={e['ref'] for e in edges};pred_candidates={e['pred'] for e in edges}
    eligible_ref={i for i,t in ref.items() if t['identity_represented'] and set(t['refs']).intersection(ids)}
    ledger=[dict(ref=i,refs=t['refs'],historical=t['historical'],status='matched' if i in mapping else 'ambiguous' if i in candidates else 'source absent or outside cohort' if i not in eligible_ref else 'unmatched',pred=mapping.get(i)) for i,t in ref.items()]
    write(result/'reference_disposition.json',ledger)
    write(result/'prediction_disposition.json',[dict(pred=n,row_id=r['row_id'],status='matched' if n in mapping.values() else 'ambiguous' if n in pred_candidates else 'unmatched') for n,r in enumerate(rows,2)])
    frozen=sorted(i for i in mapping if ref[i]['historical']);draw=sample(mapping)
    write(result/'cohorts.json',dict(unique=sorted(mapping),frozen=frozen,sample=draw))
    endpoints=sum([endpoint_table(result,label,g,mapping,pairs) for label,g in [('frozen',frozen),('sample',draw),('all_unique',sorted(mapping))]],[]);write(result/'table3.json',endpoints)
    assignments=[dict(reference_line=e['ref'],prediction_line=e['pred'],row_id=e['row_id'],new_kind='approximate' if e['approx'] else 'exact',historical_kind=(ref[e['ref']]['historical'] or {}).get('kind'),historical_prediction_line=(ref[e['ref']]['historical'] or {}).get('historical_line'),source_refs=string(ref[e['ref']]['refs']),hardness_conditioned=e['hardness_conditioned'],l1=e['l1'],hardness_difference=e['hv_diff'],reason=e['reason']) for e in edges if e['selected']]
    table(result/'selected_assignments.csv',assignments,['reference_line','prediction_line','row_id','new_kind','historical_kind','historical_prediction_line','source_refs','hardness_conditioned','l1','hardness_difference','reason'])
    stratified=[]
    for group,cohort_ids in [('frozen',frozen),('sample',draw),('all_unique',sorted(mapping))]:
        for kind in ['exact','approximate']:
            selected_ids=[v['reference_line'] for v in assignments if v['new_kind']==kind and v['reference_line'] in cohort_ids]
            stratified.extend(endpoint_table(result,group+'_'+kind,selected_ids,mapping,pairs))
    write(result/'mapping_kind_table3.json',stratified)
    diagnostics=[]
    modes=['text','table','line plot','scatter plot','bar chart','micrograph','other image','derived','mixed','unknown']
    for k in KEYS:
        cc=[c for c in pairs if c['field']==k]
        for mod in ['all',*sorted(set(modes)|{c['modality'] for c in cc})]:
            diagnostics.append(dict(field=k,modality=mod,**summary(cc if mod=='all' else [c for c in cc if c['modality']==mod])))
    table(result/'field_diagnostics.csv',diagnostics);plots(result,pairs)
    dup=len(rows)-len({string([r['doc_id'],r['disposition'],r['conditions'],[value(r,k) for k in KEYS]]) for r in rows})
    all_observations=load(result/'all_observations.json')
    raw_dup=total-len({string([r['doc_id'],r['disposition'],r['conditions'],[value(r,k) for k in KEYS]]) for r in all_observations})
    ms=defaultdict(list)
    for r in rows:
        for k in NUM:
            c=r['fields'][k]
            if c and numeric(value(r,k)) is not None:ms[mode(c)].append(string([r['doc_id'],k,[(e.get('file'),e.get('locator'),e.get('raw')) for e in c['evidence']]]))
    counts=dict(raw_rows=total,raw_duplicate_excess=raw_dup,raw_duplicate_percent=100*raw_dup/total if total else None,scored_rows=len(rows),validation_findings=errors,duplicate_excess=dup,duplicate_percent=100*dup/len(rows) if rows else None,unique=len(mapping),exact=sum(e['selected'] and not e['approx'] for e in edges),approximate=sum(e['selected'] and e['approx'] for e in edges),hardness_conditioned=sum(e['hardness_conditioned'] for e in edges),ambiguous_ref=len(candidates-set(mapping)),unmatched_represented=len(eligible_ref-candidates),unmatched_pred=len(rows)-len(pred_candidates),ambiguous_pred=len(pred_candidates-set(mapping.values())),full_ref=len(ref),folder_represented=sum(bool(z['represented'] and set(z['refs']).intersection(ids)) for z in ref.values()),identity_represented=len(eligible_ref),frozen=len(frozen),frozen_target=100,sample_target=100,sample=len(draw),modalities={k:dict(populated_cells=len(v),distinct_claims=len(set(v))) for k,v in ms.items()})
    write(result/'counts.json',counts)
    write(result/'hardness_conditioned_diagnostic.json',{str(flag):summary([c for c in pairs if c['field']=='HV' and c['ref'] in {e['ref'] for e in edges if e['selected'] and e['hardness_conditioned']==flag}]) for flag in (True,False)})
    return counts
if __name__=='__main__':
    for name in sys.argv[1:]:print(name,analyze(name))
