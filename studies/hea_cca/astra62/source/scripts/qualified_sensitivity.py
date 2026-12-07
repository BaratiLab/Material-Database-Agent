"""Reference-export label repairs and full-precision typed-value sensitivities."""
import copy
from score import *
def main(arm):
    ref=reference();base=OUT/arm
    mapping={int(k):v for k,v in load(base/'mapping.json').items()};rows=list(load(base/'sidecar.json').values())
    repaired=copy.deepcopy(ref)
    for z in repaired.values():
        if z['test_repaired']:
            z['values']['HV']=z['hv_xml'];z['values']['test']=z['test_xml']
    cc=paired(repaired,rows,mapping)
    write(base/'xml_test_hardness_diagnostics.json',{k:summary([c for c in cc if c['field']==k]) for k in ['HV','test']})
    cohorts=load(base/'cohorts.json')
    result=[]
    for name,ids in cohorts.items():
        for k in PROPS:
            typed=[];display=[];diff=0
            for c in cc:
                if c['ref'] not in ids or c['field']!=k or c['x'] is None:continue
                y=c['typed_prediction']
                if not isinstance(y,(int,float)) or not math.isfinite(y) or c['error'] is None:continue
                typed.append(abs(c['x']-y));display.append(abs(c['x']-numeric(c['prediction'])));diff+=abs(numeric(c['prediction'])-y)>1e-9
            result.append(dict(cohort=name,field=k,paired_n=len(typed),typed_MAE=statistics.mean(typed) if typed else None,first_display_MAE_same_pairs=statistics.mean(display) if display else None,typed_display_different=diff))
    table(base/'typed_precision_sensitivity.csv',result)
if __name__=='__main__':
    for arm in sys.argv[1:]:main(arm)
