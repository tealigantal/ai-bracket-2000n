"""Independent checks of convex support, force, symmetry, clearance and fail-closed guards."""
from itertools import product
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation

from .hull import Guard, HullDevice, CLEARANCE, PRESSURE
from .model import F,I

BOX=np.array(list(product([-.5,.5],repeat=3)))


def distance(a,b):
    """CPU reference: explicit Minkowski hull, enumerate every facet projection."""
    x=(a[:,None,:]-b[None,:,:]).reshape(64,3)
    poly=ConvexHull(x)
    if np.max(poly.equations[:,3])<=0:return 0.
    tri=x[poly.simplices]
    A,B,C=tri.transpose(1,0,2)
    dot=lambda p,q:np.einsum('ij,ij->i',p,q)
    e=B-A
    f=C-A
    n=np.cross(e,f)
    norm=dot(n,n)
    ok=norm>1.e-22
    r=dot(np.cross(f,A),n)/np.where(ok,norm,1.)
    s=dot(np.cross(A,e),n)/np.where(ok,norm,1.)
    inside=ok&(r>=0)&(s>=0)&(r+s<=1)
    d=np.abs(dot(n,A))/np.sqrt(np.where(ok,norm,1.))
    P=tri.reshape(-1,3)
    E=np.roll(tri,1,axis=1).reshape(-1,3)-P
    length=dot(E,E)
    fraction=np.clip(-dot(P,E)/np.where(length>0,length,1.),0,1)
    side=np.linalg.norm(P+fraction[:,None]*E,axis=1)
    return min(float(side.min()),float(d[inside].min()) if inside.any() else np.inf)


def geometries():
    rng=np.random.default_rng(92104)
    cases=[]
    for d in (.007,.022,.034,.047,.055):
        for i in range(3):
            delta=np.zeros(3)
            delta[:i+1]=1+d/np.sqrt(i+1)
            cases.append((BOX,BOX+delta))
    for j in range(80):
        R=Rotation.random(2,random_state=rng).as_matrix()
        a,b=(BOX+rng.normal(0,.06,(2,8,3)))@R
        direction=rng.normal(size=3)
        direction/=np.linalg.norm(direction)
        d=rng.uniform(.007,.053)
        if j%2:
            # Offset along a known supporting normal, single vertex to vertex.
            b=b+a[np.argmax(a@direction)]-b[np.argmin(b@direction)]+d*direction
        else:
            # Translate along a ray, usually vertex-face or oblique edge-edge.
            small,large=.1,3.
            for _ in range(22):
                c=(small+large)/2
                if distance(a,b+c*direction)<d:small=c
                else:large=c
            b=b+large*direction
        cases.append((a,b))
    return np.asarray(cases,F)


def contacts(g,cases,dead=False,capacity=1024,move=None):
    cases=np.array(cases,F,copy=True)
    for i in range(len(cases)):
        cases[i,:,:,0]+=8*(i%10)
        cases[i,:,:,1]+=8*(i//10)
    xyz=cases.reshape(-1,3)
    cells=np.arange(len(xyz),dtype=I).reshape(-1,8)
    conn=g.array(cells)
    X=g.array(xyz)
    U=g.array(np.zeros_like(xyz))
    it=g.array(np.ones(1,I))
    flag=g.array(np.zeros(1,I))
    ev=np.zeros((len(cells),4),I)
    event=g.array(ev)
    f=g.array(np.zeros_like(xyz))
    guard=Guard(g,cells,np.ones(len(cells)),np.arange(0,len(cells),2),
                np.arange(1,len(cells),2),conn,X,U,event,it,flag,f,
                inspect=True,capacity=capacity)
    g.call('cuCtxSynchronize')
    guard.launch(True)
    g.sync()
    if dead or move is not None:
        if dead:
            ev[::2,1]=1
            event.write(ev)
        if move is not None:
            delta=np.zeros_like(xyz)
            delta[::16]=move
            U.write(delta)
        f.write(np.zeros_like(xyz))
        g.call('cuCtxSynchronize')
        guard.launch(False)
        g.sync()
    info=guard.readout()
    assert bool(flag.read()[0])==bool(info['failure_mask'])
    forces=f.read().reshape(cases.shape)
    size=min(capacity,int(guard.count.read()[0]))
    pairs=guard.pairs.read()[:size]
    values=guard.detail.read()[:size]
    witnesses=np.zeros((len(cases),4))
    for (a,b),row in zip(pairs,values,strict=True):
        assert a+1==b and a%2==0
        witnesses[a//2]=row
    g.reset()
    return cases.astype(float),forces.astype(float),witnesses,info


def check(g):
    fixture=geometries()
    xyz,forces,detail,record=contacts(g,fixture)
    assert record['failure_mask']==0
    d=np.array([distance(a,b) for a,b in xyz])
    expected=PRESSURE*np.maximum(0,CLEARANCE-d)
    measured=np.linalg.norm(forces[:,0].sum(1),axis=1)
    force_error=float(np.max(abs(measured-expected)))
    active=expected>0
    assert np.count_nonzero(active)>40 and np.count_nonzero(~active)>5
    assert np.allclose(detail[active,0],d[active],rtol=0.,atol=1.1e-7)
    assert (detail[~active]==0).all() and np.all(measured[~active]==0)
    x=xyz-xyz.mean(axis=(1,2),keepdims=True)
    reaction=float(np.max(np.linalg.norm(forces.sum((1,2)),axis=1)))
    moment=float(np.max(np.linalg.norm(np.cross(x,forces).sum((1,2)),axis=1)))
    energy=float(np.max(abs(detail[:,3]-.5*expected**2/PRESSURE)))
    # Directional derivative away from non-unique parallel contact regions.
    pick=next(i for i in range(15,len(active)) if active[i] and d[i]<.03)
    perturb=np.random.default_rng(184).normal(size=(2,8,3))
    eps=2.e-6
    def potential(t):
        p,q=xyz[pick]+t*perturb
        return .5*PRESSURE*max(0.,CLEARANCE-distance(p,q))**2
    slope=(potential(eps)-potential(-eps))/(2.*eps)
    work=float((forces[pick]*perturb).sum())
    virtual=float(abs(work+slope)/max(1.,abs(work)))
    _,after,_,deleted=contacts(g,fixture[:3],dead=True)
    assert not after.any() and not deleted['failure_mask']
    _,_,_,limits=contacts(g,fixture[:5],capacity=2)
    _,_,_,outside=contacts(g,fixture[:2],move=[-1.,0.,0.])
    _,_,_,inside=contacts(g,[(BOX,BOX+np.array([.98,0.,0.]))])
    summary=dict(cases=len(fixture),active=int(active.sum()),double_reference='convex hull facet enumeration',
                 max_force_error_N=force_error,imbalance_N=reaction,moment_Nmm=moment,
                 max_potential_error_mJ=energy,virtual_work_error=virtual,
                 after_deletion_N=float(abs(after).max()),overflow=limits['failure_mask'],
                 box_limit=outside['failure_mask'],initial_overlap=inside['failure_mask'])
    review(summary)
    return summary


def review(q):
    assert q['cases']==95 and 40<q['active']<90
    assert 0<=q['max_force_error_N']<.015 and 0<=q['max_potential_error_mJ']<.0006
    assert 0<=q['imbalance_N']<.002 and 0<=q['moment_Nmm']<.002
    assert 0<=q['virtual_work_error']<.001 and q['after_deletion_N']==0.
    assert q['overflow']&4 and q['box_limit']&2 and q['initial_overlap']&24


if __name__=='__main__':
    dev=HullDevice()
    try:print(check(dev))
    finally:dev.close()
