"""Use the original ring traction and hull-contact kernels for 40-point stations."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import numpy as np

from . import force_ramp as rig
from .gpu import Device
from .ring import RingDevice

HERE=Path(__file__).parent
KERNELS=('solid.cu','ring.cu','hull.cu','force_ramp.cu','wide_ring.cu')


def digest():
    h=sha256()
    for name in ('wide_ring.py','wide_ring.cu','fourth.py'):
        h.update((HERE/name).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


@dataclass(frozen=True)
class WideProgram(rig.Program):
    ring_sha256: str=digest()


def station_kernel(device,nr,count,args):
    if nr not in (16,24,32,40) or not count or count%nr:raise ValueError('station count')
    return Device.kernel(device,'wide_frames',32*(count//nr),[nr,*args],32)


class WideRing(RingDevice):
    """Inserted between HullDevice and RingDevice in the kernel dispatch chain."""
    def kernel(self,name,n,args,threads=128):
        if name!='slide' or args[1]<=32:
            return super().kernel(name,n,args,threads)
        count,nr,_,_,links,_,x,u,*_=args
        assert n==count and nr==40 and count%nr==0
        frame=self.array(np.zeros((count//nr,13),np.float32))
        loads=self.array(np.zeros((count,2,3),np.float32))
        self.ring_extra=[links,x,frame,loads]
        section=station_kernel(self,nr,count,[links,x,u,frame])
        contact=Device.kernel(self,'ring_contact',n,args+[frame,loads],threads)
        def launch():
            section()
            contact()
        return launch


class WideDevice(rig.ForceDevice,WideRing):
    """Keep the signed G1–G3 device sources untouched. Dispatch G4 to this extension."""
    def __init__(self):
        self.guard=self.previous=None
        self.schedule=None
        Device.__init__(self,'\n'.join((HERE/f).read_text(encoding='utf8') for f in KERNELS))
