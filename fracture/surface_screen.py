"""Pack and recheck 3D samples from the axial rematching experiment."""
from pathlib import Path

import numpy as np

from .cinema import array
from .evidence import load,dump
from .interference import examine,TOL
from .payload import pack
from .series import Config, travel
from . import surface,smooth,dense,hull
from .topology import geometry

def parts_of_run(key,kind):
    for path in (Path('.'),Path('extended')):
        file=kind.RELEASE/path/'cases'/(key+'.json')
        if file.is_file():yield path,load(file)


def compact(key,kind):
    steps=[]
    samples=[]
    source=None
    for branch,d in parts_of_run(key,kind):
        with np.load(kind.WORK/branch/(key+'-frames.npz'),allow_pickle=False) as z:
            assert z['digest'].item()==d['inputs']
            it=z['steps']
            u=z['u']
            if source is None:
                assert branch==Path('.')
                steps=[0,*map(int,it)]
                samples=[np.zeros_like(u[0]),*u]
            else:
                assert it[0]==steps[-1]
                np.testing.assert_allclose(u[0],samples[-1],atol=.00001)
                steps.extend(map(int,it[1:]))
                samples.extend(u[1:])
            source=branch
    disp=np.rint(np.asarray(samples,float)*100).astype(np.int64)
    diff=np.diff(disp,axis=0)
    code='<i2' if np.max(abs(diff))<32767 else '<i4'
    return dict(case=key,extension=source==Path('extended'),steps=steps,
                tolerance_mm=TOL,unit_mm=.01,dtype=code,delta_xyz_gzip=pack(diff.astype(code)))


def analyse(data,kind):
    key=data['case']
    branch,d=list(parts_of_run(key,kind))[-1]
    assert data['extension']==(branch==Path('extended'))
    cfg=Config(**d['config'])
    assert cfg.grid==2 and cfg.sliding=={surface:3,smooth:4,dense:5,hull:6}[kind] and cfg.offset==0
    m,p,_=geometry(cfg.name,cfg.grid)
    steps=data['steps']
    assert data['tolerance_mm']==TOL and data['unit_mm']==.01 and data['dtype'] in ('<i2','<i4')
    u=array(data['delta_xyz_gzip'],data['dtype']).reshape(len(steps)-1,len(m.xyz),3).cumsum(0)
    assert steps[0]==0 and np.min(np.diff(steps))>0
    diag={int(r[0]):r for r in d['diagnostics']}
    if d['status'] not in ('contact_search','numerical_limit'):assert steps[-1]==max(diag)
    assert not u[:,np.r_[m.bounds['left'],m.bounds['right']]-1].any()
    assert not u[:,np.array(m.bounds['fork'])-1,2].any()
    patch=m.weights(0)
    observed=u[:,np.array(list(patch))-1].transpose(0,2,1)@np.array(list(patch.values()))*.01
    expected=np.array([diag[k] for k in steps[1:]])[:,[17,18,1]]
    np.testing.assert_allclose(observed,expected,rtol=0,atol=.00501)
    dead=np.zeros(len(m.cells),int)
    for i,k,*_ in d['deleted']:dead[i-1]=k
    rows=[]
    for i,step in enumerate(steps):
        alive=(dead==0)|(dead>step)
        dead_count=int((~alive).sum())
        if step:assert dead_count==diag[step][7]
        pos=m.xyz+.01*u[i-1] if i else m.xyz
        values=examine(pos,m,p,alive)
        head=round(float(travel(step*d['dt_ms'],cfg)),3)
        rows.append([step,head,dead_count,*values])
    assert rows[0][3:6]==[0,0,0.]
    worst=max(rows,key=lambda r:r[5])
    return dict(case=key,status=d['status'],end_snapshot_mm=rows[-1][1],
                max_deficit_mm=worst[5],at_head_mm=worst[1],
                max_after_first_loss_mm=max((r[5] for r in rows if r[2]),default=None),
                above_tolerance_count=sum(r[4]>0 for r in rows),samples=rows)


def keys(kind):
    return [r['case'] for r in load(kind.RELEASE/'summary.json') if r['case'].endswith('-centre-main')]


def build(kind=surface):
    TARGET=kind.RELEASE/'snapshots'
    TARGET.mkdir(parents=True,exist_ok=True)
    records=[]
    for key in keys(kind):
        packet=compact(key,kind)
        records.append(analyse(packet,kind))
        dump(TARGET/(key+'.json'),packet)
    dump(kind.RELEASE/'interference.json',records)


def verify(kind=surface):
    TARGET=kind.RELEASE/'snapshots'
    assert sorted(p.stem for p in TARGET.glob('*.json'))==sorted(keys(kind))
    rows=[analyse(load(TARGET/(key+'.json')),kind) for key in keys(kind)]
    assert rows==load(kind.RELEASE/'interference.json')
    print('Verified axial rematching coordinates and overlaps on',
          sum(len(r['samples']) for r in rows),'states')


if __name__=='__main__':
    build()
    verify()
