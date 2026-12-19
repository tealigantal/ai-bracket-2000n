"""In-sample scale check on two literature gauges. Not a product validation."""
import argparse
import json
from pathlib import Path
import math

import numpy as np

from .model import F,I,Solid,adjacency
from .gpu import Device
from .shared import Paced

HERE=Path(__file__).parent
# width, thickness, parallel length, gauge length, approximate edge, fy, UTS,
# engineering strain at UTS and fracture, linear/power weight, assumed flow points
# at 1% and 4%, initiation, critical plastic displacement and reduction.
PAPER={
    'S355':(20,15,90,50,1.,420,565,.18,.40,.78,425,534,.17,.91,.21),
    'S690Q':(10,6,50,43.75,.5,746,785,.061,.145,.54,769,805,.059,.435,.37),
}


def sample(grade,flaw):
    W,T,L,L0,h,fy,uts,eu,ef,w,s1,s2,eps,uf,dc=PAPER[grade]
    nx,ny,nz=[round(a/h/2) for a in (W,T,L)]
    z=np.linspace(0,L/2,nz+1)
    section=1-flaw*np.cos(np.pi*z/L)**2
    x=np.array([(s*width,t,u) for width,u in zip(section,z,strict=True)
                for t in np.linspace(0,T/2,ny+1) for s in np.linspace(0,W/2,nx+1)])
    planes=np.arange(len(x)).reshape(nz+1,ny+1,nx+1)
    face=np.stack([planes[:,:-1,:-1],planes[:,:-1,1:],planes[:,1:,1:],planes[:,1:,:-1]],axis=-1)
    cells=np.concatenate([face[:-1],face[1:]],axis=-1).reshape(-1,8)
    su=uts*(1+eu)
    n=math.log1p(eu)
    # Secant approximation to Yang et al. (2020), Eq. 2, from necking to 1.
    hard=su*(w+(1-w)*((1/n)**n-1)/(1-n))
    law=np.array([fy,s1,s2,su,n-su/210000,hard,eps,uf,dc],F)
    return x,cells,law,face,z


def simulate(g,grade,speed=1.,flaw=.001):
    W,T,L,L0,h,fy,uts,eu,ef,*_=PAPER[grade]
    x,cells,law,face,z=sample(grade,flaw)
    nn=len(x)
    b=Solid(g,x,cells,np.zeros(len(cells),I),'base')
    b.table.write(np.stack([law,law]))
    st,ed=adjacency(nn,cells,np.zeros((0,6)))
    dt=float(F(.56*b.hmin/6040.))
    mass=np.bincount(cells.ravel(),weights=np.repeat(.00785*b.vol/8,8))
    bc=(x[:,0]==0).astype(I)+2*(x[:,1]==0)+4*(x[:,2]==0)+8*(x[:,2]==L/2)
    load=g.array(np.zeros(2,F))
    chunk=512
    kernels=[b.kernel(dt),g.kernel('tension',nn,
        [nn,b.it,g.array(st),g.array(ed),b.force,g.array(mass.astype(F)),g.array(bc.astype(I)),
         b.u,b.v,g.array(np.zeros_like(x,F)),dt,float(speed),2.,load]),
        g.kernel('next_step',32,[b.it],threads=32)]
    batch=g.batch(kernels,64)
    hist=[]
    stop='strain_cap'
    fracture=None
    onset=None
    while len(hist)*chunk*dt*speed<L*(ef+.18):
        load.write(np.zeros(2,F))
        for _ in range(chunk//64):batch()
        g.sync()
        ev=b.event.read()
        if ev[:,3].any():
            stop='numerical_limit'
            break
        f=load.read()*4/chunk/(W*T)
        u=b.u.read()
        # Area-averaged gauge planes, linearly interpolated at both markers.
        extension=np.interp(L0/2,z,u[face,2].mean(axis=(1,2,3)))
        strain=2*extension/L0
        if not np.isfinite(strain+sum(f)):raise ValueError('invalid gauge')
        k=int(np.count_nonzero(ev[:,1]))
        hist.append([round(float(strain),7),round(float(f[0]),3),round(float(f[1]),3),k])
        if ev[:,0].any() and onset is None:onset=float(strain)
        if k:
            fracture=float(strain)
            stop='first_loss'
            break
    a=np.array(hist)
    # Average over about 0.2% strain to suppress the bar's stress waves.
    n=max(1,int(.002*L/(dt*chunk*speed)))
    curve=np.convolve(a[:,2],np.ones(n)/n,mode='valid')
    j=int(np.argmax(curve))
    result=dict(grade=grade,source_UTS_MPa=uts,source_peak_strain=eu,source_break_strain=ef,
                initial_width_reduction=flaw,rate_mm_ms=speed,model_law=law.tolist(),
                octant_cells=len(cells),peak_MPa=round(float(curve[j]),2),
                peak_strain=float(a[j+n//2,0]),onset=onset,first_loss=fracture,stop=stop,
                columns=['gauge_engineering_strain','symmetry_MPa','pull_MPa','eroded_in_octant'],
                history=hist)
    g.reset()
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--duty',type=float,default=.6)
    ap.add_argument('--speed',type=float,default=1.)
    ap.add_argument('--flaw',type=float,default=.001)
    ap.add_argument('--dest',type=Path,default=Path('work/gauges.json'))
    args=ap.parse_args()
    if not (0<args.duty<=1 and 0<args.speed<=2 and 0<=args.flaw<=.02):raise ValueError()
    gpu=Paced(Device('\n'.join((HERE/f).read_text(encoding='utf8')
                              for f in ['solid.cu','gauge.cu'])),args.duty)
    results=[]
    for name in PAPER:
        item=simulate(gpu,name,args.speed,args.flaw)
        print({k:v for k,v in item.items() if k!='history'},flush=True)
        results.append(item)
    gpu.close()
    args.dest.write_text(json.dumps(results,allow_nan=False)+'\n',encoding='utf8',newline='\n')
