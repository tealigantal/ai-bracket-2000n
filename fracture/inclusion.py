"""Check whether both surviving trilinear cells actually contain a common cube.

The convex-envelope test can have false positives on warped hexes. A positive
certificate here uses only shape functions at the corners of two local boxes.
The nonlinear optimizer merely proposes candidates and is not used by verify().
"""
import json
import math
import re

import numpy as np
from scipy.optimize import minimize

from elastic import SIGNS
from .cinema import array
from .evidence import RESULT,dump,load
from .topology import geometry

FILE=RESULT/'inclusion.json'
ROUND=.00501


def shape(u):
    return np.prod(1.+np.asarray(u)[...,None,:]*SIGNS,axis=-1)/8.


def derivative(x,u):
    fac=1.+u*SIGNS
    return x.T@(SIGNS*np.roll(fac,1,axis=1)*np.roll(fac,2,axis=1))/8.


def bound(x,point,c,rad):
    """Sufficient Brouwer condition on an axis-aligned reference cube."""
    if not 0<rad<1.-abs(c).max():return -1.
    a=np.linalg.inv(derivative(x,c))
    if np.linalg.cond(a)>1.e5:return -1.
    y=c+SIGNS*rad
    # T(y) = y - A (X(y) - target) is multiaffine, so every component
    # is bounded above and below by its values at the eight corners.
    disp=y-c-(shape(y)@x-point)@a.T
    left=rad-np.abs(disp).max(axis=0)
    return float(np.min(left/np.abs(a).sum(1)))-ROUND


def candidate(bodies):
    x,z=bodies
    def fun(p):
        return -(p[6]-.0001*(p[:6]@p[:6]))
    def same(p):
        return shape(p[:3])@x-shape(p[3:6])@z
    def margin(p):
        v=p[:6]
        return np.r_[1-p[6]-v,1-p[6]+v]
    fit=minimize(fun,np.zeros(7),method='SLSQP',bounds=[(-1.,1.)]*6+[(0.,1.)],
                 constraints=[dict(type='eq',fun=same),dict(type='ineq',fun=margin)],
                 options={'maxiter':100,'ftol':1.e-10})
    if fit.x[6]<=0:return None
    uv=fit.x[:6].reshape(2,3).round(9)
    point=((shape(uv[0])@x+shape(uv[1])@z)/2).round(9)
    sizes=[]
    estimates=[]
    for cell,c in zip(bodies,uv,strict=True):
        limit=1.-np.abs(c).max()
        scores=[(bound(cell,point,c,rad),rad)
                for rad in np.round(np.linspace(.05,.999,42)*limit,9)]
        score,size=max(scores)
        sizes.append(float(size))
        estimates.append(score)
    width=math.floor((min(estimates)-1.e-7)*20000)/10000.
    if width<=0:return None
    return dict(point_mm=point.tolist(),centres=uv.tolist(),half_sides=sizes,cube_edge_mm=width)


def validate(a,b,c):
    assert c['cube_edge_mm']>0
    for cell,u,h in zip((a,b),c['centres'],c['half_sides'],strict=True):
        r=bound(cell,np.array(c['point_mm']),np.array(u),h)
        assert .5*c['cube_edge_mm']+1.e-8<r


def cases():
    folder=RESULT/'extended'
    page=(folder/'extension.html').read_text(encoding='utf8')
    data=json.loads(re.search(r'<script id="payload" type="application/json">(.*?)</script>',page).group(1))
    for c in load(folder/'interference.json')['cases']:
        key=c['name']
        q=data[key]
        m,p,_=geometry(key,2)
        steps=[s[0] for s in q['frames']]
        u=np.zeros((len(steps),len(m.xyz),3),np.int32)
        u[1:,:,[0,2]]=array(q['delta'],'<i2').reshape(len(steps)-1,-1,2)
        u[1:,:,1]=array(q['deltaY'],'<i2').reshape(len(steps)-1,-1)
        yield ('ring',key,m,p,steps,u.cumsum(0),array(q['dead'],'<i4'),c['samples'])
    for solver in ('surface','smooth','dense','hull'):
        folder=RESULT/solver
        if not (folder/'interference.json').is_file():continue
        for c in load(folder/'interference.json'):
            key=c['case']
            name=key.split('-')[0]
            q=load(folder/'snapshots'/(key+'.json'))
            m,p,_=geometry(name,2)
            steps=q['steps']
            u=np.zeros((len(steps),len(m.xyz),3),np.int32)
            u[1:]=array(q['delta_xyz_gzip'],q['dtype']).reshape(len(steps)-1,-1,3)
            loc=folder/'extended' if q['extension'] else folder
            dead=np.zeros(len(m.cells),int)
            for i,t,*_ in load(loc/'cases'/(key+'.json'))['deleted']:dead[i-1]=t
            yield (solver,name,m,p,steps,u.cumsum(0),dead,c['samples'])


def samples():
    for solver,name,m,p,steps,u,dead,rows in cases():
        # Include every stored frame with an envelope deficit above uncertainty.
        assert steps==[r[0] for r in rows]
        for i,(step,h,ndrop,nnear,nlarge,d,eid,pid) in enumerate(rows):
            if not nlarge:continue
            assert d>.01739
            ids=np.array([eid,pid])-1
            assert p[ids[0]]<=1 and p[ids[1]]==5
            assert ((dead[ids]==0)|(dead[ids]>step)).all()
            nodes=m.cells[ids]
            yield dict(solver=solver,name=name,step=step,head_mm=h,removed=ndrop,
                       nominal_deficit_mm=d,cells=[eid,pid]),m.xyz[nodes]+u[i,nodes]*.01


def save():
    items=[]
    for meta,bodies in samples():
        cert=candidate(bodies)
        if cert:validate(*bodies,cert)
        items.append(dict(**meta,certificate=cert))
    dump(FILE,items)


def verify():
    count=0
    for item,(meta,bodies) in zip(load(FILE),samples(),strict=True):
        cert=item.pop('certificate')
        assert meta==item
        if cert:
            validate(*bodies,cert)
            count+=1
    # Positive and negative synthetic controls, including disjoint cells.
    a=SIGNS.astype(float)
    b=a+np.array([1.9,.3,.4])
    validate(a,b,dict(cube_edge_mm=.04,point_mm=[.95,.15,.2],
                       centres=[[.95,.15,.2],[-.95,-.15,-.2]],half_sides=[.04,.04]))
    assert bound(a,[1.1,0,0],np.array([.94,0,0]),.049)<0
    print('Verified',count,'interior overlap certificates')


if __name__=='__main__':
    save()
    verify()
