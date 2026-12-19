"""Publish and re-read the direct-force trials, independently of displacement tests."""
import argparse
import csv
from dataclasses import asdict
import io
import json

import numpy as np

from bench import OFFICIAL
from . import hull
from .cinema import array
from .evidence import DIAG,load,dump
from .faces import separate
from .force_ramp import PROFILES,WORK,ROOT,signature,LIMIT
from .model import PARTS
from .payload import pack
from .spacing import separation
from .topology import geometry,paths

FOLDER=ROOT/'cases'
HEAD=DIAG+('end_command_N','mean_foot_N','mean_body_N','mean_fork_N','min_shoe_mm','max_shoe_mm','end_ms')
NUMERIC=('contact_search','numerical_limit')


def write(path):
    with np.load(path,allow_pickle=False) as z:
        name,profile=z['name'].item(),z['profile'].item()
        prg=PROFILES[profile]
        key=name+'-'+profile
        assert path.stem==key and name in OFFICIAL
        assert z['inputs'].item()==signature(prg,name)
        dt=z['dt'].item()
        rows=z['diagnostics']
        matrix=np.column_stack([rows,z['measured'],rows[:,0]*dt])
        ev=z['event']
        assert not ev[:,3].any()
        selected=np.flatnonzero(ev[:,1])
        cut=z['cut_state']
        if len(cut):assert np.all(cut[:,11]==1)
        steps=z['steps']
        positions=np.rint(z['u'].astype(float)*100).astype(np.int64)
        delta=np.diff(positions,axis=0,prepend=np.zeros_like(positions[:1]))
        code='<i2' if np.max(np.abs(delta))<32767 else '<i4'
        record=dict(case=key,name=name,profile=profile,law=asdict(prg),inputs=signature(prg,name),
            status=z['stop'].item(),issue=json.loads(z['issue'].item()),
            dt_ms=dt,first_160_step=z['first_limit'].item(),max_command_error_N=z['max_error'].item(),
            guard=json.loads(z['guard'].item()),cells=len(ev),
            onset_columns=['cell_1based','step'],
            onset=[[int(i+1),int(ev[i,0])] for i in np.flatnonzero(ev[:,0])],
            loss_columns=['cell_1based','step','gauss_1based','ep','opening_mm','eta'],
            losses=[[int(i+1),int(ev[i,1]),int(ev[i,2]+1),*map(float,s[[7,9,10]])]
                    for i,s in zip(selected,cut,strict=True)],
            change_columns=['step','shoe_mm','applied_N'],
            changes=[[int(k),float(u),float(f)] for k,u,f in z['changes']],
            snapshot_steps=[int(k) for k in steps],delta_unit_mm=.01,delta_dtype=code,
            delta_xyz=pack(delta.astype(code)))
    FOLDER.mkdir(exist_ok=True,parents=True)
    dump(FOLDER/(key+'.json'),record)
    with (FOLDER/(key+'.csv')).open('w',encoding='ascii',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(HEAD)
        writer.writerows(np.round(matrix,9).tolist())


def images(d,m,part,prg,dead,rows):
    steps=d['snapshot_steps']
    assert steps==sorted(set(steps)) and steps[-1]==int(rows[-1,0])
    it=np.searchsorted(rows[:,0],steps)
    assert np.array_equal(rows[it,0],steps)
    assert set(rows[np.diff(rows[:,7],prepend=0)>0,0])<=set(steps)
    assert d['delta_unit_mm']==.01 and d['delta_dtype'] in ('<i2','<i4')
    u=array(d['delta_xyz'],d['delta_dtype']).reshape(len(steps),len(m.xyz),3).cumsum(0)*.01
    w=m.weights(prg.offset)
    sample=u[:,np.array(list(w))-1].transpose(0,2,1)@np.array(list(w.values()))
    np.testing.assert_allclose(sample,rows[it][:,[17,18,1]],rtol=0,atol=.00502)
    assert not u[:,np.r_[m.bounds['left'],m.bounds['right']]-1].any()
    assert not u[:,np.array(m.bounds['fork'])-1,2].any()
    proof=[]
    for step,y in zip(steps,u,strict=True):
        x=m.xyz+y
        live=(dead==0)|(dead>step)
        metal=x[m.cells[live&(part<=1)]]
        gaps=[separation(metal,x[m.cells[live&(part==j)]]) for j in (4,5)]
        proof.append([step,*gaps])
    return proof


def accepted_forces(prg,dt,rows):
    # Check batch means with the analytic values at all sample times. Bound
    # memory independently of the number of increments in the complete trial.
    n=int(rows[0,0])
    assert n%64==0 and np.array_equal(np.arange(1,len(rows)+1)*n,rows[:,0])
    np.testing.assert_allclose(rows[:,25],rows[:,0]*dt,atol=1.e-8,rtol=0)
    np.testing.assert_allclose(rows[:,19],prg.target(rows[:,0]*dt),atol=.00001,rtol=0)
    assert rows[:,20].min()>=0 and rows[:,20].max()<=prg.cap+.002
    for i in range(0,len(rows),32):
        q=rows[i:i+32]
        t=(q[:,0,None]+np.arange(-n,0))*dt
        mean=prg.target(t).mean(axis=1)
        np.testing.assert_allclose(q[:,20],mean,rtol=0,atol=.00111)
    assert np.all(rows[:,23]<=rows[:,1]+1.e-6) and np.all(rows[:,24]>=rows[:,1]-1.e-6)
    # Bound the true work from integration by parts, enclosing u in each
    # batch's measured min/max. Command force is monotone even on a hold.
    end=rows[:,19]
    change=np.diff(end,prepend=0)
    a=rows[:,1]*end-rows[:,5]
    assert np.min(change)>=-1.e-8
    assert np.all(a>=np.cumsum(rows[:,23]*change)-2.)
    assert np.all(a<=np.cumsum(rows[:,24]*change)+2.)


def review(path):
    d=load(path)
    assert d['name'] in OFFICIAL and path.stem==d['case']==d['name']+'-'+d['profile']
    name=d['name']
    prg=PROFILES[d['profile']]
    cfg=prg.config(name)
    assert d['law']==asdict(prg) and signature(prg,name)==d['inputs']==d['guard']['inputs']
    m,part,_=geometry(name,prg.grid)
    assert d['cells']==len(m.cells)
    with path.with_suffix('.csv').open(encoding='ascii') as f:
        assert tuple(next(csv.reader(f)))==HEAD
        rows=np.loadtxt(f,delimiter=',',ndmin=2)
    dt=d['dt_ms']
    assert np.isfinite(rows).all() and rows.shape[1]==len(HEAD)
    assert dt>0 and rows[:,8].min()>.04 and rows[:,9].max()<4
    assert not rows[:,14].any() and d['max_command_error_N']<.0011
    accepted_forces(prg,dt,rows)
    status=d['status']
    last=int(rows[-1,0])
    assert status in (*NUMERIC,'stroke','time','crossed_fork','arm_span','shoe_free','face_turned','patch_lost')
    hull.validate(d['guard'],status,last)
    assert np.all(rows[:-1,24]<LIMIT) and np.all(rows[:-1,25]<prg.end()+1.e-8)
    assert np.all(rows[:-1,15]>0) and not rows[:-1,13].any()
    assert np.all(300+rows[:-1,17]>75)
    limit=d['first_160_step']
    if limit>0:
        assert last-rows[0,0]<=limit<=last and rows[-1,24]>=LIMIT
    else:assert limit==-1 and rows[-1,24]<LIMIT
    if status=='stroke':assert limit>0
    if status=='time':assert rows[-1,25]>=prg.end()-1.e-8 and rows[-1,19]==prg.cap
    if status=='face_turned':assert rows[-1,15]<=0
    if status=='crossed_fork':assert 300+rows[-1,17]<=0
    if status=='patch_lost':assert rows[-1,13]>0
    cutoff=min(last,limit+1 if limit>0 else last,int(np.floor(prg.end()/dt))+1)
    init=np.zeros(len(m.cells),int)
    dead=init.copy()
    for i,k in d['onset']:
        assert 0<i<=len(init) and not init[i-1] and 0<k<=last
        init[i-1]=k
    for i,k,gp,ep,op,eta in d['losses']:
        assert 0<i<=len(dead) and not dead[i-1] and 0<init[i-1]<=k<=last
        assert 1<=gp<=8 and ep>0 and op>0 and np.isfinite(eta)
        dead[i-1]=k
    for a,c in [(init,6),(dead,7)]:
        assert np.array_equal(np.searchsorted(np.sort(a[a>0]),rows[:,0],side='right'),rows[:,c])
    changes={k:[u,f] for k,u,f in d['changes']}
    assert len(changes)==len(d['changes']) and list(changes)==sorted(set(dead)-{0})
    for k,(u,force) in changes.items():
        assert abs(prg.target((k-1)*dt)-force)<.00111
        j=np.searchsorted(rows[:,0],k)
        assert rows[j,23]-.000025<=u<=rows[j,24]+.000025
    proof=images(d,m,part,prg,dead,rows)
    valid=np.where(dead<=cutoff,dead,0)
    links=paths(cfg,valid)
    faces=separate(name,prg.grid,prg.offset,valid)
    for key,value in links.items():
        if value is not None:assert faces[key] and faces[key]<=value
    if status in ('arm_span','shoe_free'):assert paths(cfg,dead)[status]
    def event(k):
        if not k:return None
        u,cmd=changes[k]
        return dict(step=int(k),time_ms=round((k-1)*dt,6),force_N=round(cmd,3),shoe_mm=round(u,5))
    first=int(valid[valid>0].min()) if valid.any() else None
    before=rows[:,0]<first if first else rows[:,0]<=cutoff
    j=np.where(before)[0][-1]
    ratio=lambda a,b:round(float(a/max(abs(b),.001)),7)
    threshold=min(prg.cap,prg.target((cutoff-1)*dt))
    loss_part=sorted({PARTS[part[i]] for i in np.where(valid==first)[0]}) if first else []
    good=rows[:,19]>=2000
    disp2=None
    if good.any():disp2=round(float(np.interp(2000,rows[:,19],rows[:,1])),6)
    return dict(case=d['case'],status=status,profile=d['profile'],name=name,
       grid=cfg.grid,offset_mm=cfg.offset,rate_N_ms=prg.rate,cap_N=prg.cap,hold_ms=prg.hold,
       numerically_censored=status in NUMERIC,accepted_to_step=int(cutoff),observed_N=round(float(threshold),3),
       at_2000_mm=disp2,deleted=int(np.sum(valid>0)),first_parts=loss_part,first_loss=event(first),
       paths={k:event(v) for k,v in links.items()},faces={k:event(v) for k,v in faces.items()},
       last_complete_batch_before_loss_or_stop=int(rows[j,0]),
       kinetic_over_internal=ratio(rows[j,2],rows[j,3]),
       end_energy_error_over_work=ratio(rows[-1,2:5].sum()-rows[-1,5],rows[-1,5]),
       end_shoe_mm=round(float(rows[-1,1]),4),end_ms=round(last*dt,6),
       spacing_columns=['step','pivot_lower_mm','output_lower_mm'],spacing_mm=proof)


def summary(records):
    out=io.StringIO()
    w=csv.writer(out,lineterminator='\n')
    events=('first_loss','negative_z','positive_z','arm_span','shoe_free','pivot_pin','output_pin')
    keys=('case','status','grid','rate_N_ms','offset_mm','cap_N','hold_ms','observed_N','deleted',
          'at_2000_mm','kinetic_over_internal','end_energy_error_over_work','numerically_censored')
    labels=['force_N','time_ms','shoe_mm']
    w.writerow([*keys,*[k+'_'+field for k in events for field in labels]])
    for r in records:
        items=[r['first_loss']]+[r['paths'][k] for k in events[1:]]
        w.writerow([*[r[k] for k in keys],*[e[field] if e is not None else '' for e in items for field in labels]])
    return out.getvalue()


def publish():
    for path in sorted(WORK.glob('*.npz')):
        if not path.name.endswith('.partial.npz'):write(path)
    rows=[review(path) for path in sorted(FOLDER.glob('*.json'))]
    assert rows
    dump(ROOT/'summary.json',rows)
    (ROOT/'events.csv').write_text(summary(rows),encoding='ascii',newline='\n')
    from .ramp_guide import save
    save()
    print('Published',len(rows),'prescribed-force cases')


def verify():
    files=sorted(FOLDER.glob('*.json'))
    assert files and {p.stem for p in files}=={p.stem for p in FOLDER.glob('*.csv')}
    rows=[review(p) for p in files]
    assert rows==load(ROOT/'summary.json')
    assert summary(rows)==(ROOT/'events.csv').read_text(encoding='ascii')
    from .ramp_guide import verify as check_guide
    check_guide()
    print('Verified',len(rows),'direct force histories and',sum(len(r['spacing_mm']) for r in rows),'3D states')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    opt=cli.parse_args()
    if opt.write:publish()
    verify()
