"""Compact public evidence. Run offline with --verify to audit exported CSV and events."""
import argparse
import csv
from dataclasses import asdict
from pathlib import Path
import json
import numpy as np

from bench import OFFICIAL,write,read
from design import BUSH
from . import hull
from . import pin_frames
from .force_ramp import WORK,ROOT,PROFILES,signature,LIMIT
from .evidence import DIAG
from .faces import separate
from .model import PARTS,GRADES,SIDE,metals,parts,nodal_mass
from .topology import geometry,paths,failure_step

HEAD=DIAG+('end_command_N','mean_foot_N','mean_body_N','mean_fork_N','min_shoe_mm','max_shoe_mm','end_ms')
RUNS=('coarse','proof1','rise','proof2')
CONTROLS=('poly_combo','poly_arm','poly_cheeks','poly_pad','reference')


def export(path):
    key=path.stem
    with np.load(path,allow_pickle=False) as raw:
        name,profile=raw['name'].item(),raw['profile'].item()
        prg=PROFILES[profile]
        assert key==name+'-'+profile and signature(prg,name)==raw['inputs'].item()
        m,part,_=geometry(name,prg.grid)
        density=nodal_mass(m,parts(m)[1]).astype(np.float32).astype(float)
        density[np.array(m.bounds['left']+m.bounds['right']+m.bounds['fork'])-1]=0.
        dt=raw['dt'].item()
        ev=raw['event']
        un,cut=ev[:,0],ev[:,1]
        assert not ev[:,3].any() and len(m.cells)==len(ev)
        selected=np.flatnonzero(cut)
        state=raw['cut_state']
        assert (state[:,11]==1).all()
        rows=raw['diagnostics']
        trace=np.column_stack([rows,raw['measured'],rows[:,0]*dt])
        idx=np.searchsorted(rows[:,0],raw['steps'])
        shots=raw['u'].astype(float)
        np.testing.assert_array_equal(rows[idx,0],raw['steps'])
        weights=m.weights(prg.offset)
        patch=shots[:,np.array(list(weights))-1].transpose(0,2,1)@np.array(list(weights.values()))
        np.testing.assert_allclose(patch,rows[idx][:,[17,18,1]],rtol=0,atol=.00004)
        assert not shots[:,np.array(m.bounds['left']+m.bounds['right'])-1].any()
        assert not shots[:,np.array(m.bounds['fork'])-1,2].any()
        cent=shots[:,:,2]@density/density.sum()
        doc=dict(name=name,profile=profile,law=asdict(prg),inputs=signature(prg,name),
                 cells=len(ev),status=raw['stop'].item(),issue=json.loads(raw['issue'].item()),
                 solve_seconds=raw['solve_seconds'].item(),dt_ms=dt,first_limit=raw['first_limit'].item(),
                 max_command_error_N=raw['max_error'].item(),guard=json.loads(raw['guard'].item()),
                 centroid_step_z_mm=[[int(k),float(x)] for k,x in zip(raw['steps'],cent,strict=True)],
                 initiation_cell_step=[[int(i+1),int(un[i])] for i in np.flatnonzero(un)],
                 loss_columns=['cell_1based','step','gauss_1based','ep','opening_mm','eta'],
                 losses=[[int(i+1),int(cut[i]),int(ev[i,2]+1),*map(float,v[[7,9,10]])]
                         for i,v in zip(selected,state,strict=True)],
                 changes_step_mm_N=[[int(k),float(u),float(f)] for k,u,f in raw['changes']])
    ROOT.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(ROOT/(key+'.npz'),steps=rows[idx,0].astype(np.int64),
                        displacement_um=np.rint(shots/pin_frames.UNIT).astype(np.int32))
    with (ROOT/(key+'.csv')).open('w',encoding='ascii',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(HEAD)
        out.writerows(trace.tolist())
    write(ROOT/(key+'.json'),doc)


def extra_paths(m,part,dead,offset):
    # A path is only evidence of connectivity; it need not carry compressive load.
    x,y,z=m.xyz.T
    def bore(key,x0):
        r=m.design[key][1]/2+BUSH
        return abs(np.hypot(x-x0,z)-r)<1e-6
    patch=np.zeros(len(x),bool)
    patch[np.array(list(m.weights(offset)))-1]=True
    tests={
        'patch_to_output_bore':(part<=1,patch,bore('output',75)),
        'patch_to_pivot_bore':(part<=1,patch,bore('pivot',0)),
        'left_base_to_eye':(part==2,x==-100,bore('pivot',0)),
        'right_base_to_eye':(part==3,x==-100,bore('pivot',0)),
    }
    return {k:failure_step(m,dead,*v) for k,v in tests.items()}


def check_forces(rows,dt,prg):
    n=int(rows[0,0])
    assert n%64==0 and np.array_equal(rows[:,0],np.arange(1,len(rows)+1)*n)
    np.testing.assert_allclose(rows[:,25],rows[:,0]*dt,atol=1.e-9,rtol=0)
    np.testing.assert_allclose(rows[:,19],prg.target(rows[:,25]),atol=.00001,rtol=0)
    for i in range(0,len(rows),32):
        q=rows[i:i+32]
        mean=prg.target((q[:,0,None]+np.arange(-n,0))*dt).mean(axis=1)
        np.testing.assert_allclose(q[:,20],mean,rtol=0,atol=.00111)
    assert np.all(rows[:,23]<=rows[:,1]+1.e-6) and np.all(rows[:,24]>=rows[:,1]-1.e-6)
    # F du = F u – integral(u dF). Bounds use the stored extreme travels in every batch.
    delta=np.diff(rows[:,19],prepend=0)
    actual=rows[:,19]*rows[:,1]-rows[:,5]
    assert delta.min()>=-1.e-8
    assert np.all(actual>=np.cumsum(rows[:,23]*delta)-2)
    assert np.all(actual<=np.cumsum(rows[:,24]*delta)+2)


def verify(key):
    data=read(ROOT/(key+'.json'))
    name,profile=data['name'],data['profile']
    prg=PROFILES[profile]
    cfg=prg.config(name)
    assert key==name+'-'+profile and name in OFFICIAL+CONTROLS
    assert data['law']==asdict(prg)
    assert signature(prg,name)==data['inputs']==data['guard']['inputs']
    m,part,_=geometry(name,prg.grid)
    n=len(m.cells)
    assert n==data['cells']
    with (ROOT/(key+'.csv')).open(encoding='ascii') as f:
        assert tuple(next(csv.reader(f)))==HEAD
        rows=np.loadtxt(f,delimiter=',',ndmin=2)
    assert rows.shape[1]==len(HEAD) and np.isfinite(rows).all()
    assert rows[:,8].min()>.04 and rows[:,9].max()<4 and not rows[:,14].any()
    dt=data['dt_ms']
    assert 0<dt and data['max_command_error_N']<.0011
    check_forces(rows,dt,prg)
    status=data['status']
    num=status in ('contact_search','numerical_limit')
    last=int(rows[-1,0])
    hull.validate(data['guard'],status,last)
    assert num or status in ('stroke','time','arm_span','shoe_free','patch_lost','face_turned','crossed_fork')
    assert (rows[:-1,24]<LIMIT).all() and (rows[:-1,25]<prg.end()+1.e-8).all()
    limit=data['first_limit']
    assert (limit>0)==bool(rows[-1,24]>=LIMIT)
    if status=='time':assert rows[-1,25]>=prg.end()-1e-8
    if status=='stroke':assert 0<limit<=last
    init=np.zeros(n,int)
    dead=init.copy()
    for i,k in data['initiation_cell_step']:
        assert 1<=i<=n and not init[i-1] and 0<k<=last
        init[i-1]=k
    for i,k,gp,ep,op,eta in data['losses']:
        assert 1<=i<=n and not dead[i-1] and 0<init[i-1]<=k<=last
        piece=PARTS[part[i-1]]
        mat=m.design[SIDE.get(piece,piece)][0]
        uf=metals(cfg.case)[GRADES.index(mat),7]
        assert 1<=gp<=8 and ep>0 and op>=uf-1e-6 and np.isfinite(eta)
        dead[i-1]=k
    for a,c in [(init,6),(dead,7)]:
        np.testing.assert_array_equal(np.searchsorted(np.sort(a[a>0]),rows[:,0],side='right'),rows[:,c])
    changes={k:(u,f) for k,u,f in data['changes_step_mm_N']}
    assert list(changes)==sorted(set(dead)-{0})
    for k,(u,force) in changes.items():
        assert abs(prg.target((k-1)*dt)-force)<.00111
        j=np.searchsorted(rows[:,0],k)
        assert rows[j,23]-.000025<=u<=rows[j,24]+.000025
    # Trim the final batch at the actual stroke/time/terminal connectivity event.
    cutoff=min(last,limit+1 if limit>0 else last,int(prg.end()/dt)+1)
    end=min(prg.end(),(limit if limit>0 else last)*dt)
    if status in ('face_turned','patch_lost','crossed_fork'):
        cutoff=min(cutoff,int(rows[-2,0]))
        end=min(end,cutoff*dt)
    raw_path=paths(cfg,dead)
    if status in ('arm_span','shoe_free'):assert raw_path[status]
    for k in ('arm_span','shoe_free'):
        if raw_path[k]:
            cutoff=min(cutoff,raw_path[k])
            end=min(end,(cutoff-1)*dt)
    valid=np.where(dead<=cutoff,dead,0)
    links=paths(cfg,valid)
    faces=separate(name,prg.grid,prg.offset,valid)
    for k,v in links.items():
        if v:assert faces[k] and faces[k]<=v
    links.update(extra_paths(m,part,valid,prg.offset))
    def event(k):
        if not k:return None
        u,f=changes[k]
        return dict(step=int(k),time_ms=round((k-1)*dt,6),force_N=round(f,3),shoe_mm=round(u,5))
    def first_event(arr):
        ok=arr[(arr>0)&(arr<=cutoff)]
        if not len(ok):return None
        k=int(ok.min())
        ids=np.flatnonzero(arr==k)
        return dict(step=k,time_ms=round((k-1)*dt,6),force_N=round(float(prg.target((k-1)*dt)),3),
                    parts=sorted({PARTS[part[i]] for i in ids}),
                    cells=[int(i)+1 for i in ids],xyz_mm=m.centres[ids].round(3).tolist())
    first=first_event(dead)
    if first:first.update(event(first['step']))
    ok=rows[:,25]<=end+1e-9
    final=rows[ok][-1]
    # Free-z momentum including viscous impulse is bounded by total KE.
    density=nodal_mass(m,parts(m)[1]).astype(np.float32).astype(float)
    density[np.array(m.bounds['left']+m.bounds['right']+m.bounds['fork'])-1]=0.
    mass=density.sum()
    impulse=np.cumsum(rows[:,20:23].sum(axis=1))*dt*rows[0,0]
    excess=[]
    for k,z in data['centroid_step_z_mm']:
        j=np.searchsorted(rows[:,0],k)
        assert rows[j,0]==k
        if ok[j]:
            momentum=(impulse[j]-cfg.visc*mass*z)/(1-.5*cfg.visc*dt)
            excess.append(max(0.,abs(momentum)-np.sqrt(2*mass*rows[j,2])))
    turn=prg.end()-prg.hold
    held=max(0.,end-turn)
    at_hold=None
    if held>0:
        at_hold=dict(start_mm=round(float(np.interp(turn,rows[:,25],rows[:,1])),5),
                     last_ms=round(end,6),last_mm=round(float(np.interp(end,rows[:,25],rows[:,1])),5),
                     completed=bool(status=='time' and end==prg.end()))
    ratio=lambda v:round(float(v/max(abs(final[5]),1.)),7)
    with np.load(ROOT/(key+'.npz'),allow_pickle=False) as shot:
        steps,disp=shot['steps'],shot['displacement_um']
    np.testing.assert_array_equal(steps,[k for k,z in data['centroid_step_z_mm']])
    idx=np.searchsorted(rows[:,0],steps)
    assert disp.shape==(len(steps),len(m.xyz),3)
    assert np.all(np.diff(steps)>0) and steps[-1]==last
    np.testing.assert_array_equal(rows[idx,0],steps)
    ws=m.weights(prg.offset)
    patch=disp[:,np.array(list(ws))-1].transpose(0,2,1)@np.array(list(ws.values()))
    np.testing.assert_allclose(patch*pin_frames.UNIT,rows[idx][:,[17,18,1]],rtol=0,atol=.00055)
    assert not disp[:,np.array(m.bounds['left']+m.bounds['right'])-1].any()
    assert not disp[:,np.array(m.bounds['fork'])-1,2].any()
    np.testing.assert_allclose(disp[:,:,2]@density*pin_frames.UNIT/mass,
                               [z for k,z in data['centroid_step_z_mm']],rtol=0,atol=.000501)
    pin_frames.controls()
    pins=pin_frames.audit(m,part,dead,steps,disp,dt,end,prg)
    return dict(name=name,profile=profile,grid=prg.grid,comment='control' if name in CONTROLS else 'entry',
            pins=pins,excluded_snapshots=len(steps)-len(pins['output']['frames']),
            solve_seconds=round(data['solve_seconds'],3),status=status,numerical_stop=num,issue=data['issue'],
            cutoff_step=cutoff,end_ms=round(end,6),observed_N=round(float(prg.target(end)),3),
            first_damage=first_event(init),first_loss=first,losses=int(np.count_nonzero(valid)),
            vertex_paths={k:event(v) for k,v in links.items()},face_paths={k:event(v) for k,v in faces.items()},
            hold_ms=round(held,6),plateau=at_hold,last_full_batch_ms=round(float(final[25]),6),
            last_full_batch_mm=round(float(final[1]),5),kinetic_over_input=ratio(final[2]),
            end_energy_error_over_input=ratio(final[2]+final[3]+final[4]-final[5]),
            max_momentum_excess_N_ms=round(float(max(excess)),7) if excess else None,
            min_J=round(float(rows[ok,8].min()),6),max_J=round(float(rows[ok,9].max()),6),
            max_inactive_links=int(rows[ok,12].max()))


def pair_check(name,profile):
    primary={'proof1':'coarse','proof2':'rise'}[profile]
    def series(p):return np.loadtxt(ROOT/(name+'-'+p+'.csv'),delimiter=',',skiprows=1,ndmin=2)
    a,b=series(primary),series(profile)
    n=min(len(a),len(b),int(np.sum(b[:,25]<=18.5)))
    assert n>0
    q=np.r_[0:21,23:26]
    np.testing.assert_array_equal(a[:n,q],b[:n,q])
    return dict(name=name,rising=primary,holding=profile,matched_batches=n,
                matched_to_ms=round(float(a[n-1,25]),6),
                max_reaction_difference_N=round(float(np.max(abs(a[:n,21:23]-b[:n,21:23]))),7))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--verify',action='store_true')
    cli.add_argument('--partial',action='store_true',help='review only the cases currently available')
    args=cli.parse_args()
    keys=[name+'-'+p for name in OFFICIAL for p in RUNS]+['poly_combo-coarse','poly_combo-rise']
    folder=ROOT if args.verify else WORK
    ending='.json' if args.verify else '.npz'
    selected=[k for k in keys if (folder/(k+ending)).exists()]
    assert selected
    if not args.partial:assert selected==keys,sorted(set(keys)-set(selected))
    records=[]
    for key in selected:
        if not args.verify:export(WORK/(key+'.npz'))
        row=verify(key)
        records.append(row)
        print(key,row['status'],row['observed_N'],row['first_loss'] and row['first_loss']['force_N'],
              [k for k,v in row['vertex_paths'].items() if v],row['hold_ms'],row['max_momentum_excess_N_ms'])
    pairs=[pair_check(name,profile) for name in OFFICIAL for profile,rise in [('proof1','coarse'),('proof2','rise')]
           if name+'-'+profile in selected and name+'-'+rise in selected]
    summary=dict(cases=records,same_command=pairs)
    if not args.partial:
        target=ROOT/'summary.json'
        if args.verify:assert read(target)==summary
        else:write(target,summary)
