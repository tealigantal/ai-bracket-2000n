"""Two prespecified cross-mesh checks of the split seen on the G2 plateau tests."""
import argparse
from contextlib import contextmanager
from dataclasses import asdict,dataclass,replace
from hashlib import sha256
from pathlib import Path

import numpy as np

from . import force_ramp as rig
from . import fourth
from . import fourth_driver
from . import reach_driver as drive
from .evidence import load
from .wide_ring import WideDevice

HASH=sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
GRIDS=(3,4)
CAPS=(14500,14750)
EARLY={3:'fine',4:'g4'}
HOLD={3:'hold15G3',4:'hold15G4'}


@dataclass(frozen=True)
class Level(drive.Further):
    study_sha256: str=HASH


@dataclass(frozen=True)
class WideLevel(fourth_driver.WideFurther):
    study_sha256: str=HASH


def label(grid,force):
    if grid not in GRIDS or force not in CAPS:raise ValueError((grid,force))
    return f'level{force}G{grid}'


LAWS={label(g,n):(Level if g==3 else WideLevel)(
      **asdict(replace(fourth.PROFILES[HOLD[g]],cap=n)),reference=EARLY[g]) for g in GRIDS for n in CAPS}


@contextmanager
def registered(grid):
    if grid not in GRIDS:raise ValueError(grid)
    assert rig.PROFILES==drive.BASE and not LAWS.keys()&drive.PROFILES.keys()
    base=drive.PROFILES.copy()
    normal=rig.ForceDevice
    assert WideDevice.__bases__[0] is normal
    try:
        if grid==4:rig.ForceDevice=WideDevice
        drive.PROFILES.update({k:p for k,p in LAWS.items() if p.grid==grid})
        yield
    finally:
        for k,p in LAWS.items():
            if p.grid==grid:del drive.PROFILES[k]
        rig.ForceDevice=normal
        assert base==drive.PROFILES and rig.PROFILES==drive.BASE


def check():
    for g in GRIDS:
        with registered(g):
            for cap in CAPS:
                key=label(g,cap)
                p=LAWS[key]
                launch=fourth.PROFILES[p.reference]
                hold=fourth.PROFILES[HOLD[g]]
                middle=drive.PROFILES['beyond'+str(cap)]
                assert p.hold==60 and p.travel_mm==300 and p.sample_from_mm==100
                assert p.grid==g and p.offset==0 and p.cap==cap and p.rate==200
                assert all(getattr(p,k)==v for k,v in asdict(replace(hold,cap=cap)).items())
                up=cap/p.rate+rig.RAMP/2
                t=np.linspace(0,up,4001)
                np.testing.assert_array_equal(p.target(t),launch.target(t))
                whole=np.linspace(0,p.end(),5000)
                np.testing.assert_array_equal(p.target(whole),middle.target(whole))
                assert p.end()==up+60==middle.end() and float(p.target(up+60))==cap
                for name in rig.OFFICIAL:
                    assert p.config(name)==launch.config(name)==hold.config(name)
                    assert replace(p.config(name),grid=2)==middle.config(name)
                    assert rig.signature(p,name)!=rig.signature(launch,name)
                with drive.registered(key,{}):
                    assert rig.LIMIT==300. and rig.PROFILES[key]==p
                    assert (rig.ForceDevice is WideDevice)==(g==4)
    assert rig.LIMIT==160. and rig.PROFILES==drive.BASE


def prerequisites(grid):
    # A prior force ramp must cover the entire shared part, with a valid contact guard.
    verify={r['case']:r for r in load(rig.ROOT/'summary.json')}
    for name in rig.OFFICIAL:
        key=name+'-'+EARLY[grid]
        d=load(rig.ROOT/'cases'/(key+'.json'))
        assert d['case']==key and d['inputs']==rig.signature(fourth.PROFILES[EARLY[grid]],name)
        assert not d['guard']['statistics']['failure_mask'] and not verify[key]['numerically_censored']
        assert verify[key]['accepted_until_ms']>max(CAPS)/200+rig.RAMP/2


def jobs(grid,levels,reverse):
    names=list(rig.OFFICIAL)
    if reverse:names.reverse()
    for n in levels:
        key=label(grid,n)
        for name in names:
            with fourth.claim(drive.WORK/'level-locks'/key,name) as ok:
                if ok:yield key,name,True
                else:print('running in another worker',key,name,flush=True)


def run(grids,levels,reverse,duty):
    if len(set(grids))!=len(grids) or len(set(levels))!=len(levels):raise ValueError('duplicate group')
    check()
    for g in grids:prerequisites(g)
    for g in grids:
        with registered(g):
            queue=jobs(g,levels,reverse)
            try:drive.run(queue,duty)
            finally:queue.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',action='store_true')
    p.add_argument('--grids',nargs='+',type=int,choices=GRIDS,default=GRIDS)
    p.add_argument('--forces',nargs='+',type=int,choices=CAPS,default=CAPS)
    p.add_argument('--duty',type=float,default=.44)
    p.add_argument('--reverse',action='store_true')
    opt=p.parse_args()
    if not 0<opt.duty<=1:raise ValueError('duty')
    if opt.run:run(opt.grids,opt.forces,opt.reverse,opt.duty)
    else:
        check()
        for g in opt.grids:prerequisites(g)
        print('Two matched pressure levels, four unchanged entries, all launch conditions checked')
