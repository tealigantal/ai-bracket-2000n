"""Repeat selected force histories with more frequent broad-phase updates."""
import argparse
from contextlib import contextmanager
from dataclasses import asdict,dataclass
from hashlib import sha256
from pathlib import Path

from . import force_ramp as rig
from .force_levels import BASE,PROFILES as ORIGINAL,CROSS as PRIOR_CROSS

SOURCE=sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()


@dataclass(frozen=True)
class Refreshed(rig.Program):
    candidate_steps: int=16
    driver_sha256: str=SOURCE


REFERENCE={'rapidG1':'coarse','pauseG1':'hold15G1'}
SPECIAL={key:Refreshed(**asdict(ORIGINAL[base])) for key,base in REFERENCE.items()}
PROFILES={**ORIGINAL,**SPECIAL}
CROSS={**PRIOR_CROSS,'pauseG1':'rapidG1'}


class Refresh:
    """Change list construction only. Still check every intervening step."""
    def __init__(self,launch,stride):
        if not isinstance(stride,int) or stride<=0 or 64%stride:
            raise ValueError('candidate interval must divide the captured graph')
        self.launch=launch
        self.stride=stride
        self.calls=0

    def __call__(self,first):
        assert self.calls<64 and first==(self.calls==0)
        self.launch(self.calls%self.stride==0)
        self.calls+=1


class RefinedDevice(rig.ForceDevice):
    def kernel(self,name,n,args,threads=128):
        fn=super().kernel(name,n,args,threads)
        if name=='slide':
            assert type(self.schedule) is Refreshed
            self.counter=Refresh(self.guard.launch,self.schedule.candidate_steps)
            self.guard.launch=self.counter
        return fn

    def batch(self,kernels,steps):
        run=super().batch(kernels,steps)
        assert self.counter.calls==steps==64
        return run

    def reset(self):
        # Release the bound-method cycle created for this graph.
        if self.guard is not None:
            del self.guard.launch
            self.counter=None
        super().reset()


@contextmanager
def registered():
    """Use the unchanged signed force driver inside a single CLI process."""
    original=rig.ForceDevice
    assert rig.PROFILES==BASE and ORIGINAL.keys().isdisjoint(SPECIAL)
    assert RefinedDevice.__bases__==(original,)
    try:
        rig.PROFILES.update(SPECIAL)
        rig.ForceDevice=RefinedDevice
        yield
    finally:
        rig.ForceDevice=original
        for key in SPECIAL:del rig.PROFILES[key]
        assert rig.PROFILES==BASE


def check():
    for key,base in REFERENCE.items():
        p=PROFILES[key]
        old=ORIGINAL[base]
        assert asdict(p)==dict(asdict(old),candidate_steps=16,driver_sha256=SOURCE)
        assert p.end()==old.end() and p.target(81)==old.target(81)
        for name in rig.OFFICIAL:
            assert p.config(name)==old.config(name)
            assert rig.signature(p,name)!=rig.signature(old,name)
        flags=[]
        fn=Refresh(flags.append,p.candidate_steps)
        for i in range(64):fn(i==0)
        assert [i for i,flag in enumerate(flags) if flag]==[0,16,32,48]
    print('Verified force programs, independent signatures and list cadence')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--duty',type=float,default=.45)
    args=parser.parse_args()
    if not 0<args.duty<=1:raise ValueError('duty')
    check()
    if args.run:
        with registered():
            rig.run(list(SPECIAL),list(rig.OFFICIAL),args.duty)
