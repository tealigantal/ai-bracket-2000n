"""Publish and re-read the direct-force trials, independently of displacement tests."""
import argparse
import csv
from dataclasses import asdict
import io
import json

import numpy as np

from bench import OFFICIAL
from . import hull,unload
from .cinema import array
from .evidence import DIAG,load,dump
from .faces import separate
from .force_ramp import WORK,ROOT,signature,LIMIT
from .contact_refresh import PROFILES,CROSS
from .model import PARTS
from .payload import pack
from .ramp_balance import balance,validate_centroid
from .spacing import separation
from .topology import geometry,paths

FOLDER=ROOT/'cases'
HEAD=DIAG+('end_command_N','mean_foot_N','mean_body_N','mean_fork_N','min_shoe_mm','max_shoe_mm','end_ms')
NUMERIC=('contact_search','numerical_limit')
LEVELS=(500,1500,2000,5000,10000,12000,14000,15000,15500,15800,16000,16500)


def limit_field(prg):
    return f"first_{int(getattr(prg,'travel_mm',LIMIT))}_step"


def write(path,folder=FOLDER,profiles=PROFILES):
    with np.load(path,allow_pickle=False) as z:
        name,profile=z['name'].item(),z['profile'].item()
        prg=profiles[profile]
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
            dt_ms=dt,**{limit_field(prg):z['first_limit'].item()},max_command_error_N=z['max_error'].item(),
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
    folder.mkdir(exist_ok=True,parents=True)
    dump(folder/(key+'.json'),record)
    with (folder/(key+'.csv')).open('w',encoding='ascii',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(HEAD)
        writer.writerows(np.round(matrix,9).tolist())


def accepted_end(rows,d,prg):
    """Use the last fully observed forward-facing position if a geometric guard trips.

    The travel limit is checked every increment. Orientation, detached patch
    and lever position are only checked at the end of each complete batch.
    """
    dt=d['dt_ms']
    hit=d[limit_field(prg)]
    final=int(rows[-1,0])
    cutoff=min(final,hit+1 if hit>0 else final,int(np.floor(prg.end()/dt))+1)
    tstop=min(prg.end(),(hit if hit>0 else final)*dt)
    if d['status'] in ('face_turned','patch_lost','crossed_fork'):
        assert len(rows)>=2
        previous=int(rows[-2,0])
        cutoff=min(cutoff,previous)
        tstop=min(tstop,previous*dt)
    return tstop,cutoff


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
    return proof,balance(m,rows,it,u,d['dt_ms'],prg.config(d['name']).visc,
                         accepted_end(rows,d,prg)[0])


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
    # batch's measured min/max. Increasing and decreasing segments are
    # separated by a plateau much longer than a batch. Reverse bounds
    # on the falling branch, where the force increments have negative sign.
    end=rows[:,19]
    change=np.diff(end,prepend=0)
    a=rows[:,1]*end-rows[:,5]
    if isinstance(prg,unload.Release):
        rising=rows[:,25]<=prg.turn()
        assert np.all(change[rising]>=-1.e-8) and np.all(change[~rising]<=1.e-8)
        assert n*dt<prg.hold and np.all(end[rows[:,25]>=prg.zero()]==0.)
    else:assert np.min(change)>=-1.e-8
    low=rows[:,23]*change
    high=rows[:,24]*change
    assert np.all(a>=np.cumsum(np.minimum(low,high))-2.)
    assert np.all(a<=np.cumsum(np.maximum(low,high))+2.)


def same_ramp(path,d,rows,prg):
    """Check the *recorded* common history up to, but not beyond, the plateau."""
    if prg.hold!=60:return None
    releasing=isinstance(prg,unload.Release)
    origin=unload.REFERENCE if releasing else CROSS.get(d['profile'],'rise')
    base=path.with_name(d['name']+'-'+origin+'.json')
    if not base.is_file() and not releasing and d['profile'] not in CROSS:return None
    before=load(base)
    assert before['name']==d['name'] and before['profile']==origin
    assert prg.rate==PROFILES[origin].rate and prg.config(d['name'])==PROFILES[origin].config(d['name'])
    assert before['dt_ms']==d['dt_ms']
    curve=np.loadtxt(base.with_suffix('.csv'),delimiter=',',skiprows=1,ndmin=2)
    through=prg.turn() if releasing else prg.end()-prg.hold
    n=min(len(curve),int(np.sum(rows[:,25]<=through)))
    assert n>0
    common=rows[:n]
    reference=curve[:n]
    deterministic=np.r_[0:21,23:26]
    # Support reactions are reduced by atomic floating-point summation.
    # They are diagnostic only. Measure any resulting roundoff separately.
    np.testing.assert_array_equal(common[:,deterministic],reference[:,deterministic])
    maximum=np.max(np.abs(common[:,21:23]-reference[:,21:23]),axis=0)
    end=int(common[-1,0])
    for v in ('onset','losses'):
        sub=lambda a:[e for e in a[v] if e[1]<=end]
        assert sub(d)==sub(before)
    return dict(reference=before['case'],batches=n,through_ms=float(common[-1,25]),
                through_step=end,matched_columns=len(deterministic),
                max_body_difference_N=round(float(maximum[0]),9),
                max_fork_difference_N=round(float(maximum[1]),9))


def recovery(rows,prg,status):
    """Finite-time set and motion, without identifying a static equilibrium."""
    if not isinstance(prg,unload.Release) or status!='time':return None
    t=rows[:,25]
    assert t[-1]>=prg.end() and prg.end()-prg.zero()>=20.
    left,right=prg.end()-20.,prg.end()
    tail=(t>=left)&(t<=right)
    free=(t>=prg.zero())&(t<=right)
    assert np.any(tail) and np.all(rows[free,19]==0.) and np.all(rows[tail,20]==0.)
    # Include non-grid-aligned observation times by linear interpolation.
    tt=np.r_[left,t[(t>left)&(t<right)],right]
    x=np.interp(tt,t,rows[:,1])
    def sample(when,col):return float(np.interp(when,t,rows[:,col]))
    avg=np.sum(np.diff(tt)*.5*(x[1:]+x[:-1]))/(right-left)
    zmax=max(float(np.max(rows[t<=right,1])),float(x[-1]))
    kinetic=np.interp(tt,t,rows[:,2])
    return dict(unload_ms=prg.turn(),zero_ms=prg.zero(),rest_ms=prg.rest,
                before_unload_mm=round(sample(prg.turn(),1),6),
                at_zero_mm=round(sample(prg.zero(),1),6),peak_batch_mm=round(zmax,6),
                work_returned_J=round((sample(prg.turn(),5)-sample(prg.zero(),5))*.001,6),
                tail_interval_ms=[left,right],tail_mean_mm=round(float(avg),6),
                tail_range_mm=round(float(np.ptp(x)),6),tail_peak_kinetic_mJ=round(float(kinetic.max()),7),
                end_mm=round(float(x[-1]),6),recovered_mm=round(sample(prg.turn(),1)-float(avg),6),
                force_free_steps=int(tail.sum()*rows[0,0]))


def elastic_reference():
    """Check signed work and tail extraction on an exactly reversible test spring."""
    p=unload.LAW
    dt=1./256
    n=64
    t=np.arange(0,p.end()+dt/2,dt)
    f=p.target(t)
    end=np.arange(n,len(t),n)
    # k = 1000 N/mm. At 14 kN the exact energy is 98 J.
    x=f/1000
    u=np.zeros((len(end),len(HEAD)))
    u[:,0]=end
    u[:,1]=x[end]
    u[:,5]=.5*f[end]*x[end]
    u[:,19]=f[end]
    u[:,20]=f[:-1].reshape(-1,n).mean(1)
    u[:,23]=np.minimum(x[end-n],x[end])
    u[:,24]=np.maximum(x[end-n],x[end])
    u[:,25]=t[end]
    accepted_forces(p,dt,u)
    a=recovery(u,p,'time')
    assert a['before_unload_mm']==14. and a['work_returned_J']==98.
    assert not a['at_zero_mm'] and not a['tail_mean_mm'] and not a['tail_range_mm']
    assert a['recovered_mm']==14. and recovery(u,p,'stroke') is None
    # A known 2 mm offset and four cycles of unit sinusoidal motion must
    # give the right mean and range without assuming the last sample is static.
    ts=u[:,25]
    u[:,1]+=np.where(ts>=p.zero(),2.+np.sin(2.*np.pi*(ts-p.zero())/5.),0.)
    b=recovery(u,p,'time')
    assert b['tail_mean_mm']==2. and b['tail_range_mm']==2. and b['recovered_mm']==12.


def review(path,profiles=PROFILES):
    d=load(path)
    assert d['name'] in OFFICIAL and path.stem==d['case']==d['name']+'-'+d['profile']
    name=d['name']
    prg=profiles[d['profile']]
    travel=getattr(prg,'travel_mm',LIMIT)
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
    assert np.all(rows[:-1,24]<travel) and np.all(rows[:-1,25]<prg.end()+1.e-8)
    assert np.all(rows[:-1,15]>0) and not rows[:-1,13].any()
    assert np.all(300+rows[:-1,17]>75)
    limit=d[limit_field(prg)]
    if limit>0:
        assert last-rows[0,0]<=limit<=last and rows[-1,24]>=travel
    else:assert limit==-1 and rows[-1,24]<travel
    if status=='stroke':assert limit>0
    if status=='time':assert rows[-1,25]>=prg.end()-1.e-8 and rows[-1,19]==float(prg.target(prg.end()))
    if status=='face_turned':assert rows[-1,15]<=0
    if status=='crossed_fork':assert 300+rows[-1,17]<=75
    if status=='patch_lost':assert rows[-1,13]>0
    tstop,cutoff=accepted_end(rows,d,prg)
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
    proof,mechanics=images(d,m,part,prg,dead,rows)
    valid=np.where(dead<=cutoff,dead,0)
    links=paths(cfg,valid)
    faces=separate(name,prg.grid,prg.offset,valid)
    for key,value in links.items():
        if value is not None:assert faces[key] and faces[key]<=value
    if status in ('arm_span','shoe_free'):assert paths(cfg,dead)[status]
    completed=np.flatnonzero(rows[:,0]*dt<=tstop+1.e-9)
    # mm/ms is numerically m/s. Do not let the last overrun batch affect
    # the reported speeds, forces, or kinetic ratios at the stop.
    speed=np.diff(rows[:,1],prepend=0)/(rows[0,0]*dt)
    def kinematics(j):
        return dict(step=int(rows[j,0]),time_ms=round(float(rows[j,0])*dt,6),
                    shoe_mm=round(float(rows[j,1]),5),speed_m_s=round(float(speed[j]),5),
                    external_work_J=round(float(rows[j,5])*.001,5),
                    kinetic_J=round(float(rows[j,2])*.001,5),
                    kinetic_over_internal=round(float(rows[j,2]/max(rows[j,3],.001)),7))
    def event(k):
        if not k:return None
        u,cmd=changes[k]
        j=np.flatnonzero(rows[:,0]<k)[-1]
        return dict(step=int(k),time_ms=round((k-1)*dt,6),force_N=round(cmd,3),shoe_mm=round(u,5),
                    preceding_batch=kinematics(j))
    first=int(valid[valid>0].min()) if valid.any() else None
    j=completed[rows[completed,0]<first][-1] if first else completed[-1]
    ratio=lambda a,b:round(float(a/max(abs(b),.001)),7)
    rising_end=min(tstop,prg.turn()) if isinstance(prg,unload.Release) else tstop
    threshold=min(prg.cap,prg.target(min((cutoff-1)*dt,rising_end)))
    loss_part=sorted({PARTS[part[i]] for i in np.where(valid==first)[0]}) if first else []
    damage=None
    starts=init[(init>0)&(init<=cutoff)]
    if len(starts):
        k=int(np.min(starts))
        damage=dict(step=k,time_ms=round((k-1)*dt,6),
                    force_N=round(float(prg.target((k-1)*dt)),3),
                    parts=sorted({PARTS[int(v)] for v in part[init==k]}))
    if first:assert damage and damage['step']<=first
    # Record the first rising crossing of each force level, before any hold.
    # Invert the analytical command so a plateau never picks the final state.
    levels=[]
    disp2=None
    ordered=sorted(set(LEVELS)|({prg.cap} if prg.hold==60 else set()))
    for value in ordered:
        if value>threshold+1.e-6:continue
        lo,hi=0.,rising_end
        for _ in range(50):
            mid=.5*(lo+hi)
            if prg.target(mid)<value:lo=mid
            else:hi=mid
        assert abs(prg.target(hi)-value)<1.e-5
        z=round(float(np.interp(hi,rows[:,25],rows[:,1])),6)
        step=hi/dt+1.
        assert rows[0,25]<hi
        if value==2000:disp2=z
        def hit(k):return k is not None and k<=step+1.e-7
        stage=('arm_span' if hit(links['arm_span']) else 'shoe_free' if hit(links['shoe_free'])
               else 'one_side' if hit(links['negative_z']) or hit(links['positive_z'])
               else 'lost' if hit(first) else 'softening' if damage and hit(damage['step'])
               else 'before_damage')
        levels.append(dict(force_N=value,time_ms=round(hi,6),shoe_mm=z,stage=stage))
    return dict(case=d['case'],status=status,profile=d['profile'],name=name,
       grid=cfg.grid,offset_mm=cfg.offset,rate_N_ms=prg.rate,cap_N=prg.cap,hold_ms=prg.hold,
       numerically_censored=status in NUMERIC,accepted_to_step=int(cutoff),observed_N=round(float(threshold),3),
       at_2000_mm=disp2,levels=levels,first_damage=damage,deleted=int(np.sum(valid>0)),first_parts=loss_part,first_loss=event(first),
       paths={k:event(v) for k,v in links.items()},faces={k:event(v) for k,v in faces.items()},
       last_complete_batch_before_loss_or_stop=int(rows[j,0]),
       kinetic_over_internal=ratio(rows[j,2],rows[j,3]),
       end_energy_error_over_work=ratio(rows[-1,2:5].sum()-rows[-1,5],rows[-1,5]),
       accepted_until_ms=round(tstop,8),last_complete=kinematics(completed[-1]),
       max_batch_speed_m_s=round(float(np.max(speed[completed])),5),
       raw_last_batch_shoe_mm=round(float(rows[-1,1]),4),raw_last_batch_ms=round(last*dt,6),
       spacing_columns=['step','pivot_lower_mm','output_lower_mm'],spacing_mm=proof,momentum=mechanics,
       common_ramp=same_ramp(path,d,rows,prg) if travel==LIMIT else None,
       **({'unload':recovery(rows,prg,status)} if isinstance(prg,unload.Release) else {}))


def summary(records):
    out=io.StringIO()
    w=csv.writer(out,lineterminator='\n')
    events=('first_loss','negative_z','positive_z','arm_span','shoe_free','pivot_pin','output_pin')
    keys=('case','status','grid','rate_N_ms','offset_mm','cap_N','hold_ms','observed_N','deleted',
          'at_2000_mm','accepted_until_ms','max_batch_speed_m_s','kinetic_over_internal','end_energy_error_over_work','numerically_censored')
    labels=['force_N','time_ms','shoe_mm']
    w.writerow([*keys,'first_damage_force_N','first_damage_time_ms',*[k+'_'+field for k in events for field in labels]])
    for r in records:
        items=[r['first_loss']]+[r['paths'][k] for k in events[1:]]
        damage=r['first_damage']
        w.writerow([*[r[k] for k in keys],*[damage[k] if damage else '' for k in labels[:2]],
                    *[e[field] if e is not None else '' for e in items for field in labels]])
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
    if any(r['profile']==unload.KEY for r in rows):
        doc=load(WORK/'unload-check.json')
        unload.verify_actuator(doc)
        dump(ROOT/'unload-check.json',doc)
    basic={r['case'] for r in rows}
    if all(n+'-'+p in basic for n in OFFICIAL for p in ('hold14','hold15')):
        from .plateau import save as save_holds
        save_holds()
    print('Published',len(rows),'prescribed-force cases')


def verify():
    validate_centroid()
    elastic_reference()
    files=sorted(FOLDER.glob('*.json'))
    assert files and {p.stem for p in files}=={p.stem for p in FOLDER.glob('*.csv')}
    rows=[review(p) for p in files]
    if (ROOT/'unload-check.json').exists() or any(r['profile']==unload.KEY for r in rows):
        unload.verify_actuator(load(ROOT/'unload-check.json'))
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
