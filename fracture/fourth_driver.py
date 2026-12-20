"""Predeclare the G4 full-thickness extension, retaining the 160 mm experiment unchanged."""
import argparse
from contextlib import contextmanager
from dataclasses import asdict,dataclass
from hashlib import sha256
from pathlib import Path

import numpy as np

from . import fourth
from . import reach_driver as driver
from . import force_ramp as rig
from .fine_driver import LAWS as G3
from .evidence import load
from .wide_ring import WideDevice,digest

REF={'throughG4':'g4','waitG4':'hold15G4'}
MIDDLE={'throughG4':'beyondRise','waitG4':'beyond15'}
PREVIOUS={'throughG4':'throughG3','waitG4':'waitG3'}
LOCKS=driver.WORK/'fourth-locks'


@dataclass(frozen=True)
class WideFurther(driver.Further):
    ring_sha256: str=digest()
    fourth_driver_sha256: str=sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()


LAWS={key:WideFurther(**asdict(fourth.NEW[old]),reference=old) for key,old in REF.items()}


@contextmanager
def registered():
    """Only swap the device. reach_driver registers its own law for each run."""
    normal=rig.ForceDevice
    assert not LAWS.keys()&driver.PROFILES.keys() and normal is WideDevice.__bases__[0]
    assert rig.PROFILES==driver.BASE
    base=driver.PROFILES.copy()
    try:
        rig.ForceDevice=WideDevice
        driver.PROFILES.update(LAWS)
        yield
    finally:
        rig.ForceDevice=normal
        for k in LAWS:del driver.PROFILES[k]
        assert driver.PROFILES==base and rig.PROFILES==driver.BASE


def check():
    fourth.check()
    for key,p in LAWS.items():
        old=fourth.NEW[REF[key]]
        assert p.grid==4 and p.travel_mm==300 and p.sample_from_mm==100
        assert p.ring_sha256==old.ring_sha256
        assert all(getattr(p,k)==v for k,v in asdict(old).items())
        t=np.linspace(0,old.end(),5001)
        for other in (old,G3[PREVIOUS[key]],driver.PROFILES[MIDDLE[key]]):
            assert p.end()==other.end() and p.target(81)==15000
            np.testing.assert_array_equal(p.target(t),other.target(t))
        for name in rig.OFFICIAL:
            assert p.config(name)==old.config(name)
            assert rig.signature(p,name)!=rig.signature(old,name)
    with registered():
        assert set(LAWS)<=set(driver.PROFILES)
        for key in LAWS:
            with driver.registered(key,{}):
                assert rig.LIMIT==300 and rig.PROFILES[key] is LAWS[key]
    assert rig.LIMIT==160 and rig.ForceDevice is WideDevice.__bases__[0]


def eligible(record,name,key):
    old=fourth.NEW[REF[key]]
    assert name in rig.OFFICIAL and record['name']==name and record['profile']==REF[key]
    assert record['inputs']==rig.signature(old,name)
    if record['status']!='stroke':return False
    assert record['first_160_step']>0 and not record['guard']['statistics']['failure_mask']
    return True


def plan():
    # Load the full matrix before launching anything. Never bypass a guard stop.
    rows={}
    for key in REF:
        for name in rig.OFFICIAL:
            record=load(rig.ROOT/'cases'/(name+'-'+REF[key]+'.json'))
            rows[key,name]=eligible(record,name,key)
    return rows


def jobs(reverse,rows):
    pairs=list(rows)
    if reverse:pairs.reverse()
    for key,name in pairs:
        if not rows[key,name]:
            print('earlier guard or time stop',name,REF[key],flush=True)
            continue
        with fourth.claim(LOCKS/key,name) as success:
            if success:yield key,name,True
            else:print('running in another worker',key,name,flush=True)


def run(reverse,duty):
    check()
    rows=plan()
    with registered():
        queue=jobs(reverse,rows)
        try:driver.run(queue,duty)
        finally:queue.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--reverse',action='store_true')
    parser.add_argument('--duty',type=float,default=.45)
    opt=parser.parse_args()
    if not 0<opt.duty<=1:raise ValueError('duty')
    if opt.run:run(opt.reverse,opt.duty)
    else:
        check()
        print('G4 controls, 160 and 300 mm programs and G2/G3 loads checked')
