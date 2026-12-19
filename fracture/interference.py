"""Independent, discrete 3D check of output pin vs surviving pedal metal.

All triplets cover the face normals of each convex hull. All segment pairs
cover the edge/edge axes. Extra directions are harmless. Save only a
diagnostic of the convex envelopes, not a penetration depth for a warped brick.
"""
import itertools
import json
import re

import numpy as np

from bench import OFFICIAL
from .cinema import array
from .clearance import TARGET
from .evidence import dump, load
from .topology import geometry

TOL=.0174  # 2 * sqrt(3) * .005 mm rounded up
I,J,K=np.array(list(itertools.combinations(range(8),3))).T
P,Q=np.array(list(itertools.combinations(range(8),2))).T
FILE=TARGET/'interference.json'


def gaps(a,b):
    """Largest projected separating gap, both object orders, per pair of cells."""
    def normals(x):
        return np.cross(x[:,J]-x[:,I],x[:,K]-x[:,I])
    def edges(x):
        return x[:,P]-x[:,Q]
    edge=np.cross(edges(a)[:,:,None],edges(b)[:,None]).reshape(len(a),-1,3)
    n=np.concatenate([normals(a),normals(b),edge],axis=1)
    length=np.linalg.norm(n,axis=2)
    ok=length>1.e-12
    n/=np.where(ok,length,1.)[:,:,None]
    x,y=n@a.transpose(0,2,1),n@b.transpose(0,2,1)
    g=np.maximum(x.min(2)-y.max(2),y.min(2)-x.max(2))
    return np.where(ok,g,-np.inf).max(1)


def examine(x,m,parts,live):
    a=np.flatnonzero(live&(parts<=1))
    b=np.flatnonzero(live&(parts==5))
    assert len(a) and len(b)
    ca=x[m.cells[a]]
    cb=x[m.cells[b]]
    amin,amax=ca.min(1),ca.max(1)
    bmin,bmax=cb.min(1),cb.max(1)
    nearby=np.flatnonzero(((amin<=bmax.max(0)+TOL)&(amax>=bmin.min(0)-TOL)).all(1))
    i,j=np.where(((amin[nearby,None]<=bmax+TOL)&(amax[nearby,None]>=bmin-TOL)).all(2))
    if not len(i):return [0,0,0.,None,None]
    i=nearby[i]
    gap=np.empty(len(i))
    for start in range(0,len(i),64):
        sl=slice(start,start+64)
        gap[sl]=gaps(ca[i[sl]],cb[j[sl]])
    k=int(gap.argmin())
    assert np.isfinite(gap).all()
    return [int((gap<=TOL).sum()),int((gap<-TOL).sum()),round(max(0.,-float(gap[k])),5),
            int(a[i[k]]+1) if gap[k]<0 else None,int(b[j[k]]+1) if gap[k]<0 else None]


def screen(key,case):
    m,p,_=geometry(key,2)
    u=np.zeros((len(case['frames']),len(m.xyz),3),np.int32)
    u[1:,:,[0,2]]=array(case['delta'],'<i2').reshape(len(u)-1,-1,2)
    u[1:,:,1]=array(case['deltaY'],'<i2').reshape(len(u)-1,-1)
    x=m.xyz+.01*np.cumsum(u,axis=0)
    dead=array(case['dead'],'<i4')
    record=[]
    for (step,head,_,_,cut,cert),pos in zip(case['frames'],x,strict=True):
        live=(dead==0)|(dead>step)
        assert np.sum(~live)==cut
        item=examine(pos,m,p,live)
        if cert:assert item[2]==0
        record.append([step,head,cut,*item])
    assert record[0][3:6]==[0,0,0.]
    worst=max(record,key=lambda row:row[5])
    after=[r for r in record if r[2]]
    return dict(name=key,max_deficit_mm=worst[5],at_head_mm=worst[1],
                max_after_first_loss_mm=max(r[5] for r in after),
                after_loss_above_tolerance=sum(r[4]>0 for r in after),
                samples=record)


def controls():
    a=np.array(list(itertools.product([0.,1.],repeat=3)))
    b=np.stack([a+v for v in ((1.1,0,0),(0,1.,0),(0,0,-.95),(-1.3,-.7,.7))])
    t=1/np.sqrt(2.)
    rotation=np.array([[t,t,0],[0,0,1],[t,-t,0]])
    np.testing.assert_allclose(gaps(np.repeat(a[None],4,axis=0)@rotation,b@rotation),
                               [.1,0,-.05,.3],atol=1.e-12)


def calculate():
    controls()
    page=(TARGET/'extension.html').read_text(encoding='utf8')
    cases=json.loads(re.search(r'<script id="payload" type="application/json">(.*?)</script>',page).group(1))
    return dict(tolerance_mm=TOL,columns=['step','head_mm','eroded','pairs_gap_le_tolerance',
                'pairs_deficit_gt_tolerance','max_deficit_mm','pedal_cell','pin_cell'],
                cases=[screen(k,cases[k]) for k in OFFICIAL])


def verify():
    truth=calculate()
    assert truth==load(FILE)
    print('Verified 3D pin-to-pedal convex envelope screens on',sum(len(c['samples']) for c in truth['cases']),'states')


if __name__=='__main__':
    data=calculate()
    dump(FILE,data)
    for row in data['cases']:
        print({k:v for k,v in row.items() if k!='samples'})
