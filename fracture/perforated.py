"""Independent geometry check on S355MC, Romanowicz et al., Materials 13, 3460.

Run the pedal's fixed S law on the two published perforated tensile coupons.
No parameter fit. All length and time units are mm and ms.
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from .evidence import load
from .gpu import Device
from .model import adjacency, F, I, jacobians, metals, Solid
from .shared import Paced
from .topology import connected, failure_step

HERE=Path(__file__).parent
W,T,L,H=45.,4.,300.,15.
AREA=(W-H)*T
SOURCE='https://doi.org/10.3390/ma13163460'
# Figure 17a and section 5 (reported nominal stress over the net section)
EXPERIMENT={2:464.,4:462.}
BATCH=512
WINDOW=.3
TRAVEL=27.
RAMP=3.


def signature():
    h=sha256()
    for name in ['solid.cu','model.py','gauge.cu','perforated.py','gpu.py']:
        h.update((HERE/name).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


def axis(start,stop,h,limit):
    """Gradually stretch the remote mesh, preserving a small cell at the hole."""
    q=[start]
    while stop-q[-1]>1.45*h:
        q.append(q[-1]+h)
        h=min(h*1.12,limit)
    return np.array(q+[stop])


def plate(radius,grid):
    """Structured octant in the first x,y,z octant. z is the pulling axis."""
    if radius not in EXPERIMENT or grid not in (1,2):raise ValueError()
    h=1./grid
    c=H/2-radius
    b=H/2+radius
    a=W/2
    # Inner boundary from the centre plane to the width symmetry plane.
    straight=np.linspace(0,c,round(c/h)+1)
    nr=int(radius*grid)
    half=int(max(2,round(math.pi*radius/4/h)))
    inner=[(H/2,z) for z in straight]
    outer=[(b,z) for z in straight]
    for i in range(1,2*half):
        theta=math.pi*i/(4*half)
        inner.append((c+radius*math.cos(theta),c+radius*math.sin(theta)))
        out=c+(b-c)*min(i,2*half-i)/half
        outer.append((b,out) if i<=half else (out,b))
    inner.extend((z,H/2) for z in straight[::-1])
    outer.extend((z,b) for z in straight[::-1])
    s=np.r_[straight,np.linspace(c,b,half+1)[1:]]
    x=axis(b,a,h,1.75*h)
    z=axis(b,L/2,h,6.*h)
    nodes={}
    quads=[]
    def node(x,z):
        key=(round(float(x),9),round(float(z),9))
        return nodes.setdefault(key,len(nodes))
    def block(points):
        m=np.array([[node(x,z) for x,z in row] for row in points])
        for j in range(len(m)-1):
            for i in range(m.shape[1]-1):
                quads.append([m[j,i],m[j,i+1],m[j+1,i+1],m[j+1,i]])
    layer=np.linspace(inner,outer,nr+1,axis=1)
    block(layer)
    block([[(a,t) for a in x] for t in s])
    block([[(a,t) for a in np.r_[s,x[1:]]] for t in z])
    n=len(nodes)
    x=np.array([(a,y,t) for y in np.linspace(0,T/2,2*grid+1) for a,t in nodes])
    faces=np.array(quads,I)
    first=faces[:,[0,1,1,0,3,2,2,3]]+np.array([0,0,n,n,0,0,n,n],I)
    cells=np.concatenate([first+n*j for j in range(2*grid)])
    return x,cells


def check_shape(x,cells,r):
    # Full octant volume, net section, free-surface edges and corner resolution.
    jac,metric=jacobians(x,cells)
    analytic=(W*L-H**2+(4-math.pi)*r*r)*T
    np.testing.assert_allclose(8*jac.sum(),analytic,rtol=1.5e-4)
    low=cells[np.all(x[cells[:,:4],2]==0,axis=1),:4]
    v=x[low]
    plane=.5*np.linalg.norm(np.cross(v[:,2]-v[:,0],v[:,3]-v[:,1]),axis=1)
    np.testing.assert_allclose(4*plane.sum(),AREA)
    assert len(np.unique(cells))==len(x)
    for i in (0,2):
        assert np.isclose(x[x[:,i]==0,2-i].min(),H/2)
    assert connected(len(x),cells,x[:,2]==0,x[:,2]==L/2)
    return float(metric.min())


def peak(rows):
    """Maximum net stress integrated over the preceding 0.30 mm of extension."""
    a=np.array(rows)
    # Intervals record mean reaction. Integrate by the actual extension.
    d=a[:,0]
    assert np.all(np.diff(d)>=0)
    incr=np.diff(np.r_[0.,d])
    sums=np.cumsum(a[:,[1,2]]*incr[:,None],axis=0)
    use=np.where(d>=WINDOW)[0]
    val=np.column_stack([(c[use]-np.interp(d[use]-WINDOW,np.r_[0.,d],np.r_[0.,c]))/WINDOW
                         for c in sums.T])
    i=int(np.argmax(val[:,1]))
    return float(val[i,1]),float(val[i,0]),int(use[i])


def measured(r,grid,data):
    x,cells=plate(r,grid)
    check_shape(x,cells,r)
    assert data['octant_cells']==len(cells)
    assert data['law']==metals('base')[0].tolist()
    assert data['source']==SOURCE and data['reference_net_UTS_MPa']==EXPERIMENT[r]
    rows=np.array(data['history'])
    assert np.isfinite(rows).all()
    dead=np.zeros(len(cells),int)
    for label,step in data['deleted']:
        assert 0<label<=len(cells) and dead[label-1]==0 and 0<step<=len(rows)*BATCH
        dead[label-1]=step
    np.testing.assert_array_equal(rows[:,3],np.searchsorted(
        np.sort(dead[dead>0]),BATCH*np.arange(1,len(rows)+1),side='right'))
    first=int(dead[dead>0].min()) if np.any(dead) else None
    split=failure_step(SimpleNamespace(xyz=x,cells=cells),dead,np.ones_like(dead,bool),
                       x[:,2]==0,x[:,2]==L/2)
    f,mid,j=peak(rows)
    before=(first-1)//BATCH if first else len(rows)
    pre_peak=peak(rows[:before])[0]
    def span(step):
        if not step:return None
        k=(step-1)//BATCH
        return [float(rows[k-1,0]),float(rows[k,0])]
    z=x[cells,2].mean(axis=1)
    point=np.flatnonzero(dead==first) if first else []
    return dict(net_peak_MPa=round(f,2),symmetry_at_peak_MPa=round(mid,2),
                peak_pre_loss_MPa=round(pre_peak,2),
                last_five_symmetry_mean_MPa=round(float(rows[-5:,1].mean()),3),
                relative_to_experiment=round(f/EXPERIMENT[r]-1,5),
                peak_window_end_mm=float(rows[j,0]),first_step=first,first_extension_mm=span(first),
                first_abs_z_mm=[round(float(z[k]),4) for k in point],
                split_step=split,split_extension_mm=span(split))


def trial(g,r,grid,speed):
    x,cells=plate(r,grid)
    check_shape(x,cells,r)
    n=len(x)
    b=Solid(g,x,cells,np.zeros(len(cells),I),'base')
    star,edges=adjacency(n,cells,np.zeros((0,6)))
    dt=float(F(.56*b.hmin/6040.))
    bc=(x[:,0]==0).astype(I)+2*(x[:,1]==0)+4*(x[:,2]==0)+8*(x[:,2]==L/2)
    mass=np.bincount(cells.ravel(),weights=np.repeat(.00785*b.vol/8,8))
    load=g.array(np.zeros(2,F))
    ops=[b.kernel(dt),g.kernel('tension',n,
        [n,b.it,g.array(star),g.array(edges),b.force,g.array(mass.astype(F)),g.array(bc.astype(I)),
         b.u,b.v,g.array(np.zeros_like(x,F)),dt,float(speed),RAMP,load]),
        g.kernel('next_step',32,[b.it],threads=32)]
    batch=g.batch(ops,64)
    hist=[]
    stop='extension_limit'
    last=0
    ev=None
    separated=None
    z=x[:,2]
    while not hist or hist[-1][0]<TRAVEL:
        load.write(np.zeros(2,F))
        for _ in range(BATCH//64):batch()
        g.sync()
        now=b.event.read()
        if now[:,3].any():
            stop='numerical_limit'
            break
        ev=now
        stress=load.read()*4/BATCH/AREA
        u=b.u.read()
        extension=2*float(u[z==L/2,2].mean())
        if not np.isfinite(extension+sum(stress)):raise ValueError('non-finite response')
        dead=ev[:,1]>0
        k=int(dead.sum())
        hist.append([round(extension,7),round(float(stress[0]),4),round(float(stress[1]),4),k])
        if k!=last:
            if separated is None and not connected(n,cells[~dead],z==0,z==L/2):
                separated=len(hist)
            last=k
        if separated is not None and (len(hist)-separated)*BATCH*dt>=.6:
            stop='separated'
            break
    item=dict(source=SOURCE,reference_net_UTS_MPa=EXPERIMENT[r],radius=r,grid=grid,
              law=metals('base')[0].tolist(),octant_cells=len(cells),rate_mm_ms=speed,dt_ms=dt,
              stop=stop,deleted=[[int(i+1),int(ev[i,1])] for i in np.flatnonzero(ev[:,1])],
              columns=['extension_mm','symmetry_net_MPa','pull_net_MPa','eroded_in_octant'],
              history=hist)
    item['result']=measured(r,grid,item)
    item['inputs']=signature()
    g.reset()
    return item


def verify(path):
    item=load(path)
    assert item['inputs']==signature()
    assert measured(item['radius'],item['grid'],item)==item['result']
    if item['stop']=='separated':
        assert item['result']['split_step']
        assert len(item['history'])*BATCH-item['result']['split_step']>=.59/item['dt_ms']
    return item


def run(grids,radii,rate,duty,dest):
    assert .1<=rate<=1 and .1<=duty<=1
    dest.mkdir(parents=True,exist_ok=True)
    source='\n'.join((HERE/f).read_text(encoding='utf8') for f in ['solid.cu','gauge.cu'])
    gpu=Paced(Device(source),duty)
    try:
        for grid in grids:
            for r in radii:
                path=dest/f'R{r}-G{grid}-v{rate}.json'
                if path.exists():
                    verify(path)
                    continue
                print('perforated',r,grid,rate,flush=True)
                item=trial(gpu,r,grid,rate)
                tmp=path.with_suffix('.tmp')
                tmp.write_text(json.dumps(item,allow_nan=False)+'\n',encoding='utf8',newline='\n')
                assert verify(tmp)==item
                tmp.replace(path)
                print(r,grid,item['stop'],item['result'],flush=True)
    finally:
        gpu.close()


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--duty',type=float,default=.56)
    ap.add_argument('--grids',type=int,nargs='+',choices=(1,2),default=[1,2])
    ap.add_argument('--radii',type=int,nargs='+',choices=(2,4),default=[2,4])
    ap.add_argument('--rate',type=float,default=.6)
    ap.add_argument('--dest',type=Path,default=Path('work/perforated'))
    p=ap.parse_args()
    run(p.grids,p.radii,p.rate,p.duty,p.dest)
