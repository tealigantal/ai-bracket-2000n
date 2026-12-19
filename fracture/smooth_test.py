"""Check the cubic pin branch against independent, prescribed surface projections."""
import numpy as np
from scipy.interpolate import CubicHermiteSpline

from .model import F
from .press import Press, Config
from .surface import BUSH
from .surface_test import check_record


def shape(t):
    rows=np.eye(4)
    hermite=CubicHermiteSpline([0,1],rows[1:3],(rows[2:]-rows[:2])*.5)
    return hermite(t),hermite(t,1)


def check(g,level):
    p=Press(g,Config('doubao',level,0,sliding=4))
    x=p.mesh.xyz
    count=len(p.axis)
    nq=len(g.nodes)//2
    nr=8*(level+1)
    slave=p.links[:count,0].astype(int)
    k=p.links[:count,4]
    rng=np.random.default_rng(91353+level)
    i=np.arange(count)
    pin=i//(count//2)
    y=(i//nr)%(2*level+1)
    segment=y+2*level+1-(y<level)
    which=pin*nq+nr*segment+(i+3)%nr
    _,_,ids=g.data
    stencil=ids[g.nodes[which]]
    ref=x.copy()
    ref[ids]+=rng.uniform(-.025,.025,(len(ids),3))
    tilt=.109
    rotation=np.array([[1.,0.,0.],[0.,np.cos(tilt),-np.sin(tilt)],[0.,np.sin(tilt),np.cos(tilt)]])
    ref=ref@rotation.T+np.array([.34,-.18,.65])
    t=rng.uniform(.11,.89,count)
    v=rng.uniform(.16,.84,count)
    s,ds=shape(t)
    weights=np.stack([1.-v,v],1)[:,:,None]*s[:,None,:]
    arc=(ref[stencil]*s[:,None,:,None]).sum(2)
    dx=(ref[stencil]*ds[:,None,:,None]).sum(2)
    du=dx[:,0]*(1.-v[:,None])+dx[:,1]*v[:,None]
    dv=arc[:,1]-arc[:,0]
    normal=np.cross(dv,du)
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    point=arc[:,0]+(arc[:,1]-arc[:,0])*v[:,None]
    delta=rng.uniform(.024,.047,size=count)

    def displace(d):
        z=ref.copy()
        z[slave]=point+d[:,None]*normal
        return z-x

    def forces(u):
        p.b.u.write(np.ascontiguousarray(u,F))
        g.call('cuCtxSynchronize')
        for kernel in p.kernels[1:3]:kernel()
        g.sync()
        if p.bad.read()[0]:raise ValueError('guard tripped on manufactured test')
        raw=p.b.force.read()[p.b.ne*8:].astype(float)
        f=np.zeros_like(x)
        np.add.at(f,p.links[:count,:3].astype(int).ravel(),raw[:3*count])
        np.add.at(f,p.axis.ravel(),raw[3*len(p.links):])
        return f

    initial=forces(np.zeros_like(x))
    free=forces(displace(np.full(count,BUSH+.04)))
    u=displace(BUSH-delta)
    f=forces(u)
    assert np.array_equal(which,g.choice.read())
    expected=np.zeros_like(x)
    expected[slave]=normal*(k*delta)[:,None]
    np.add.at(expected,stencil.ravel(),(-weights[:,:,:,None]*expected[slave,None,None]).reshape(-1,3))

    def energy(d):
        # Stationary projection: its change contributes zero at first order.
        y=x+d
        q=(y[stencil]*weights[:,:,:,None]).sum((1,2))
        dist=np.linalg.norm(y[slave]-q,axis=1)
        return (.5*k*(BUSH-dist)**2).sum()
    w=rng.normal(size=x.shape)
    w[slave]+=normal
    h=1.e-6
    work=(energy(u-h*w)-energy(u+h*w))/(2*h)
    total=np.linalg.norm(f,axis=1).sum()
    count_outside=(np.abs(x[stencil,1])>p.mesh.width/2).any(axis=(1,2)).sum()
    a=np.pi/nr
    b=shape(np.array([.5]))[0][0]
    curve_sag=7*(1.-b@np.cos(a*np.array([-3,-1,1,3])))
    row=dict(grid=level,slaves=count,outer_projections=int(count_outside),
             open_force_N=float(abs(free).max()),initial_peak_node_N=float(np.linalg.norm(initial,axis=1).max()),
             field_error=float(np.linalg.norm(f-expected)/np.linalg.norm(expected)),
             virtual_work_error=float(abs((f*w).sum()/work-1)),
             force_imbalance=float(np.linalg.norm(f.sum(0))/total),
             moment_imbalance=float(np.linalg.norm(np.cross(x+u,f).sum(0))/(75*total)),
             chord_sag_7mm=float(7*(1.-np.cos(a))),cubic_sag_7mm=float(curve_sag))
    check_record(row)
    assert 0<curve_sag<.05*row['chord_sag_7mm']
    g.reset()
    return row


if __name__=='__main__':
    from .smooth import SmoothDevice
    gpu=SmoothDevice()
    try:
        with gpu.setup():
            for l in (1,2,3):print(check(gpu,l),flush=True)
    finally:
        gpu.close()
