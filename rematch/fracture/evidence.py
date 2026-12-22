"""Compact portable records for independent review without a GPU or API calls."""
import csv
import json
from pathlib import Path

import numpy as np
from scipy.integrate import cumulative_trapezoid

from .series import Config, FOLDER, travel, source_digest, LIMIT
from .model import PARTS, GRADES, metals
from .topology import geometry, paths

RESULT=Path('results/fracture')
TRACE=('head_end_mm','shoe_mean_mm','foot_mean_N','body_mean_N','fork_mean_N')
DIAG=('step','shoe_mm','kinetic_mJ','internal_mJ','damping_mJ','input_mJ',
      'initiated','eroded','min_J','max_J','gap_mm','slip_chord','inactive','detached',
      'spring_mJ','min_face_cos','axial_mm','x_mm','y_mm')
SIZE=.1
BASELINE=10    # one mm in bins
SUSTAIN=100    # ten mm in bins


def dump(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2)+'\n',
                    encoding='utf8',newline='\n')


def load(path):
    return json.loads(path.read_text(encoding='utf8'))


def experiment_hash(cfg,upper_mm):
    if upper_mm==LIMIT:
        return source_digest(cfg)
    from .overtravel import EXTRA_LIMIT,extended_digest
    if upper_mm!=EXTRA_LIMIT or cfg.sliding not in (2,3,4,5,6):
        raise ValueError('unknown test stroke')
    return extended_digest(cfg)


def bins(trace,cfg,dt,upper_mm=LIMIT):
    # Each trace sample is a mean of 64 equal-duration steps. Integrate in
    # head displacement, even across the initial variable velocity ramp.
    x=travel(trace[:,0]*dt,cfg)
    assert np.all(np.diff(x)>0) and np.all(trace[:,2]>=0)
    xn=np.r_[0.,x]
    edges=np.arange(int(np.floor(min(upper_mm,x[-1])/SIZE))+1)*SIZE
    a=np.column_stack([trace[:,i] for i in (1,2,4,5)])
    c=cumulative_trapezoid(np.vstack([np.zeros(4),a]),xn,axis=0,initial=0.)
    vals=np.stack([np.diff(np.interp(edges,xn,f))/SIZE for f in c.T],axis=1)
    return np.round(np.column_stack((edges[1:],vals)),5)


