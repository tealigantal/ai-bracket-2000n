"""Constitutive, kinematic and deletion checks using the actual brick kernel."""
import json
import math
from pathlib import Path

import numpy as np

from .model import F, I, SIGNS, Solid, device, metals, GRADES
from design import STOCK


def strain_history(n,material,mode,length,grade='S'):
    sy,s1,s2,s3,p3,h,eps,uf,dc=material.astype(float)
    eta={'tension':1/3,'shear':0.,'compression':-1/3}[mode]
    onset=eps*math.exp(.5-1.5*eta)
    end=onset+uf/length
    p=np.r_[0.,np.linspace(0.,end*1.04,n)]
    nodes=[0.,.01,.04,p3] if grade!='P' else np.linspace(0,p3,4)
    s=np.interp(p,nodes,[sy,s1,s2,s3])+h*np.maximum(0,p-p3)
    s[0]=0.
    E,nu=STOCK[grade].E,STOCK[grade].nu
    axial=s/E+p
    trans=-nu*s/E-.5*p
    if mode=='shear':
        # Pure shear in principal axes. Equal and opposite principal stresses.
        a=((1+nu)*s/E+1.5*p)/math.sqrt(3)
        stretch=np.stack([a,-a,a*0],axis=1)
        s=s/math.sqrt(3)
    else:
        stretch=np.stack([axial,trans,trans],axis=1)
        if mode=='compression':
            # Biaxial confinement: eta = -0.5 rather than exactly on the cutoff.
            stretch=-stretch-((1-2*nu)*s/E/6)[:,None]
            s=-s*7/6
    dmg=np.clip((p-onset)*length/uf,0,1) if mode!='compression' else 0.
    force=s*(1-dc*dmg)*np.exp(stretch[:,1:].sum(axis=1))*length**2
    return np.exp(stretch),p,force,onset,end


