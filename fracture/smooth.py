"""Cubic pin traces with a linear axial ruling for a separate guarded contact study."""
from hashlib import sha256
from pathlib import Path

import numpy as np

from .gpu import Device
from .surface import SurfaceDevice, HERE, BUSH, revision as base_revision
from .model import F,I


WORK=Path('work/smooth')
RELEASE=Path('results/fracture/smooth')


def revision():
    h=sha256(base_revision().encode())
    for p in ['smooth.cu','smooth.py']:
        h.update((HERE/p).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


def stencils(faces,nr):
    """Get four consecutive angular nodes at each of two adjacent y stations."""
    q=faces.reshape(2,-1,nr,4).copy()
    k=(np.arange(q.shape[1])[:,None]+np.arange(nr))%2!=0
    q[:,k,:]=np.roll(q[:,k,:],1,axis=-1)
    assert np.array_equal(q[:,:, :,3],np.roll(q[:,:,:,0],-1,axis=2))
    assert np.array_equal(q[:,:,:,2],np.roll(q[:,:,:,1],-1,axis=2))
    assert np.array_equal(q[:,1:,:,0],q[:,:-1,:,1])
    return np.stack([np.roll(q[:,:,:,:2],i,axis=2) for i in (1,0,-1,-2)],
                    axis=-1).reshape(len(faces),2,4).copy()


class SmoothDevice(SurfaceDevice):
    def __init__(self):
        Device.__init__(self,'\n'.join((HERE/p).read_text(encoding='utf8')
                                       for p in ['solid.cu','surface.cu','smooth.cu']))

    def kernel(self,name,n,args,threads=128):
        if name=='slide':
            count,nr,_,nlinks=args[:4]
            faces,owner,ids=self.data
            self.nodes=stencils(faces,nr)
            indices=self.array(self.nodes)
            self.choice=self.array(np.full(count,-1,I))
            self.weight=self.array(np.zeros((count,2,4),F))
            self.gather=[nlinks,indices,self.choice,self.weight]
            patches=self.array(np.zeros((len(faces),10,3),F))
            prep=[len(faces),indices,self.array(ids),self.local,args[7],self.array(owner),
                  args[10],patches,args[16],args[17]]
            update=Device.kernel(self,'smooth_patches',len(faces),prep,128)
            search=[len(faces)//2,patches,self.choice,self.weight,float(BUSH)]
            args=[*args[:6],self.local,*args[7:]]
            compute=Device.kernel(self,'smooth_search',count*128,args+search,128)
            def launch():
                update()
                compute()
            return launch
        if name=='regroup':
            return Device.kernel(self,'smooth_gather',3*n,args+self.gather,128)
        return Device.kernel(self,name,n,args,threads)
