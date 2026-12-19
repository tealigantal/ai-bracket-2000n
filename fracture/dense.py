"""Surface search with additional bore-edge and face-centre integration samples."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

import numpy as np

from . import press
from .gpu import Device
from .model import F,I
from .sampling import quadrature
from .smooth import stencils,revision as spline_revision
from .surface import SurfaceDevice,HERE

WORK=Path('work/dense')
RELEASE=Path('results/fracture/dense')


def revision():
    h=sha256(spline_revision().encode())
    for p in ['dense.cu','dense.py','sampling.py']:
        h.update((HERE/p).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


class DenseDevice(SurfaceDevice):
    def __init__(self):
        Device.__init__(self,'\n'.join((HERE/p).read_text(encoding='utf8')
                                       for p in ['solid.cu','surface.cu','smooth.cu','dense.cu']))

    @contextmanager
    def setup(self):
        with super().setup():
            old=press.sliding_geometry
            def refine(m,links):
                rows,axis,nr=old(m,links)
                self.rule=quadrature(m,rows,len(axis),nr)
                return rows,axis,nr
            press.sliding_geometry=refine
            try:
                yield
            finally:
                press.sliding_geometry=old

    def kernel(self,name,n,args,threads=128):
        if name=='slide':
            count,nr,ns,nlinks,links,_,_,u,sp,edge,ev,force,watch,_,_,axial,bad,it=args
            faces,owner,ids=self.data
            self.nodes=stencils(faces,nr)
            indices=self.array(self.nodes)
            cp,w,live,kh,back,frac=map(self.array,self.rule)
            size=len(self.rule[0])
            self.choice=self.array(np.full(size,-1,I))
            self.weight=self.array(np.zeros((size,2,4),F))
            self.load=self.array(np.zeros((size,3),F))
            monitor=self.array(np.zeros((size,2),F))
            patches=self.array(np.zeros((len(faces),10,3),F))
            prep=[len(faces),indices,self.array(ids),self.local,u,self.array(owner),ev,patches,bad,it]
            search=[size,nr,len(faces)//2,links,self.local,u,ev,patches,cp,w,live,kh,
                    self.choice,self.weight,self.load,monitor,bad,it]
            bore=[count,ns,links,self.local,u,sp,edge,ev,force,watch,axial,back,frac,self.load,monitor]
            self.pin=[count,ns,nlinks,size,indices,self.choice,self.weight,self.load,force]
            update=Device.kernel(self,'smooth_patches',len(faces),prep)
            project=Device.kernel(self,'dense_search',size*128,search,128)
            collect=Device.kernel(self,'dense_bore',count,bore)
            def launch():
                update()
                project()
                collect()
            return launch
        if name=='regroup':
            return Device.kernel(self,'dense_pin',3*n,self.pin,128)
        return Device.kernel(self,name,n,args,threads)
