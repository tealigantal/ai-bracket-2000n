"""Supplementary continuity test. A neighbour must share a four-node face."""
from functools import lru_cache

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from geometry import FACES
from .topology import geometry


@lru_cache(maxsize=12)
def graph(name,grid):
    m,parts,tests=geometry(name,grid)
    faces=m.cells[:,FACES].reshape(-1,4)
    keys=np.sort(faces,axis=1)
    order=np.lexsort(keys.T)
    same=np.flatnonzero(np.all(np.diff(keys[order],axis=0)==0,axis=1))
    assert not np.any(np.diff(same)==1)
    a=order[same]//6
    b=order[same+1]//6
    assert np.all(a!=b)
    ends={}
    def terminals(nodes):
        hit=np.all(nodes[faces],axis=1)
        return hit.reshape(-1,6).any(axis=1)
    for key,(region,start,finish) in tests.items():
        ends[key]=region,terminals(start),terminals(finish)
    return a,b,ends


def separate(name,grid,offset,dead):
    a,b,ends=graph(name,grid)
    def first(region,start,finish):
        def is_joined(k):
            live=region & ((dead==0)|(dead>k))
            A=np.flatnonzero(live&start)
            B=np.flatnonzero(live&finish)
            if not (len(A) and len(B)):return False
            ok=live[a]&live[b]
            G=coo_matrix((np.ones(ok.sum(),np.uint8),(a[ok],b[ok])),
                         shape=(len(dead),len(dead)))
            _,component=connected_components(G,directed=False)
            return np.intersect1d(component[A],component[B]).size>0
        when=np.unique(dead[region&(dead>0)])
        if not len(when) or is_joined(when[-1]):return None
        if not is_joined(0):raise ValueError('disconnected before loading')
        i,j=-1,len(when)-1
        while j-i>1:
            mid=(i+j)//2
            if is_joined(when[mid]):i=mid
            else:j=mid
        return int(when[j])
    results={}
    for key,args in ends.items():
        if key.startswith('shoe_free_'):
            if key!='shoe_free_'+str(offset):continue
            key='shoe_free'
        results[key]=first(*args)
    return results


def check(name,grid):
    """Intact, single-sided cut and full cut. The two cuts are synthetic controls."""
    m,part,tests=geometry(name,grid)
    dead=np.zeros(len(m.cells),int)
    dead[tests['negative_z'][0]]=10
    dead[tests['positive_z'][0]]=20
    split=separate(name,grid,0,dead)
    assert split['negative_z']==10 and split['positive_z']==20
    assert split['arm_span']==20 and split['shoe_free']==20
    assert split['output_pin'] is None and split['pivot_pin'] is None
    dead[part==4]=15
    dead[part==5]=30
    for side in (0,-35,35):
        split=separate(name,grid,side,dead)
        assert split['output_pin']==30 and split['pivot_pin']==15
        assert split['shoe_free']==20
