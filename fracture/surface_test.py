"""Independent manufactured cases for the 3D contact branch. No model calls."""
import numpy as np

from .press import Config, Press
from .model import F
from .surface import BUSH


def check(g,level):
    p=Press(g,Config('doubao',level,0,sliding=3))
    m=p.mesh
    x=m.xyz
    nf=len(p.axis)
    faces,owners,ids=g.data
    bore=p.links[:nf,0].astype(int)
    nr=8*(level+1)
    index=np.arange(nf)
    pin=index//(nf//2)
    rows=(index%(nf//2))//nr
    y=rows+2*level+1+np.where(rows<level,-1,0)
    j=(index+2)%nr
    which=pin*(len(faces)//2)+y*nr+j
    tri=ids[faces[which[:,None],np.where(index[:,None]%2,
                                         np.array([0,1,2]),np.array([0,2,3]))]]
    k=p.links[:nf,4]
    rng=np.random.default_rng(21831+level)
    weights=rng.uniform(.2,.5,size=(nf,3))
    weights/=weights.sum(axis=1)[:,None]
    delta=rng.uniform(.024,.047,size=nf)
    tilt=.136
    R=np.array([[1.,0.,0.],[0.,np.cos(tilt),-np.sin(tilt)],[0.,np.sin(tilt),np.cos(tilt)]])
    ref=x.copy()
    ref[ids]+=rng.uniform(-.012,.012,(len(ids),3))
    ref=ref@R.T+np.array([.71,-.92,1.21])
    def normal(t):
        u=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        return u/np.linalg.norm(u,axis=1)[:,None]
    direction=normal(ref[tri])
    def field(h):
        y=ref.copy()
        y[bore]=(ref[tri]*weights[:,:,None]).sum(axis=1)+h[:,None]*direction
        return y-x
    def evaluate(u):
        p.b.u.write(np.ascontiguousarray(u,F))
        # Host writes and this nonblocking compute stream must be ordered.
        g.call('cuCtxSynchronize')
        for kernel in p.kernels[1:3]:kernel()
        g.sync()
        raw=p.b.force.read()[p.b.ne*8:].astype(float)
        f=np.zeros_like(x)
        np.add.at(f,p.links[:nf,:3].astype(int).ravel(),raw[:3*nf])
        np.add.at(f,p.axis.ravel(),raw[3*len(p.links):])
        assert not p.bad.read()[0]
        return f
    initial=evaluate(np.zeros_like(x))
    free=evaluate(field(np.full(nf,BUSH+.042)))
    u=field(BUSH-delta)
    f=evaluate(u)
    assert np.array_equal(g.choice.read()[:,3],which)
    expected=np.zeros_like(x)
    expected[bore]=(k*delta)[:,None]*direction
    np.add.at(expected,tri.ravel(),(-weights[:,:,None]*expected[bore,None,:]).reshape(-1,3))
    total=np.linalg.norm(f,axis=1).sum()
    out_of_band=((np.abs(x[tri,1])>m.width/2).any(axis=1))
    assert out_of_band.sum()==4*nr
    def energy(q):
        a=(x+q)[tri]
        dist=(((x+q)[bore]-a[:,0])*normal(a)).sum(1)
        return (.5*k*(BUSH-dist)**2).sum()
    test=rng.normal(size=x.shape)
    test[bore]+=direction
    h=1.e-6
    work=(energy(u-h*test)-energy(u+h*test))/(2*h)
    row=dict(grid=level,slaves=nf,outer_projections=int(out_of_band.sum()),
             open_force_N=float(abs(free).max()),initial_peak_node_N=float(np.linalg.norm(initial,axis=1).max()),
             field_error=float(np.linalg.norm(f-expected)/np.linalg.norm(expected)),
             virtual_work_error=float(abs((f*test).sum()/work-1)),
             force_imbalance=float(np.linalg.norm(f.sum(0))/total),
             moment_imbalance=float(np.linalg.norm(np.cross(x+u,f).sum(0))/(75*total)))
    check_record(row)
    g.reset()
    return row


def check_record(row):
    assert row['open_force_N']==0 and row['outer_projections']==32*(row['grid']+1)
    assert row['slaves']==16*(row['grid']+1)*(2*row['grid']+1)
    for key in ('field_error','virtual_work_error'):assert row[key]<.001,(key,row)
    for key in ('force_imbalance','moment_imbalance'):assert row[key]<.000001,(key,row)


if __name__=='__main__':
    from .surface import SurfaceDevice
    g=SurfaceDevice()
    try:
        with g.setup():
            for i in [1,2,3]:print(check(g,i),flush=True)
    finally:
        g.close()