def export(file,out=RESULT):
    key=file.stem
    with np.load(file,allow_pickle=False) as z:
        cfg=Config(**json.loads(z['config'].item()))
        digest=z['digest'].item()
        upper=z['upper_mm'].item() if 'upper_mm' in z.files else LIMIT
        if digest!=experiment_hash(cfg,upper):
            raise ValueError('solver changed: '+key)
        dt=z['dt'].item()
        ev=z['event']
        assert not ev[:,3].any()
        eroded=np.flatnonzero(ev[:,1])
        deleted=z['cut_state']
        if len(eroded):
            assert np.all(deleted[:,11]==1.)
        curve=bins(z['trace'],cfg,dt,upper)
        data=dict(case=key,config=json.loads(z['config'].item()),inputs=digest,dt_ms=dt,
                  status=z['stop'].item(),issue=json.loads(z['issue'].item()),cells=len(ev),
                  onset_columns=['element_1based','step'],
                  onset=[[int(i+1),int(ev[i,0])] for i in np.flatnonzero(ev[:,0])],
                  deletion_columns=['element_1based','step','gp_1based','ep','opening_mm','eta'],
                  deleted=[[int(i+1),int(ev[i,1]),int(ev[i,2]+1),*map(float,s[[7,9,10]])]
                           for i,s in zip(eroded,deleted,strict=True)],
                  diagnostic_columns=DIAG,diagnostics=np.round(z['diagnostics'],7).tolist())
        if upper!=LIMIT:data['upper_mm']=upper
        if cfg.sliding in (3,4,5,6):
            from . import surface,smooth,dense,hull
            model={3:surface,4:smooth,5:dense,6:hull}[cfg.sliding]
            if (file.parent/'variant.txt').read_text().strip()!=model.revision():
                raise ValueError('surface version mismatch')
            data['surface_revision']=model.revision()
            if cfg.sliding==6:
                record=load(file.parent/'guard'/(key+'.json'))
                assert record['inputs']==digest
                hull.validate(record,data['status'],data['diagnostics'][-1][0])
                data['guard']=record
        if cfg.sliding==2:
            from .ring import revision
            if upper==LIMIT and (file.parent/'variant.txt').read_text().strip()!=revision():
                raise ValueError('distributed version mismatch')
            data['ring_revision']=revision()
            from .variants import QT,MORE,signature
            if cfg.case in QT or key.split('-')[-1] in MORE:
                if (file.parent/'params.txt').read_text().strip()!=signature():
                    raise ValueError('additional parameters changed')
                data['params_hash']=signature()
    dest=out/'cases'
    dest.mkdir(exist_ok=True,parents=True)
    # Compact the rectangular arrays; single record per line.
    chunks=[]
    for field,value in data.items():
        chunks.append('  '+json.dumps(field)+': '+(
            '[\n'+',\n'.join('    '+json.dumps(row,separators=(',',':'),allow_nan=False)
                            for row in value)+'\n  ]' if field in ('onset','deleted','diagnostics')
            else json.dumps(value,allow_nan=False)))
    (dest/(key+'.json')).write_text('{\n'+',\n'.join(chunks)+'\n}\n',encoding='utf8',newline='\n')
    with (dest/(key+'.csv')).open('w',encoding='ascii',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(TRACE)
        w.writerows(curve)
    return review(dest/(key+'.json'))


def rolling(series,n):
    c=np.concatenate(([0.],np.cumsum(series)))
    return np.concatenate([np.zeros(n-1),(c[n:]-c[:-n])/n])


def review(file):
    doc=load(file)
    key=doc['case']
    cfg=Config(**doc['config'])
    m,part,_=geometry(cfg.name,cfg.grid)
    assert file.stem==key and doc['cells']==len(part)
    upper=doc.get('upper_mm',LIMIT)
    assert experiment_hash(cfg,upper)==doc['inputs'], key
    if cfg.sliding in (3,4,5,6):
        from . import surface,smooth,dense,hull
        model={3:surface,4:smooth,5:dense,6:hull}[cfg.sliding]
        assert doc['surface_revision']==model.revision()
        if cfg.sliding==6:
            assert doc['guard']['inputs']==doc['inputs']
            hull.validate(doc['guard'],doc['status'],doc['diagnostics'][-1][0])
    if cfg.sliding==2:
        from .ring import revision
        assert doc['ring_revision']==revision()
        from .variants import QT,MORE,signature
        if cfg.case in QT or key.split('-')[-1] in MORE:
            assert doc['params_hash']==signature()
    dt=doc['dt_ms']
    dia=np.array(doc['diagnostics'])
    assert tuple(doc['diagnostic_columns'])==DIAG
    assert np.isfinite(dia).all() and (np.diff(dia[:,0])>0).all()
    assert dia[:,8].min()>.04 and dia[:,9].max()<4.
    assert np.all(np.diff(dia[:,[5,6,7]],axis=0)>=0)
    curve=np.loadtxt(file.with_suffix('.csv'),delimiter=',',skiprows=1)
    head,shoe,F,body,fork=curve.T
    assert np.allclose(head,np.arange(1,len(head)+1)*SIZE)
    assert np.isfinite(curve).all() and F.min()>=0
    assert head[-1]<=upper and travel(dia[-1,0]*dt,cfg)>=head[-1]-1.e-6
    if doc['status']=='travel_limit':
        assert travel(dia[-1,0]*dt,cfg)>=upper and head[-1]>=upper-SIZE
    smo=rolling(F,BASELINE)
    dead=np.zeros(len(part),int)
    init=np.zeros(len(part),int)
    for el,step in doc['onset']:
        assert 0<el<=len(part) and 0<step<=dia[-1,0] and not init[el-1]
        init[el-1]=step
    for el,step,gp,ep,op,eta in doc['deleted']:
        assert 0<el<=len(part) and not dead[el-1] and 1<=gp<=8
        assert 0<init[el-1]<=step<=dia[-1,0] and eta>-(1/3)
        group=PARTS[part[el-1]]
        label=m.design['cheeks' if group in ('left','right') else group][0]
        from .variants import material
        with material(cfg.case):
            uf=metals(cfg.case)[GRADES.index(label),7]
        assert op>=uf-1e-6 and op<=ep*np.cbrt(m.vol[el-1])+.001
        dead[el-1]=step
    for steps,col in [(init,6),(dead,7)]:
        count=np.searchsorted(np.sort(steps[steps>0]),dia[:,0],side='right')
        assert np.array_equal(count,dia[:,col]),(key,col)
    def before(step):
        # Exclude a full raw sample before the event to avoid straddling it.
        return int(np.searchsorted(head,travel(max(0,step-65)*dt,cfg),'right'))-1
    def point(j):
        return dict(head_mm=round(float(head[j]),1),shoe_mm=round(float(shoe[j]),3),
                    foot_N=round(float(smo[j]),1))
    def event(step):
        if step is None:return None
        j=before(step)
        assert j>=BASELINE-1
        return dict(step=int(step),trigger_head_mm=round(float(travel((step-1)*dt,cfg)),4),
                    last_intact_sample=point(j),max_to_event_N=round(float(max(smo[:j+1])),1))
    def first(steps):
        if not steps.any():return None
        step=int(steps[steps>0].min())
        i=int(np.where(steps==step)[0][0])
        return dict(**event(step),element=i+1,part=PARTS[part[i]],
                    xyz_mm=np.round(m.centres[i],3).tolist())
    first_cut=first(dead)
    end=before(first_cut['step']) if first_cut else len(head)-1
    peak=int(np.argmax(smo[:end+1]))
    peakF=smo[peak]
    p10=rolling(F,SUSTAIN)
    r10=rolling(-fork,SUSTAIN)
    after=np.arange(len(head))>=end+SUSTAIN
    quiet=np.flatnonzero(after&(p10<=.5*peakF))
    minimum=int(np.argmin(np.where(after,p10,np.inf))) if after.any() else None
    # Assess the external response and energy regime separately from connectivity.
    h=travel(dia[:,0]*dt,cfg)
    z=int(np.argmin(abs(h-head[peak])))
    pre=(h>=5)&(h<=head[end])
    err=(dia[:,2]+dia[:,3]+dia[:,4]+dia[:,14]-dia[:,5])/np.maximum(1.,dia[:,5])
    k=dia[:,2]/np.maximum(1.,dia[:,3])
    support=rolling(body+fork,BASELINE)
    def tail(j):
        if j is None:return None
        return dict(head_end_mm=float(head[j]),mean_foot_N=round(float(p10[j]),1),
                    mean_output_N=round(float(r10[j]),1),fraction=round(float(p10[j]/peakF),4))
    info=dict(kinetic_internal_peak=round(float(k[z]),6),
              work_error_max_after_5mm=round(float(np.max(abs(err[h>=5]))),7),
              support_imbalance_peak=round(float(abs(support[peak]+peakF)/peakF),5),
              max_gap_to_first_mm=round(float(np.max(dia[pre,10])),5),
              max_axial_to_first_mm=round(float(np.max(dia[pre,16])),4),
              inactive_to_first=int(np.max(dia[pre,12])),
              min_face_cos_to_first=round(float(np.min(dia[pre,15])),5))
    return dict(case=key,name=cfg.name,grid=cfg.grid,offset=cfg.offset,
                peak=point(peak),onset=first(init),first_loss=first_cut,
                paths={name:event(step) for name,step in paths(cfg,dead).items()},
                half_load_10mm=tail(int(quiet[0]) if len(quiet) else None),
                lowest_10mm=tail(minimum),cut_count=int(np.count_nonzero(dead)),
                end_head_mm=float(head[-1]),status=doc['status'],checks=info)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',type=Path,default=FOLDER)
    parser.add_argument('--out',type=Path,default=RESULT)
    args=parser.parse_args()
    rows=[]
    for file in sorted(args.input.glob('*.npz')):
        if file.stem.endswith(('-frames','.tmp')):continue
        rec=export(file,args.out)
        rows.append(rec)
        print(file.stem,rec['peak']['foot_N'],rec['cut_count'],rec['status'],
              [k for k,v in rec['paths'].items() if v])
    if not rows:raise ValueError('No runs')
    dump(args.out/'summary.json',rows)
