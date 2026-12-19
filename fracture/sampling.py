"""Supplementary quadrature on every initial bore face. No parameter fitting."""
import numpy as np
from geometry import FACES
from .model import F,I
from .surface import BUSH


def quadrature(m,rows,count,nr):
    """A composite trapezoidal rule on each face, reduced by incident live cells."""
    ny=count//(2*nr)
    if ny<5:raise ValueError('The coarse bore chord crosses the radius of the smooth pin')
    ids=rows[:count,0].astype(int)
    boundary=set(ids)
    lookup={}
    for k in m.group['arm']:
        for local in FACES:
            face=frozenset(m.cells[k-1,list(local)])
            if face.issubset(boundary):
                assert face not in lookup
                lookup[face]=k-1
    assert len(lookup)==2*nr*(ny-1)
    grid=np.arange(count).reshape(2,ny,nr)
    incident=[{} for _ in range(count)]
    footprint=[]
    weights=[]
    owners=[]
    scale=[]
    pitch=np.pi/nr
    for pin,key in enumerate(('pivot','output')):
        radius=m.design[key][1]/2.
        # At a midpoint the bore skin is a chord, the pin is a cubic.
        # Use their initial separation as the local compression offset.
        mid_gap=(radius+BUSH)*np.cos(pitch)-radius*(9*np.cos(pitch)-np.cos(3*pitch))/8.
        assert 0<mid_gap<BUSH
        K=rows[grid[pin,1,0],4]
        support={}
        for y in range(ny-1):
            for j in range(nr):
                mat=grid[pin,y:y+2][:,[j,(j+1)%nr]].ravel()
                k=lookup[frozenset(ids[mat])]
                for du in (0,1,2):
                    for dv in (0,1,2):
                        where=(2*y+dv,(2*j+du)%(2*nr))
                        support.setdefault(where,[]).append(k)
        for (v,t),near in sorted(support.items()):
            y,j=min(v//2,ny-2),t//2
            mat=grid[pin,y:y+2][:,[j,(j+1)%nr]].ravel()
            a,b=.5*t-j,.5*v-y
            w=np.array([(1.-a)*(1.-b),a*(1.-b),(1.-a)*b,a*b])
            for ix,coef in zip(mat,w,strict=True):
                if coef:incident[ix][len(owners)]=coef
            footprint.append(mat)
            weights.append(w)
            owners.append(near+[-1]*(4-len(near)))
            factor=(.5 if t%2 else .25)*(.5 if v%2 else .25)
            scale.append([K*factor,mid_gap if t%2 else BUSH])
    mat,w,c,s=np.asarray(footprint,I),np.asarray(weights,F),np.asarray(owners,I),np.asarray(scale,F)
    back=np.full((count,9),-1,I)
    coef=np.zeros(back.shape,F)
    for j,q in enumerate(incident):
        back[j,:len(q)]=list(q)
        coef[j,:len(q)]=list(q.values())
    assert np.all(w.sum(1)==1.) and len(c)==2*(2*ny-1)*2*nr
    # The same uniform pressure must generate the same nodal support as
    # the reference discretization, regardless of the number of samples.
    k=s[:,0]*(c>=0).sum(1)
    result=np.bincount(mat.ravel(),weights=(k[:,None]*w).ravel(),minlength=count)
    np.testing.assert_allclose(result,rows[:count,4],rtol=1.e-6)
    np.testing.assert_allclose((k[back]*coef).sum(1),result,rtol=1.e-7)
    return mat,w,c,s,back,coef
