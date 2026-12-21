"""Adjacent 14.25 kN comparison. Keep the original 14.50 and 14.75 kN inputs sealed."""
import argparse
from contextlib import contextmanager
from dataclasses import asdict,dataclass,replace
from hashlib import sha256
from pathlib import Path

import numpy as np

from . import near_driver as base
from .evidence import load

SHA=sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
CAP=14250
SOURCE='hold14250N'
GRIDS=base.GRIDS
REFERENCE=base.fourth.PROFILES[SOURCE]


@dataclass(frozen=True)
class Adjacent(base.Level):
    adjacent_sha256: str=SHA


@dataclass(frozen=True)
class WideAdjacent(base.WideLevel):
    adjacent_sha256: str=SHA


def label(g):
    if g not in GRIDS:raise ValueError(g)
    return f'level{CAP}G{g}'


LAWS={label(g):(Adjacent if g==3 else WideAdjacent)(
      **asdict(replace(base.LAWS[base.label(g,14500)],cap=CAP))) for g in GRIDS}


@contextmanager
def registered(g):
    key=label(g)
    with base.registered(g):
        assert key not in base.drive.PROFILES
        try:
            base.drive.PROFILES[key]=LAWS[key]
            yield key
        finally:
            del base.drive.PROFILES[key]


def check():
    base.check()
    p=REFERENCE
    assert p.grid==2 and p.cap==CAP and p.rate==200 and p.offset==0 and p.hold==60
    assert p.end()==137.25
    for grid in GRIDS:
        with registered(grid) as key:
            a=LAWS[key]
            upper=base.LAWS[base.label(grid,14500)]
            assert a.end()==p.end() and a.sample_from_mm==100 and a.travel_mm==300
            assert all(getattr(a,k)==v for k,v in asdict(replace(upper,cap=CAP)).items())
            before=np.linspace(0,a.end()-a.hold,10001)
            np.testing.assert_array_equal(a.target(before),upper.target(before))
            whole=np.linspace(0,p.end(),20001)
            np.testing.assert_array_equal(a.target(whole),p.target(whole))
            for name in base.rig.OFFICIAL:
                assert a.config(name)==upper.config(name)
                assert replace(a.config(name),grid=2)==p.config(name)
                assert base.rig.signature(a,name)!=base.rig.signature(upper,name)
            with base.drive.registered(key,{}):
                assert base.rig.LIMIT==300 and base.rig.PROFILES[key]==a
                assert (base.rig.ForceDevice is base.WideDevice)==(grid==4)
    assert base.drive.PROFILES.keys().isdisjoint(LAWS) and base.rig.LIMIT==160


def original():
    """All older controls completed 60 ms without reaching even the shorter stroke."""
    directory=base.rig.ROOT
    trials=[q for q in load(directory/'summary.json') if q['profile']==SOURCE]
    assert len(trials)==len(base.rig.OFFICIAL)
    assert {q['name'] for q in trials}==set(base.rig.OFFICIAL)
    for r in trials:
        d=load(directory/'cases'/(r['case']+'.json'))
        assert d['case']==r['case']==r['name']+'-'+SOURCE
        assert d['inputs']==base.rig.signature(REFERENCE,r['name'])
        assert d['status']==r['status']=='time' and not r['numerically_censored']
        assert r['accepted_until_ms']==REFERENCE.end() and d['first_160_step']==-1
        assert not r['first_loss'] and not d['losses'] and not d['guard']['statistics']['failure_mask']
    return trials


def jobs(key,reverse):
    names=list(base.rig.OFFICIAL)
    if reverse:names.reverse()
    for name in names:
        with base.fourth.claim(base.drive.WORK/'level-locks'/key,name) as ok:
            if ok:yield key,name,True
            else:print('another worker has',key,name,flush=True)


def run(duty,reverse):
    check()
    original()
    for g in GRIDS:base.prerequisites(g)
    for g in GRIDS:
        with registered(g) as key:
            queue=jobs(key,reverse)
            try:base.drive.run(queue,duty)
            finally:queue.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--reverse',action='store_true')
    parser.add_argument('--duty',type=float,default=.44)
    a=parser.parse_args()
    if not 0<a.duty<=1:raise ValueError('duty')
    if a.run:run(a.duty,a.reverse)
    else:
        check()
        print(len(original()),'lower controls verified;',len(GRIDS)*len(base.rig.OFFICIAL),'finer controls specified')
