"""G3 cross-check of continued loading and the 15 kN plateau through longer travel."""
import argparse
from contextlib import contextmanager
from dataclasses import asdict,replace

import numpy as np

from . import reach_driver as driver
from . import force_ramp as rig
from .force_levels import PROFILES as PROTOCOL
from .fourth import claim
from .evidence import load

REF={'throughG3':'fine','waitG3':'hold15G3'}
MIDDLE={'throughG3':'beyondRise','waitG3':'beyond15'}
LAWS={k:driver.Further(**asdict(PROTOCOL[label]),reference=label) for k,label in REF.items()}
LOCKS=driver.WORK/'fine-locks'


def check():
    for key,p in LAWS.items():
        old=PROTOCOL[REF[key]]
        other=driver.PROFILES[MIDDLE[key]]
        assert old.grid==p.grid==3 and p.travel_mm==300 and p.sample_from_mm==100
        assert all(getattr(p,k)==v for k,v in asdict(old).items())
        assert replace(p,grid=2,reference=other.reference)==other
        for name in rig.OFFICIAL:
            assert p.config(name)==old.config(name) and p.end()==old.end()
            assert rig.signature(p,name)!=rig.signature(old,name)
            record=load(rig.ROOT/'cases'/(name+'-'+p.reference+'.json'))
            assert record['inputs']==rig.signature(old,name)
            assert record['status']=='stroke' and record['first_160_step']>0
        t=np.linspace(0,old.end(),5000)
        np.testing.assert_array_equal(p.target(t),old.target(t))
        np.testing.assert_array_equal(p.target(t),other.target(t))


@contextmanager
def registered():
    """Scope extra laws to this invocation. Do not alter the original G2 inventory."""
    assert not LAWS.keys()&driver.PROFILES.keys()
    previous=driver.PROFILES.copy()
    try:
        driver.PROFILES.update(LAWS)
        yield
    finally:
        for k in LAWS:del driver.PROFILES[k]
        assert driver.PROFILES==previous


def jobs(reverse):
    # Acquire the lock before testing for a completed file and hold it through
    # the atomic rename. Each history starts from zero, with no warm start.
    pairs=[(key,n) for key in LAWS for n in rig.OFFICIAL]
    for key,name in (reversed(pairs) if reverse else pairs):
        with claim(LOCKS/key,name) as success:
            if not success:
                print('other worker',key,name,flush=True)
                continue
            yield key,name,True


def run(reverse,duty):
    check()
    with registered():
        queue=jobs(reverse)
        try:driver.run(queue,duty)
        finally:queue.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--reverse',action='store_true')
    parser.add_argument('--duty',type=float,default=.44)
    opt=parser.parse_args()
    if not 0<opt.duty<=1:raise ValueError('duty')
    if opt.run:run(opt.reverse,opt.duty)
    else:
        check()
        print('Eight G3 programs checked against 160 mm G3 and 300 mm G2 inputs')
