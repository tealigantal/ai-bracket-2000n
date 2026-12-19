"""Uniform compression with axial drift, rigid tilt, separation and missing bore area."""
import numpy as np
from .model import F
from .press import Config,Press
from .surface_test import check_record


def check(g,level):
    p=Press(g,Config('deepseek',level,0,sliding=5))
    m=p.mesh
    x=m.xyz
    count=len(p.axis)
    rows=p.links[:count]
    slave=rows[:,0].astype(int)
    corners,w,owners,kh,_,_=g.rule
    nodes=slave[corners]
    centre=x[rows[:,2].astype(int)]
    unit=x[slave]-centre
    unit/=np.linalg.norm(unit,axis=1)[:,None]
    axis=(unit[corners]*w[:,:,None]).sum(1)
    magnitude=np.linalg.norm(axis,axis=1)
    axis/=magnitude[:,None]
    tilt=.141
    R=np.array([[1.,0.,0.],[0.,np.cos(tilt),-np.sin(tilt)],[0.,np.sin(tilt),np.cos(tilt)]])
    normal=axis@R.T
    slide=.324
    compress=.012
    def positions(a):
        z=x.copy()
        z[slave]+=[0,slide,0]-a*unit
        return z@R.T-x
    def observe(u,omit=-1):
        p.b.u.write(np.ascontiguousarray(u,F))
        event=np.zeros((p.b.ne,4),np.int32)
        if omit>=0:event[omit,1]=1
        p.b.event.write(event)
        g.call('cuCtxSynchronize')
        for k in p.kernels[1:3]:k()
        g.sync()
        raw=p.b.force.read()[p.b.ne*8:].astype(float)
        f=np.zeros_like(x)
        np.add.at(f,rows[:,:3].astype(int).ravel(),raw[:3*count])
        np.add.at(f,p.axis.ravel(),raw[3*len(p.links):])
        assert not p.bad.read()[0]
        return f,float(p.watch.read()[:count,3].astype(float).sum())
    def expected(omit=-1):
        k=kh[:,0]*((owners>=0)&(owners!=omit)).sum(1)
        load=normal*(k*magnitude*compress)[:,None]
        f=np.zeros_like(x)
        np.add.at(f,nodes.ravel(),(w[:,:,None]*load[:,None]).reshape(-1,3))
        return f,.5*np.sum(k*(magnitude*compress)**2)
    start,_=observe(np.zeros_like(x))
    free,_=observe(positions(-.046))
    u=positions(compress)
    f,potential=observe(u)
    match,E=expected()
    assert np.all(g.choice.read()>=0)
    force_error=np.linalg.norm(f[slave]-match[slave])/np.linalg.norm(match[slave])
    # Independent finite difference of the computed potential with respect to
    # the amplitude of the imposed contraction. Use a larger increment for FP32.
    h=.002
    delta=(observe(positions(compress+h))[1]-observe(positions(compress-h))[1])/(2*h)
    work=(f[slave]*(unit@R.T)).sum()
    omit=int(owners[len(owners)*3//4,0])
    reduced,energy=observe(u,omit)
    predicted,reduced_E=expected(omit)
    assert 0<energy<potential
    err=np.linalg.norm(reduced[slave]-predicted[slave])/np.linalg.norm(predicted[slave])
    total=np.linalg.norm(f,axis=1).sum()
    y=(x[nodes,1]*w).sum(1)+slide
    row=dict(grid=level,slaves=count,samples=len(w),outer_projections=int(np.sum(y>m.width/2)),
             open_force_N=float(abs(free).max()),initial_peak_node_N=float(np.linalg.norm(start,axis=1).max()),
             field_error=float(force_error),omission_error=float(err),
             energy_error=float(abs(potential/E-1)),after_omission_energy_error=float(abs(energy/reduced_E-1)),
             virtual_work_error=float(abs(work/delta-1)),
             force_imbalance=float(np.linalg.norm(f.sum(0))/total),
             moment_imbalance=float(np.linalg.norm(np.cross(x+u,f).sum(0))/(75*total)))
    review(row)
    g.reset()
    return row


def review(row):
    check_record(row)
    assert row['samples']==16*(row['grid']+1)*(4*row['grid']+1)*2
    assert max(row[f] for f in ('energy_error','omission_error','after_omission_energy_error'))<.001,row


if __name__=='__main__':
    from .dense import DenseDevice
    gpu=DenseDevice()
    try:
        with gpu.setup():
            for i in [2,3]:print(check(gpu,i),flush=True)
    finally:gpu.close()
