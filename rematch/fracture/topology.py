"""Post-erosion connectivity on the original metal continuum, without contact edges."""
from functools import lru_cache

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from bench import entry
from mesh import Assembly
from .model import parts


def connected(n,cells,start,end):
    """Even a single shared surviving vertex counts as connected (conservative)."""
    if not len(cells):
        return False
    a,b=cells[:,0].repeat(7),cells[:,1:].ravel()
    graph=coo_matrix((np.ones(len(a),np.uint8),(a,b)),shape=(n,n)).tocsr()
    _,lab=connected_components(graph,directed=False)
    return bool(np.intersect1d(lab[start],lab[end]).size)


def failure_step(m,dead,region,start,end):
    """Binary search the monotonically shrinking set of live bricks."""
    ids=np.flatnonzero(region)
    d=dead[ids]
    t=np.unique(d[d>0])
    if not len(t):
        return None
    def ok(k):
        return connected(len(m.xyz),m.cells[ids[(d==0)|(d>k)]],start,end)
    if ok(t[-1]):
        return None
    if not ok(0):
        raise ValueError('invalid initial path')
    a,b=-1,len(t)-1
    while b-a>1:
        mid=(a+b)//2
        if ok(t[mid]):a=mid
        else:b=mid
    return int(t[b])


@lru_cache(maxsize=12)
def geometry(name,grid):
    m=Assembly(entry(name),grid)
    p=parts(m)[0]
    cx,cy,cz=m.centres.T
    x,y,z=m.xyz.T
    arm=p==0
    band=arm&(cx>57)&(cx<93)
    left=x==57
    right=x==93
    # Negative and positive z ligaments in the annulus around the output pin.
    # Terminals are disjoint and the partition matches element boundaries.
    tests={
        'negative_z':(band&(cz<0),left&(z<=0),right&(z<=0)),
        'positive_z':(band&(cz>0),left&(z>=0),right&(z>=0)),
        'arm_span':(arm,x==18,x==270),
        'output_pin':(p==5,y==-15,y==15),
        'pivot_pin':(p==4,y==-24,y==24),
    }
    # Pin bore nodes belonging to the arm. No contact edges in this graph.
    ring=np.zeros(len(m.xyz),bool)
    for (fam,xx,yy,zz),j in m.ids.items():
        if fam!='arm':continue
        if any(abs(np.hypot(xx-at,zz)-(m.design[key][1]/2+.1))<1.e-6
               for at,key in [(0,'pivot'),(75,'output')]):
            ring[j-1]=True
    for offset in (0,-35,35):
        patch=np.zeros(len(m.xyz),bool)
        patch[np.array(list(m.weights(offset)))-1]=True
        tests['shoe_free_'+str(offset)]=((p==0)|(p==1),patch,ring)
    for name,(region,start,end) in tests.items():
        if not connected(len(x),m.cells[region],start,end):
            raise ValueError('path missing from original geometry: '+name)
    return m,p,tests


def paths(cfg,dead):
    m,p,tests=geometry(cfg.name,cfg.grid)
    out={}
    for name,test in tests.items():
        if name.startswith('shoe_free_'):
            if name!='shoe_free_'+str(cfg.offset):continue
            name='shoe_free'
        out[name]=failure_step(m,dead,*test)
    return out
