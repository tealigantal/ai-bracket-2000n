"""Public surface coordinates at each accepted batch of the prescribed force ramp."""
import argparse
from pathlib import Path

import numpy as np

from .cinema import array
from .evidence import dump,load
from .force_ramp import ROOT,WORK,PROFILES,signature
from .payload import pack,skin
from .topology import geometry
from .tracking import NAMES

MOTION=ROOT/'motion'
CACHE=Path('work/cinema/force')


def basis(name):
    key=name+'-rise'
    path=ROOT/'cases'/(key+'.json')
    d=load(path)
    assert d['name']==name and d['profile']=='rise' and d['inputs']==signature(PROFILES['rise'],name)
    rows=np.loadtxt(path.with_suffix('.csv'),delimiter=',',skiprows=1)
    m,p,_=geometry(name,2)
    dead=np.zeros(len(p),'<i4')
    for eid,step,*_ in d['losses']:dead[eid-1]=step
    nodes,faces=skin(m,p,set(np.flatnonzero(dead)))
    faces=faces[faces[:,5]>=-1]
    return m,p,d,dead,nodes,faces,rows


def save(name):
    _,_,d,_,nodes,_,rows=basis(name)
    with np.load(WORK/(name+'-rise.npz'),allow_pickle=False) as src:
        assert d['inputs']==src['inputs'].item()
        movie=src['movie']
        assert len(movie)==len(rows)
        u=np.rint(movie[:,nodes].astype(float)*100).astype(np.int32)
    diff=np.diff(u,axis=0,prepend=np.zeros_like(u[:1]))
    assert abs(diff).max()<32767
    b=diff.transpose(2,0,1).astype('<i2')
    dump(MOTION/(name+'.json'),dict(case=d['case'],nodes=len(nodes),batches=len(b[0]),
        unit_mm=.01,dtype='<i2',ordering='axis, batch, surface vertex',delta=pack(b)))


def unpack(name):
    m,p,d,dead,nodes,faces,rows=basis(name)
    doc=load(MOTION/(name+'.json'))
    n=len(nodes)
    assert doc['case']==name+'-rise' and doc['nodes']==n and doc['batches']==len(rows)
    assert doc['unit_mm']==.01 and doc['dtype']=='<i2'
    assert doc['ordering']=='axis, batch, surface vertex'
    diff=array(doc['delta'],'<i2').reshape(3,len(rows),n).transpose(1,2,0)
    disp=np.zeros((len(rows)+1,n,3),np.int32)
    disp[1:]=diff.cumsum(axis=0,dtype=np.int32)
    check=array(d['delta_xyz'],d['delta_dtype']).reshape(-1,len(m.xyz),3).cumsum(0)
    saved=np.searchsorted(rows[:,0],d['snapshot_steps'])
    assert np.array_equal(disp[1+saved],check[:,nodes])
    fixed=np.isin(nodes,np.r_[m.bounds['left'],m.bounds['right']]-1)
    fork=np.isin(nodes,np.array(m.bounds['fork'])-1)
    assert fixed.any() and fork.any()
    assert not disp[:,fixed].any() and not disp[:,fork,2].any()
    w=m.weights(0)
    ids=np.searchsorted(nodes,np.array(list(w))-1)
    assert np.array_equal(nodes[ids],np.array(list(w))-1)
    travel=disp[:,ids].transpose(0,2,1)@np.array(list(w.values()))*.01
    np.testing.assert_allclose(travel[1:],rows[:,[17,18,1]],rtol=0,atol=.00502)
    position=(m.xyz[nodes][None]+.01*disp).astype(np.float32)
    assert np.isfinite(position).all()
    # Event k is registered at t=(k-1)*dt. The camera interpolates in time,
    # with unscaled solver positions. Only the public .01 mm rounding applies.
    death=np.where(dead>0,dead-1,0).astype(np.int32)
    assert (death>0).sum()==(dead>0).sum()
    frames=np.zeros((len(rows)+1,5))
    frames[1:,0]=rows[:,0]
    frames[1:,1]=rows[:,25]
    frames[1:,2]=rows[:,19]
    frames[1:,3]=-rows[:,22]
    frames[1:,4]=np.searchsorted(np.sort(death[death>0]),rows[:,0],side='right')
    np.testing.assert_allclose(frames[:,0]*d['dt_ms'],frames[:,1],atol=1.e-8,rtol=0)
    return dict(name=name,position=position,faces=faces.astype(np.int32),part=p,dead=death,
                frames=frames,shoe=travel.astype(np.float32),dt=d['dt_ms'])


def verify():
    assert {f.stem for f in MOTION.glob('*.json')}==set(NAMES)
    total=0
    for name in NAMES:total+=len(unpack(name)['frames'])
    print('Verified',total,'force ramp surface states including four initial states')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true')
    ap.add_argument('--cache',action='store_true')
    a=ap.parse_args()
    if a.write:
        MOTION.mkdir(parents=True,exist_ok=True)
        for name in NAMES:save(name)
    verify()
    if a.cache:
        from .markings import generate
        CACHE.mkdir(parents=True,exist_ok=True)
        generate(CACHE)
        for name in NAMES:
            payload=unpack(name)
            np.savez_compressed(CACHE/(name+'.npz'),**payload)
            print(name,payload['position'].shape)
