"""Guarded 3D contact variant, kept separate from the two ring approximations."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

import numpy as np

from design import BUSH, CENTRE
from geometry import FACES
from . import press
from .gpu import Device
from .model import I, sliding_geometry

HERE=Path(__file__).parent
WORK=Path('work/surface')
RELEASE=Path('results/fracture/surface')


def revision():
    h=sha256()
    for p in ['surface.cu','surface.py']:
        h.update((HERE/p).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


def surface_geometry(m,links):
    """Preserve bore integration points and reuse the tangent slots for extra rim nodes."""
    rows,axis,nr=sliding_geometry(m,links)
    count=len(axis)
    half=count//2
    ny=half//nr
    assert ny==2*m.level+1
    active=rows[:count,1].astype(I)
    extra=[]
    faces=[]
    owners=[]
    for t,pin in enumerate(('pivot','output')):
        mid=active[half*t:half*(t+1)].reshape(ny,nr)
        x=CENTRE[pin]
        ys=sorted(y for f,xx,y,z in m.ids if f==pin and xx==x and z==0)
        origin=ys.index(0.)
        side=3*m.level+1
        stations=ys[origin-side:origin+side+1]
        assert len(stations)==3*ny
        points=m.xyz[mid[0]]
        expected=np.array([[m.at(pin,a,y,c)-1 for a,_,c in points] for y in stations],I)
        assert np.array_equal(expected[ny:2*ny],mid)
        ends=np.vstack([expected[:ny],expected[2*ny:]])
        extra.append(ends)
        a=np.arange(half*t,half*(t+1)).reshape(ny,nr)
        b=np.arange(count*(t+1),count*(t+2)).reshape(2*ny,nr)
        ring=np.vstack([b[:ny],a,b[ny:]])
        boundary=set(expected.ravel())
        lookup={}
        for k in m.group[pin]:
            for local in FACES:
                s=frozenset(m.cells[k-1,list(local)])
                if s.issubset(boundary):
                    assert s not in lookup
                    lookup[s]=k-1
        # Mirrored diagonals about y=0, alternating along and around the shaft.
        for y in range(3*ny-1):
            for j in range(nr):
                loc=[(y,j),(y+1,j),(y+1,(j+1)%nr),(y,(j+1)%nr)]
                if (j+y)%2:loc=loc[1:]+loc[:1]
                faces.append([ring[index] for index in loc])
                owners.append(lookup[frozenset(expected[index] for index in loc)])
    axis=np.vstack(extra).reshape(count,2).copy()
    ids=np.r_[active,axis.ravel()]
    faces=np.asarray(faces,I)
    owners=np.asarray(owners,I)
    assert len(np.unique(ids))==3*count and len(np.unique(owners))==len(faces)
    assert np.array_equal(np.unique(faces),np.arange(3*count))
    for tri in ([0,1,2],[0,2,3]):
        z=m.xyz[ids[faces[:,tri]]]
        n=np.cross(z[:,1]-z[:,0],z[:,2]-z[:,0])
        mid=z.mean(1)
        mid[:,1]=0
        mid[len(mid)//2:,0]-=CENTRE['output']
        assert ((n*mid).sum(1)>0).all()
    return (rows,axis,nr),(faces,owners,ids)


class SurfaceDevice(Device):
    def __init__(self):
        super().__init__('\n'.join((HERE/p).read_text(encoding='utf8')
                                   for p in ['solid.cu','surface.cu']))

    @contextmanager
    def setup(self):
        """Only this standalone process redirects the driver's geometry builder."""
        if press.sliding_geometry is not sliding_geometry:
            raise RuntimeError('nested surface interface builder')
        def configure(m,links):
            result,self.data=surface_geometry(m,links)
            # Shift each pin and its own bore to a common local x origin before
            # conversion to float32. This avoids cancellation around x=75 mm.
            xyz=m.xyz.copy()
            xyz[xyz[:,0]>CENTRE['output']/2,0]-=CENTRE['output']
            self.local=self.array(xyz.astype(np.float32))
            return result
        press.sliding_geometry=configure
        try:
            yield
        finally:
            press.sliding_geometry=sliding_geometry

    def batch(self,kernels,steps):
        self.call('cuCtxSynchronize')
        return super().batch(kernels,steps)

    def kernel(self,name,n,args,threads=128):
        if name=='slide':
            count,nr,_,nlinks=args[:4]
            faces,owner,ids=self.data
            assert len(ids)==count*3 and len(faces)%2==0
            self.choice=self.array(np.full((count,4),-1,I))
            self.weight=self.array(np.zeros((count,3),np.float32))
            self.gather=[nlinks,self.choice,self.weight]
            search=[len(faces)//2,self.array(faces),self.array(owner),self.array(ids),
                    self.choice,self.weight,float(BUSH)]
            args=[*args[:6],self.local,*args[7:]]
            return super().kernel('surface_search',count*128,args+search,128)
        if name=='regroup':
            return super().kernel('surface_gather',3*n,args+self.gather,128)
        return super().kernel(name,n,args,threads)
