"""Rim-distributed contact sensitivity using the same 3-D assembly and constitutive law."""
import argparse
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import numpy as np

from .gpu import Device
from .series import Config, PROFILE, OFFICIAL, cases, run, source_digest
from .shared import Paced

HERE=Path(__file__).parent
WORK=Path('work/ring')
RELEASE=Path('results/fracture/ring')


def revision():
    h=sha256()
    for p in ['ring.py','ring.cu']:
        h.update((HERE/p).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


class RingDevice(Device):
    """Replace only the two radial contact kernels in the original driver."""
    def __init__(self):
        super().__init__('\n'.join((HERE/p).read_text(encoding='utf8')
                                   for p in ['solid.cu','ring.cu']))

    def kernel(self,name,n,args,threads=128):
        if name=='slide':
            count,nr,_,_,links,_,x,u,*_=args
            if count%nr or nr>32:
                raise ValueError('ring size')
            frame=self.array(np.zeros((count//nr,13),np.float32))
            loads=self.array(np.zeros((count,2,3),np.float32))
            self.ring_extra=[links,x,frame,loads]
            section=super().kernel('frames',32*(count//nr),[nr,links,x,u,frame],32)
            contact=super().kernel('ring_contact',n,args+[frame,loads],threads)
            def launch():
                section()
                contact()
            return launch
        if name=='regroup':
            return super().kernel('ring_gather',n,args+self.ring_extra,threads)
        return super().kernel(name,n,args,threads)


def simulate(profiles,offsets,names,duty=.62,dest=WORK):
    if not 0<duty<=1:raise ValueError('duty')
    dest.mkdir(parents=True,exist_ok=True)
    signature=dest/'variant.txt'
    digest=revision()
    if signature.exists() and signature.read_text(encoding='ascii').strip()!=digest:
        raise ValueError('Source changed. Use separate directory.')
    signature.write_text(digest+'\n',encoding='ascii',newline='\n')
    dev=Paced(RingDevice(),duty)
    try:
        for name,cfg in cases(profiles,offsets,names):
            if cfg.sliding!=1:
                raise ValueError('Distributed contact requires sliding')
            cfg=replace(cfg,sliding=2)
            path=dest/(name+'.npz')
            need_frames=name.endswith('-main') and cfg.offset>=0
            if path.exists():
                with np.load(path,allow_pickle=False) as data:
                    if data['digest'].item()!=source_digest(cfg):
                        raise ValueError('Different inputs for '+name)
                if need_frames and not (dest/(name+'-frames.npz')).is_file():
                    raise ValueError('Missing frames for '+name)
                continue
            run(dev,name,cfg,dest,need_frames,1.)
    finally:
        dev.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profiles',nargs='+',choices=list(PROFILE),default=['main'])
    parser.add_argument('--offsets',nargs='+',type=int,choices=[0,35,-35],default=[0])
    parser.add_argument('--names',nargs='+',choices=list(OFFICIAL),default=list(OFFICIAL))
    parser.add_argument('--duty',type=float,default=.62)
    parser.add_argument('--dest',type=Path,default=WORK)
    flags=parser.parse_args()
    simulate(flags.profiles,flags.offsets,flags.names,flags.duty,flags.dest)
