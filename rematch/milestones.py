"""Extract actual batch brackets. No interpolation past a stop."""
import csv
from bench import OFFICIAL,read,write
from fracture.rematch_report import ROOT,verify

LEVELS=(1500,2000,2500,3000,4000,5000,6000,7000,8000,9000,10000)
def values(name,p='rise',summary=None):
    key=name+'-'+p
    r=summary or verify(key)
    with (ROOT/(key+'.csv')).open(encoding='ascii') as f:
        rows=[{k:float(v) for k,v in q.items()} for q in csv.DictReader(f)]
    rows=[v for v in rows if v['end_ms']<=r['last_full_batch_ms']+1e-6]
    out=[]
    for target in LEVELS:
        i=next((i for i,x in enumerate(rows) if x['end_command_N']>=target),None)
        if not i:
            out.append(dict(N=target,status='past_stop' if r['observed_N']<target else 'not_bracketed'))
            continue
        a,b=rows[i-1:i+1]
        assert a['end_command_N']<target<=b['end_command_N']
        w=(target-a['end_command_N'])/(b['end_command_N']-a['end_command_N'])
        out.append(dict(N=target,status='bracketed',step_bounds=[int(s['step']) for s in (a,b)],
                        load_bounds_N=[s['end_command_N'] for s in (a,b)],
                        mean_shoe_mm_linear_interpolation=a['shoe_mm']*(1-w)+b['shoe_mm']*w,
                        initiated_by_then=bool(r['first_damage'] and r['first_damage']['force_N']<=target),
                        first_erosion_by_then=bool(r['first_loss'] and r['first_loss']['force_N']<=target)))
    return dict(name=name,profile=p,last_N=r['observed_N'],reason=r['status'],points=out)
def main():
    s=read(ROOT/'summary.json')['cases']
    traces=[values(r['name'],r['profile'],r) for r in s if r['name'] in OFFICIAL and r['profile'] in ('coarse','rise')]
    assert len(traces)==8
    write(ROOT/'milestones.json',traces)
if __name__=='__main__':main()
