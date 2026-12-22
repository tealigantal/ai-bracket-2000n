"""Independent double-notch challenge plus a smooth calibration check, GPU bricks."""
import argparse
from pathlib import Path
from time import perf_counter
import math
import numpy as np

from design import STOCK
from bench import write
from .model import F,I,Solid,GRADES,BASE,adjacency
from .gpu import Device
from .shared import Paced

HERE=Path(__file__).parent


def mesh(level,notched):
    # 1/8 symmetry. The nominal width is always the net section.
    W,T,L,R=(30,3.2,150,7.5) if notched else (10,4,80,0)
    nx,ny=(12 if R else 5)*level,level
    if R:
        z=np.r_[np.linspace(0,R,8*level+1),np.linspace(R,L/2,24*level+1)[1:]]
    else:
        z=np.linspace(0,L/2,24*level+1)
    half=W/2+R-np.sqrt(np.maximum(0,R*R-z*z))
    x=np.array([(s*w,t,u) for w,u in zip(half,z,strict=True)
                for t in np.linspace(0,T/2,ny+1) for s in np.linspace(0,1,nx+1)])
    q=np.arange(len(x)).reshape(len(z),ny+1,nx+1)
    face=np.stack([q[:,:-1,:-1],q[:,:-1,1:],q[:,1:,1:],q[:,1:,:-1]],axis=-1)
    cells=np.concatenate([face[:-1],face[1:]],axis=-1).reshape(-1,8)
    return W,T,L,x,cells


def simulate(g,level,notched,speed,law='base'):
    t0=perf_counter()
    W,T,L,x,cells=mesh(level,notched)
    n=len(x)
    b=Solid(g,x,cells,np.full(len(cells),GRADES.index('P'),I),law)
    st,ed=adjacency(n,cells,np.zeros((0,6)))
    dt=float(F(.50*b.hmin/3400.))
    mass=np.bincount(cells.ravel(),weights=np.repeat(STOCK['P'].rho*.001*b.vol/8,8))
    bc=(x[:,0]==0).astype(I)+2*(x[:,1]==0)+4*(x[:,2]==0)+8*(x[:,2]==L/2)
    load=g.array(np.zeros(2,F))
    chunk=256
    kernels=[b.kernel(dt),g.kernel('tension',n,
        [n,b.it,g.array(st),g.array(ed),b.force,g.array(mass.astype(F)),g.array(bc.astype(I)),
         b.u,b.v,g.array(np.zeros_like(x,F)),dt,float(speed),2.,load]),
        g.kernel('next_step',32,[b.it],threads=32)]
    batch=g.batch(kernels,64)
    hist=[]
    stop='time'
    onset=loss=None
    while len(hist)*dt*chunk<1+.065*L/speed:
        load.write(np.zeros(2,F))
        for _ in range(chunk//64): batch()
        g.sync()
        ev=b.event.read()
        if ev[:,3].any():stop='numerical_limit'; break
        f=load.read()*4/chunk/(W*T)
        strain=2*b.u.read()[bc>=8,2].mean()/L
        assert np.isfinite(strain+sum(f))
        k=int(np.count_nonzero(ev[:,1]))
        hist.append([round(float(strain),8),round(float(f[0]),4),round(float(f[1]),4),k])
        if onset is None and ev[:,0].any():onset=float(strain)
        if k and loss is None:loss=float(strain)
        if k and f[0]<.5*max(r[1] for r in hist):
            stop='half_net_force'; break
    a=np.array(hist)
    width=max(1,round(.10/(dt*chunk)))
    curve=np.convolve(a[:,1],np.ones(width)/width,mode='valid')
    j=int(np.argmax(curve))
    result=dict(type='notched' if notched else 'smooth',law=law,grid=level,
                net_W_T_L_mm=[W,T,L],rate_mm_ms=speed,dt_ms=dt,averaging_batches=width,
                octant_cells=len(cells),peak_MPa=round(float(curve[j]),2),
                remote_strain_at_peak=float(a[j+width//2,0]),onset=onset,first_loss=loss,stop=stop,
                near_peak_reaction_gap_MPa=round(float(abs((a[j:j+width,1]-a[j:j+width,2]).mean())),3),
                columns=['remote_strain','symmetry_net_MPa','pull_net_MPa','eroded_in_octant'],
                history=hist,seconds=perf_counter()-t0)
    g.reset()
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--duty',type=float,default=.80)
    ap.add_argument('--dest',type=Path,default=Path('results/fracture/polymer.json'))
    args=ap.parse_args()
    if not 0<args.duty<=1:raise ValueError()
    gpu=Paced(Device('\n'.join((HERE/f).read_text(encoding='utf8')
                                 for f in ['solid.cu','gauge.cu'])),args.duty)
    results=[]
    try:
        for level,notch,rate,law in [(1,False,1.,'base'),(2,False,1.,'base'),
                (1,True,1.,'base'),(2,True,1.,'base'),(1,True,.5,'base'),
                (1,True,1.,'short'),(1,True,1.,'long')]:
            item=simulate(gpu,level,notch,rate,law)
            print({k:v for k,v in item.items() if k!='history'},flush=True)
            results.append(item)
    finally:
        gpu.close()
    smooth={d['grid']:d['peak_MPa'] for d in results if d['type']=='smooth'}
    for d in results:
        if d['type']=='notched' and d['law']=='base' and d['rate_mm_ms']==1:
            d['notched_to_smooth']=d['peak_MPa']/smooth[d['grid']]
    write(args.dest,dict(benchmark=dict(smooth_MPa=131.08,smooth_break_strain=.0377,
            independent_MPa=[104.8,94,78],notched_to_smooth=[94/104.8,78/104.8]),
            nylon_table=BASE[GRADES.index('P')].tolist(),cases=results))
