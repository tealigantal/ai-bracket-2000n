"""Inputs for the supplementary fracture experiment; all lengths in mm."""
import math
from pathlib import Path

import numpy as np

from design import BUSH, CENTRE, STOCK
from elastic import SIGNS
from .gpu import Device

F = np.float32
I = np.int32
SIDE = {'left':'cheeks', 'right':'cheeks'}
PARTS = ('arm','pad','left','right','pivot','output')
# s(0), s(.01), s(.04), s(p3), p3, Hpost, onset at eta=1/3, uf, Dcrit.
# These are numerical proxies, not measurements of any entrant's parts.
# See MATERIALS.md for definitions and ranges of validity. Material IDs match
# solid.cu. A missing material must always fail loudly.
GRADES = ('S','Q','H','A','P')
P_UTS = 131.08*(1+.0377)
P_ONSET = math.log1p(.0377)-P_UTS/9228
P_UF = 2*(60+P_UTS)*P_ONSET/P_UTS # assumed 2 mm band, triangular softening
BASE = np.array([[355,375,455,565,.17,470,.17,.91,.21],
                 [750,785,815,840,.06,805,.06,.435,.37],
                 [680,701,734,759.2,.0556,478,.059,.435,.37],
                 [250,261.57,280.12,317.92,.13,270,.13,.477,.20],
                 [60,60+(P_UTS-60)/3,60+2*(P_UTS-60)/3,P_UTS,
                  P_ONSET,0,P_ONSET,P_UF,1]],float)
SCENARIOS = {
    'base': (1.,1.,1.),
    'short': (.65,.5,1.),
    'long': (1.35,1.5,1.),
    'soft': (1.,1.,.65),
    'hard': (1.,1.,1.35),
}


def metals(case):
    a,b,h = SCENARIOS[case]
    table = BASE.copy()
    table[:,6] *= a
    table[:,7] *= b
    table[:,1:4] = table[:,0,None]+(table[:,1:4]-table[:,0,None])*h
    table[:,5] *= h
    return table.astype(F)


def device():
    return Device(Path(__file__).with_name('solid.cu').read_text(encoding='utf8'))


def pack(*fields):
    """AoS of 32-bit int/float fields."""
    return np.stack([np.ascontiguousarray(x, dtype=I if np.asarray(x).dtype.kind in 'uib'
                                          else F).view(F) for x in fields],axis=-1)


def jacobians(x,cells):
    ref=x[cells].transpose(0,2,1)
    jac=[]
    for a in SIGNS/math.sqrt(3):
        n=(1+SIGNS*a)/2
        jac.append(ref@(SIGNS*np.roll(n,1,1)*np.roll(n,-1,1)/2))
    j=np.stack(jac,axis=1)
    det=np.linalg.det(j)
    if not np.all(det>0):
        raise ValueError('invalid reference geometry')
    metric=2/np.sqrt(np.sum(np.linalg.inv(j)**2,axis=(2,3)))
    return det,metric


class Solid:
    """Device arrays are owned by the current Device until reset()."""
    def __init__(self,g,x,cells,mat,case,links=0,extra=0):
        self.g=g
        self.x=np.asarray(x,float)
        self.cells=np.asarray(cells,I)
        self.mat=mat
        if min(mat)<0 or max(mat)>=len(GRADES):raise ValueError('unknown GPU grade')
        self.ne=len(cells)
        det,h=jacobians(self.x,self.cells)
        self.hmin=float(h.min())
        self.vol=det.sum(axis=1)
        self.det=det
        self.ref=g.array(self.x.astype(F))
        self.conn=g.array(self.cells)
        self.det0=g.array(det.astype(F))
        self.table=g.array(metals(case))
        self.data=g.array(pack(np.cbrt(self.vol),np.array(mat,I)))
        self.u=g.array(np.zeros(self.x.shape,F))
        self.v=g.array(np.zeros(self.x.shape,F))
        self.state=g.array(np.zeros((self.ne,8,12),F))
        self.event=g.array(np.zeros((self.ne,4),I))
        self.force=g.array(np.zeros((self.ne*8+3*links+extra,3),F))
        self.ratio=g.array(np.ones((self.ne,8),F))
        self.it=g.array(np.ones(1,I))

    def kernel(self,dt,local=.05):
        return self.g.kernel('solid',self.ne*8,
                             [self.ne,self.it,float(dt),self.conn,self.ref,self.u,self.v,
                              self.det0,self.table,self.data,self.state,self.event,
                              self.force,self.ratio,float(local)])


