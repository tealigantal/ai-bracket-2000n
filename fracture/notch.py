"""Independent multi-cell rupture demonstration in remote tension.

This is a synthetic proof of function, not additional material calibration.
"""
import json
from pathlib import Path

import numpy as np

from .model import F,I,Solid,device,pack,adjacency
from .topology import connected


def geometry(level):
    nx,ny,nz=6*level,2*level,20*level+1
    # A smooth symmetric local reduction, 8 -> 4 mm, over 12 mm.
    z=np.linspace(-10,10,nz+1)
    width=8-4*np.exp(-(z/2.7)**2)
    points=np.array([(s*w,y,h) for w,h in zip(width,z,strict=True)
                     for y in np.linspace(-1,1,ny+1)
                     for s in np.linspace(-.5,.5,nx+1)])
    rings=np.arange(len(points)).reshape(nz+1,ny+1,nx+1)
    faces=np.stack([rings[:,:-1,:-1],rings[:,:-1,1:],rings[:,1:,1:],rings[:,1:,:-1]],axis=-1)
    cells=np.concatenate((faces[:-1],faces[1:]),axis=-1).reshape(-1,8)
    w=np.bincount(faces[-1].ravel(),minlength=len(points))/(4*nx*ny)
    return points,cells,w


def simulate(g,level):
    x,cells,w=geometry(level)
    n=len(x)
    b=Solid(g,x,cells,np.zeros(len(cells),I),'base')
    dt=float(F(.57*b.hmin/6040.))
    mass=np.bincount(cells.ravel(),weights=np.repeat(.00785*b.vol/8,8))
    star,edges=adjacency(n,cells,np.zeros((0,6)))
    span,row=g.array(star),g.array(edges)
    clamp=(x[:,2]==-10.)
    top=np.flatnonzero(w)
    size=512
    rec=g.array(np.zeros((size,6),F))
    acc=g.array(np.zeros((n,2),np.float64))
    drive=3500.
    speed=.6
    kernels=[b.kernel(dt),
             g.kernel('actuator',256,[b.it,len(top),g.array(pack(top,w[top])),b.u,
                                      dt,speed,2.,drive,rec,size],threads=256),
             g.kernel('advance',n,[n,b.it,span,row,b.force,g.array(mass.astype(F)),
                                   g.array(clamp.astype(I)),g.array(w.astype(F)),b.u,b.v,
                                   g.array(np.zeros_like(x,F)),dt,.10,rec,size,
                                   g.array(np.zeros_like(x,F)),acc])]
    batch=g.batch(kernels,64)
    history=[]
    onset=first=split=None
    last=0
    while len(history)*size*dt<20.:
        for _ in range(size//64):
            batch()
        g.sync()
        a=rec.read().astype(float)
        ev=b.event.read()
        if ev[:,3].any() or not np.isfinite(a).all():
            raise ValueError('Invalid notch element')
        t=(len(history)+1)*size*dt
        dead=ev[:,1]>0
        lost=int(dead.sum())
        history.append([round(t,7),round(a[:,1].mean(),6),round(a[:,2].mean(),3),
                        round(-a[:,4].mean(),3),lost])
        if onset is None and ev[:,0].any():
            onset=float(ev[ev[:,0]>0,0].min()*dt)
        if first is None and lost:
            first=float(ev[dead,1].min()*dt)
        if lost!=last and split is None:
            if not connected(n,cells[~dead],clamp,top):
                split=t
        last=lost
        if split is not None and t>=split+1.:break
    assert split is not None and first is not None and onset<first<=split
    gauge=np.array(history)
    peak=gauge[:,2].max()
    post=gauge[:,0]>split+.7
    mean=float(gauge[post,2].mean())
    assert mean<.02*peak
    ctr=x[cells[dead]].mean(axis=1)[:,2]
    assert max(abs(ctr))<2.
    report=dict(grid=level,cells=len(cells),peak_N=float(peak),onset_ms=onset,first_loss_ms=first,
                split_by_ms=split,post_mean_N=round(mean,3),lost=last,
                eroded_span_z_mm=[round(float(ctr.min()),5),round(float(ctr.max()),5)],
                columns=['end_ms','mean_extension_mm','mean_drive_N','mean_base_N','lost'],history=history)
    g.reset()
    return report


if __name__=='__main__':
    gpu=device()
    data=[]
    for level in (1,2,3):
        row=simulate(gpu,level)
        print({k:v for k,v in row.items() if k!='history'},flush=True)
        data.append(row)
    gpu.close()
    Path('work/notch.json').write_text(json.dumps(data,allow_nan=False)+'\n',encoding='utf8',newline='\n')
