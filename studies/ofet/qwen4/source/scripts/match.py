"""Construct the full within-publication candidate graph before making any assignments."""
import collections
import math
import re
import unicodedata
from common import ROOT, csv_rows, read, save, write_csv
from aggregate import canonical

ABS={'SpinRate':1,'SpinTime':.5,'SonicationTime':.05,'AgeTime':.005,'AnnTime':.005,'AgeTemp':.5,'AnnTemp':.5,
     'FilmThick':.5,'ChanLen':.1,'ChanWid':.005,'Vds':.05,'DipRate':.01,'DipTime':.05,'SprayTime':.5,'NozzleDis':.01}
CAT=['SubsTreat','OFETReg','OFETConfig','ElectrodeMat','MobEnv','ProcEnv','SolTreat','CastCond','EvapCont','AnnCool','synthesis_route']
ALIASES={'gold':'au','platinum':'pt','nitrogen':'n2','nitrogen atmosphere':'n2','ambient air':'air','saturated':'saturation','sat':'saturation','self assembled ots':'ots',
    'lin':'linear','hexamethyldisilazane':'hmds','octadecyltrichlorosilane':'ots','bottom gate bottom contact':'bgbc',
    'bottom gate top contact':'bgtc','top gate bottom contact':'tgbc','top gate top contact':'tgtc'}
QUANT={'SpinRate':'rpm','SpinTime':'s','SonicationTime':'min','AgeTime':'h','AnnTime':'h','AgeTemp':'c','AnnTemp':'c','FilmThick':'nm',
    'ChanLen':'μm','ChanWid':'mm','Vds':'v','DipRate':'mm/min','DipTime':'min','SprayTime':'s','NozzleDis':'cm'}
UNITS={'s':('time',1),'min':('time',60),'h':('time',3600),'μm':('len',.001),'nm':('len',.000001),'mm':('len',1),'cm':('len',10),
       'm':('len',1000),'v':('volt',1),'mv':('volt',.001),'rpm':('rpm',1),'mm/min':('speed',1),'mm/s':('speed',60),'μm/s':('speed',.06)}
def norm(x):
    return ' '.join(unicodedata.normalize('NFKC',str(x)).casefold().replace('−','-').strip().split())

def normalized_category(k,raw):
    label=norm(raw).replace('μm','um')
    pattern=r'[,/_\s-]+' if k=='OFETConfig' else r'[-_/]+'
    label=' '.join(re.sub(pattern,' ',label).split())
    if k == 'OFETConfig':
        label = label.removesuffix('contacts') + 'contact' if label.endswith('contacts') else label
    return ALIASES.get(label,label)

def category_domains():
    rows=csv_rows(ROOT/'setup/reference_analysis/independent_conditions.csv')
    dictionary=read(ROOT/'protocol/reference_conventions.json')['data_dictionary']
    domains={}
    for key in CAT:
        values=[r[key] for r in rows if r.get(key)]
        values+=dictionary.get(key,{}).get('categories',[]) or []
        domains[key]={normalized_category(key,v) for v in values}
    domains['ElectrodeMat'].update(['au','pt'])
    domains['SubsTreat'].update(['ots','hmds'])
    domains['MobEnv'].update(['n2','air'])
    domains['ProcEnv'].update(['n2','air'])
    domains['OFETConfig'].update(['bgbc','bgtc','tgbc','tgtc'])
    domains['OFETReg'].update(['linear','saturation'])
    domains['ProcEnv'].discard('bc')
    return domains

DOMAINS=category_domains()

def scalar(k,c):
    if c is None or c=='':return None
    raw=c.get('value') if isinstance(c,dict) else c
    if raw is None or raw=='' or isinstance(raw,(dict,list,bool)):return None
    if isinstance(c,dict) and (c.get('qualifier') in ('range','upper','lower','unresolved') or not c.get('evidence')):return None
    if k not in ABS:
        label=normalized_category(k,raw)
        return label if label in DOMAINS[k] else None
    m=re.fullmatch(r'([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?)\s*([a-zμ°/]+)?',norm(raw).replace(',',''))
    if not m:return None
    n=float(m[1])
    if not math.isfinite(n):return None
    unit=norm((c.get('unit') if isinstance(c,dict) else None) or m[2] or QUANT[k])
    unit={'seconds':'s','sec':'s','minutes':'min','hours':'h','hr':'h','hrs':'h','°c':'c','celsius':'c','um':'μm','kelvin':'k'}.get(unit,unit)
    target=QUANT[k]
    if unit==target:return n
    if target=='c' and unit=='k':return n-273.15
    if unit in UNITS and target in UNITS and UNITS[unit][0]==UNITS[target][0]:return n*UNITS[unit][1]/UNITS[target][1]
    return None