def interfaces(m,kn=100000.,kt=200000.):
    """Rebuild m's paired interfaces, including matching quadrature areas."""
    rows=[]
    b=m.width
    t=m.design['cheeks'][1]
    g=m.level
    for i,eq in enumerate(m.equations):
        if i in m.bearings:
            pin,area=m.bearings[i]
            x=CENTRE[pin]
            r=m.design[pin][1]/2
            # The radial MPC has two nonzero terms at the axes, four elsewhere.
            a=next(k for k,_,w in eq if abs(m.xyz[k-1,0]-x)**2+m.xyz[k-1,2]**2>(r+.05)**2)
            s=next(k for k,_,w in eq if k!=a)
            y=m.xyz[a-1,1]
            c=m.at(pin,x,y,0)
            rows.append((a-1,s-1,c-1,0,kn*area,(r+BUSH)/r))
        elif eq[0][1] in (1,2):
            (a,j,_),(s,_,w),(c,_,_)=eq
            x,y,_=m.xyz[c-1]
            if (y and j==2) or (not y and j==1):
                continue
            r=m.design['pivot' if x==0 else 'output'][1]/2
            da=2*math.pi*r/(8*g+8)
            if y:
                pitch=t/g*(.5 if abs(y)==12 or abs(y)==12+t else 1.)
            else:
                pitch=b/(2*g)
            rows.append((a-1,s-1,c-1,1 if y else 2,kt*da*pitch,-w))
    rows=np.asarray(rows,float)
    assert np.sum(rows[:,3]==0)==len(m.bearings)
    assert np.sum(np.where(rows[:,3]==1,3,1))==len(m.equations)
    return rows


def adjacency(n,cells,links,axis=None):
    ids=np.r_[cells.ravel(),links[:,:3].astype(I).ravel()]
    if axis is not None:
        ids=np.r_[ids,axis.ravel()]
    edge=np.argsort(ids,kind='stable').astype(I)
    start=np.r_[0,np.cumsum(np.bincount(ids,minlength=n))]
    return np.stack([start[:-1],start[1:]],axis=-1).astype(I),edge


def parts(m):
    p=np.full(len(m.cells),-1,I)
    mat=p.copy()
    for k,group in enumerate(PARTS):
        indices=np.array(m.group[group])-1
        p[indices]=k
        label=m.design[SIDE.get(group,group)][0]
        mat[indices]=GRADES.index(label)
    assert min(p)>=0 and min(mat)>=0
    return p,mat


def nodal_mass(m,mat):
    rho=np.array([STOCK[k].rho*1e-3 for k in GRADES])  # g/mm³, g·mm/ms² = N
    return np.bincount(m.cells.ravel(),weights=np.repeat(rho[mat]*m.vol/8,8))

def sliding_geometry(m,links):
    """Order radial links on each axial station; use a two-station shaft tangent."""
    nr=8*(m.level+1)
    rows=[]
    axis=[]
    for pin in ('pivot','output'):
        x=CENTRE[pin]
        ys=sorted(y for f,xx,y,z in m.ids if f==pin and xx==x and z==0.)
        for j,y in enumerate(ys):
            if abs(y)>m.width/2:continue
            c=m.at(pin,x,y,0)-1
            ring=links[(links[:,3]==0)&(links[:,2]==c)]
            if len(ring)!=nr:raise ValueError('inconsistent pin ring')
            rows.extend(ring)
            axis.extend([(m.at(pin,x,ys[j-1],0)-1,m.at(pin,x,ys[j+1],0)-1)]*nr)
    return (np.vstack((np.array(rows),links[links[:,3]!=0])),
            np.ascontiguousarray(axis,I),nr)