def checks(g):
    cases=[(i,t,l) for i in (0,1) for t in ('tension','shear') for l in (2.,4.)]
    cases+=[(0,'compression',4.)]
    cases+=[(i,t,l) for i in (2,3,4) for t in ('tension','shear','compression') for l in (2.,4.)]
    n=4096
    x0=[]
    path=[]
    reference=[]
    for i,t,l in cases:
        x0.append(SIGNS*l/2)
        stretch,*ref=strain_history(n,metals('base')[i],t,l,GRADES[i])
        path.append((stretch[:,None,:]-1)*x0[-1])
        reference.append(ref)
    x0.append(SIGNS.astype(float))
    phi=np.linspace(0,math.pi*.75,n+1)
    C,S=np.cos(phi),np.sin(phi)
    R=np.zeros((n+1,3,3))
    R[:,0,0]=R[:,1,1]=C
    R[:,0,1]=-S
    R[:,1,0]=S
    R[:,2,2]=1.
    path.append(x0[-1]@R.transpose(0,2,1)-x0[-1])
    x0=np.vstack(x0)
    ne=len(cases)+1
    b=Solid(g,x0,np.arange(ne*8).reshape(-1,8),[i for i,_,_ in cases]+[0],'base')
    history=g.array(np.ascontiguousarray(np.concatenate(path,axis=1),np.float64))
    data=g.array(np.zeros((n,ne,4),F))
    assert 8*ne<=256
    kernels=[g.kernel('prescribe',8*ne,[8*ne,b.it,history,b.u,b.v],threads=256), b.kernel(1.),
             g.kernel('inspect',128,[ne,b.it,b.state,b.force,data])]
    batch=g.batch(kernels,64)
    for _ in range(n//64):
        batch()
    g.sync()
    events=b.event.read()
    track=data.read()
    report=[]
    for j,(i,t,l) in enumerate(cases):
        init,cut,_,bad=map(int,events[j])
        p,ref,p0,pf=reference[j]
        valid=slice(0,cut-2 if cut else n)
        error=np.max(abs(track[valid,j,0]-ref[1:][valid]))/abs(ref).max()
        row=dict(metal=GRADES[i],mode=t,L_mm=l,force_error=float(error))
        if t=='compression':
            assert init==cut==0 and np.max(track[:,j,2])==0, (t,events[j])
        else:
            row.update(expected_onset=p0,measured_onset=float(p[init]),expected_cut=pf,
                       measured_cut=float(p[cut]))
            assert abs(p[init]-p0)<.001 and abs(p[cut]-pf)<.001, row
            assert np.all(track[cut-1:,j,0]==0) and cut<n
        assert bad==0 and error<.002, (row,events[j])
        report.append(row)
    assert not events[-1].any()
    peak=float(abs(track[:,-1,0]).max())
    assert peak<.1, peak
    g.reset()
    return dict(path_checks=report,rotation_135deg_max_face_force_N=peak)


def contact_check(g,distributed=False):
    """Independent virtual work and wrench checks for the sliding interface."""
    from .press import Config, Press
    p=Press(g,Config(grid=2))
    m=p.mesh
    x=m.xyz
    na=len(p.axis)
    nr=8*(m.level+1)
    a,b,c=p.links[:na,:3].astype(int).T
    k,r=p.links[:na,4:].T
    near,far=p.axis.T
    v=x[b]-x[c]
    t=np.arctan2(v[:,2],v[:,0])

    def normalize(y):
        return y/np.linalg.norm(y,axis=1)[:,None]

    def energy(u):
        # For this constructed motion the slave nodes are between pin j and j+1.
        y=x+u
        if distributed:
            points=y[b].reshape(-1,nr,3)
            phase=t.reshape(-1,nr,1)
            mean=points.mean(axis=1)
            B1=(points*np.cos(phase)).mean(axis=1)
            B2=(points*np.sin(phase)).mean(axis=1)
            N=np.repeat(normalize(np.cross(B1,B2)),nr,axis=0)
            origin=np.repeat(mean,nr,axis=0)
        else:
            N=normalize(y[near]-y[far])
            origin=y[c]
        B=y[b]-origin
        A=y[a]-origin
        def length(w):
            return np.linalg.norm(np.cross(w,N),axis=1)
        def cyclic(y):
            return np.roll(y.reshape(-1,nr,*y.shape[1:]),-1,axis=1).reshape(y.shape)
        d0=(np.cross(B,A)*N).sum(axis=1)
        d1=(np.cross(A,cyclic(B))*N).sum(axis=1)
        assert min(d0.min(),d1.min())>.1
        dr=length(B)-np.linalg.norm(x[b]-x[c],axis=1)
        gap=r*(d1*dr+d0*cyclic(dr))/(d0+d1)-(length(A)-np.linalg.norm(x[a]-x[c],axis=1))
        return np.sum(.5*k*np.maximum(gap,0)**2)

    def forces(u):
        p.b.u.write(np.ascontiguousarray(u,F))
        for kernel in p.kernels[1:3]:kernel()
        g.sync()
        allforce=p.b.force.read()[p.b.ne*8:].astype(float)
        f=np.zeros_like(x)
        np.add.at(f,p.links[:na,:3].astype(int).ravel(),allforce[:3*na])
        np.add.at(f,p.axis.ravel(),allforce[3*len(p.links):])
        assert not p.bad.read()[0]
        return f

    y=x.copy()
    theta=.121
    tilt=.135
    R=np.array([[1,0,0],[0,np.cos(tilt),-np.sin(tilt)],[0,np.sin(tilt),np.cos(tilt)]])
    T=np.array([[np.cos(theta),0,-np.sin(theta)],[0,1,0],[np.sin(theta),0,np.cos(theta)]])
    y[a]=x[c]+(x[a]-x[c])@T.T
    y[b]=x[b]+v*(.0008*np.cos(2*t))[:,None]
    n=normalize(y[a]-x[c])
    f0=forces((y+.0)@R.T-x)
    y[a]+=.1*n
    free=forces(y@R.T-x)
    assert np.max(abs(free))==0
    y[a]-=(.13+.003*np.sin(t))[:,None]*n
    u=y@R.T-x
    f=forces(u)
    norm=np.linalg.norm(f,axis=1).sum()
    resultant=np.linalg.norm(f.sum(axis=0))/norm
    moment=np.linalg.norm(np.cross(x+u,f).sum(axis=0))/(norm*75)
    direction=np.random.default_rng(704).normal(size=x.shape)
    direction[a]+=n@R.T
    h=1e-6
    fd=(energy(u-h*direction)-energy(u+h*direction))/(2*h)
    error=abs((f*direction).sum()/fd-1)
    assert resultant<1e-6 and moment<1e-6 and error<.001 and np.max(abs(f0))>0
    g.reset()
    return dict(force_imbalance=float(resultant),moment_imbalance=float(moment),
                virtual_work_error=float(error),open_force_N=float(np.max(abs(free))))


def all_checks(g):
    out=checks(g)
    out['sliding']=contact_check(g)
    return out


if __name__=='__main__':
    g=device()
    results=all_checks(g)
    g.close()
    print(json.dumps(results,indent=2))