def agree(k,p,r):
    if k not in ABS:return 'exact' if p==r else 'conflict'
    if math.isclose(p,r,rel_tol=1e-9,abs_tol=1e-9):return 'exact'
    if abs(p-r)<=max(ABS[k],.005*abs(r)):return 'approximate'
    return 'conflict'

def unique_best(edges,key):
    grouped=collections.defaultdict(list)
    for e in edges:grouped[e[key]].append(e)
    best={}
    for k,group in grouped.items():
        highest=max(e['rank'] for e in group)
        best[k]=[e for e in group if e['rank']==highest]
    return best

def run(dest):
    pred=read(dest/'scoring.json')
    refs=csv_rows(ROOT/'setup/reference_analysis/independent_conditions.csv')
    if 'pilot' in dest.parts:refs=[r for r in refs if r['paper_id']=='P02']
    keys=[*ABS,*CAT]
    records={};groups=collections.defaultdict(list)
    for r in refs:
        line=int(r['reference_csv_record'])
        records[line]={k:scalar(k,r[k]) for k in keys}
        groups[r['paper_id']].append((line,r))
    candidates=[];edges=[]
    for p in pred:
        pp=p['paper_id'];values={k:scalar(k,p['conditions'].get(k)) for k in keys}
        for line,r in groups[pp]:
            rr=records[line];comparisons=[]
            for k in keys:
                pv,rv=values[k],rr[k]
                if pv is None or rv is None:continue
                flag=agree(k,pv,rv)
                discriminates=any(records[j][k] is not None and agree(k,rv,records[j][k])=='conflict' for j,_ in groups[pp])
                comparisons.append(dict(key=k,predicted=pv,reference=rv,decision=flag,discriminating=discriminates,predicted_evidence=p['conditions'][k],reference_evidence=r['workbook_path']+' column '+r['workbook_column']))
            flags=[c['decision'] for c in comparisons]
            discrim=sum(c['discriminating'] and c['decision']!='conflict' for c in comparisons)
            reason='compatible' if discrim else 'no discriminating shared anchor'
            if 'conflict' in flags:reason='contradictory condition'
            e=dict(reference_line=line,csv_line=p['csv_line'],paper_id=pp,row_id=p['row_id'],conditions=comparisons,reason=reason,
               rank=[int('approximate' not in flags),discrim,len(comparisons)] if reason=='compatible' else None)
            candidates.append(e)
            if e['rank'] is not None:edges.append(e)
    bp=unique_best(edges,'csv_line');br=unique_best(edges,'reference_line');pairs=[]
    for e in edges:
        a,b=e['csv_line'],e['reference_line']
        if bp[a]==[e] and br[b]==[e]:
            e['final']='unique';pairs.append({k:e[k] for k in ('reference_line','csv_line','paper_id','row_id')}|dict(kind='exact' if e['rank'][0] else 'approximate'))
        else:e['final']='ambiguous or competing'
    pairs.sort(key=lambda p:p['reference_line'])
    assert len(pairs)==len({p['reference_line'] for p in pairs})==len({p['csv_line'] for p in pairs})
    refmatched={p['reference_line'] for p in pairs};pmatched={p['csv_line'] for p in pairs}
    dispositions=dict(reference=[dict(reference_line=i,status='unique' if i in refmatched else 'ambiguous' if i in br else 'unmatched') for i in sorted(records)],
                  prediction=[dict(csv_line=i,status='unique' if i in pmatched else 'ambiguous' if i in bp else 'unmatched') for i in sorted(p['csv_line'] for p in pred)])
    save(dest/'candidate_graph.json',candidates);save(dest/'mapping_dispositions.json',dispositions)
    write_csv(dest/'mapping.csv',pairs,['reference_line','csv_line','paper_id','row_id','kind'])
    return pairs

