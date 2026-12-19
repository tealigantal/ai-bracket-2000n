"""Drive the four equal views with the guarded 160 mm stroke, without rerunning physics."""
from pathlib import Path
import numpy as np

from .cinema import unpack,array
from .clearance import history
from .evidence import RESULT,load
from .payload import pack
from .series import Config,travel
from .tracking import NAMES
from .topology import geometry

ROOT=RESULT/'hull'
OUTPUT=Path('work/cinema/guarded')


def payload(name,packet,source,row,curve):
    assert row['case']==name+'-centre-main'==source['case']==packet['case']
    assert row['status']=='travel_limit' and row['end_head_mm']==160.
    assert not source['guard']['statistics']['failure_mask']
    cfg=Config(**source['config'])
    assert cfg.grid==2 and cfg.sliding==6 and cfg.offset==0 and cfg.case=='base'
    m,_,_=geometry(name,cfg.grid)
    n=len(m.xyz)
    owners=np.zeros(len(m.cells),'<i4')
    for eid,k,*_ in source['deleted']:owners[eid-1]=k
    steps=packet['steps']
    diag={int(s[0]):s for s in source['diagnostics']}
    # A continuation may add states. Discard all of them, including their
    # event tables, even if they reach further than the original experiment.
    steps=steps[:steps.index(max(diag))+1]
    delta=array(packet['delta_xyz_gzip'],packet['dtype']).reshape(-1,n,3)[:len(steps)-1]
    assert packet['unit_mm']==.01 and np.max(np.abs(delta))<32767
    force,rod=history(curve)
    frames=[]
    for step in steps:
        h=float(travel(step*source['dt_ms'],cfg))
        dead=int(np.sum((owners>0)&(owners<=step)))
        if step:assert diag[step][7]==dead
        foot,out=[round(float(np.interp(h,curve[:,0],f)),1) if step else 0 for f in (force,rod)]
        frames.append([step,h,foot,out,dead])
    assert frames[0][1]==0 and frames[-1][1]>=160 and len(curve)==1600
    return dict(frames=frames,nn=n,dead=pack(owners),delta=pack(delta[:,:,[0,2]].astype('<i2')),
                deltaY=pack(delta[:,:,1].astype('<i2')),foot=np.rint(force).astype(int).tolist(),
                fork=np.rint(rod).astype(int).tolist(),reference=row)


def data():
    summary={r['case']:r for r in load(ROOT/'summary.json')}
    cases={}
    for name in NAMES:
        key=name+'-centre-main'
        packet=load(ROOT/'snapshots'/(key+'.json'))
        source=load(ROOT/'cases'/(key+'.json'))
        curve=np.loadtxt(ROOT/'cases'/(key+'.csv'),delimiter=',',skiprows=1)
        cases[name]=payload(name,packet,source,summary[key],curve)
    return cases


def export():
    from .markings import generate
    OUTPUT.mkdir(parents=True,exist_ok=True)
    generate(OUTPUT)
    for name,value in data().items():
        obj=unpack(name,value)
        np.savez_compressed(OUTPUT/(name+'.npz'),**obj)
        print(name,obj['position'].shape,len(obj['faces']),obj['frames'][-1,1])


if __name__=='__main__':export()
