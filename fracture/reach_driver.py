"""Extend direct-force travel. Change neither the force program nor the stopping guards."""
import argparse
from contextlib import contextmanager
from dataclasses import asdict,dataclass
from hashlib import sha256
from pathlib import Path

import numpy as np

from . import force_ramp as rig
from .force_levels import BASE,PROFILES as PROGRAMS
from .press import Press

WORK=Path('work/reach')
ROOT=Path('results/fracture/reach')
HASH=sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()


@dataclass(frozen=True)
class Further(rig.Program):
    reference: str='rise'
    travel_mm: int=300
    sample_from_mm: int=100
    observation_sha256: str=HASH


SOURCE={'beyondRise':'rise','beyond15':'hold15',
        'beyond14750':'hold14750N','beyond14500':'hold14500N'}
PROFILES={key:Further(**asdict(PROGRAMS[old]),reference=old) for key,old in SOURCE.items()}


def same_input(name,law):
    old=PROGRAMS[law.reference]
    assert old.grid==2 and old.offset==0 and old.rate==200
    assert all(getattr(law,k)==v for k,v in asdict(old).items())
    assert law.config(name)==old.config(name) and law.end()==old.end()
    assert rig.signature(law,name)!=rig.signature(old,name)
    at=np.linspace(0,old.end(),5000)
    np.testing.assert_array_equal(law.target(at),old.target(at))


def selection():
    """Only a stroke stop can justify a longer trajectory. Keep all designs in the index."""
    for key,p in PROFILES.items():
        for name in rig.OFFICIAL:
            same_input(name,p)
            q=rig.load(rig.ROOT/'cases'/(name+'-'+p.reference+'.json'))
            assert q['inputs']==rig.signature(PROGRAMS[p.reference],name)
            assert q['name']==name and q['profile']==p.reference
            extend=q['status']=='stroke'
            if extend:assert q['first_160_step']>0
            else:assert q['status']=='time' and q['first_160_step']==-1
            yield key,name,extend


@contextmanager
def registered(key,frames):
    """Observe complete batches, preserving the original 64-step graph and 160 mm prefix."""
    p=PROFILES[key]
    assert rig.PROFILES==BASE and rig.Press is Press and rig.LIMIT==160. and not frames
    class Observe(Press):
        def advance(self):
            ok=super().advance()
            if ok and (frames or self.disp>=p.sample_from_mm):
                frames[self.count]=self.latest[0].copy()
            return ok
    try:
        rig.Press=Observe
        rig.PROFILES[key]=p
        rig.LIMIT=float(p.travel_mm)
        yield
    finally:
        rig.LIMIT=160.
        del rig.PROFILES[key]
        rig.Press=Press
        assert rig.PROFILES==BASE


def merge(data,frames):
    snapshots=dict(zip(map(int,data['steps']),data['u'],strict=True))
    for k,base in snapshots.items():
        if k in frames:np.testing.assert_array_equal(base,frames[k])
    snapshots.update(frames)
    order=sorted(snapshots)
    data.update(steps=np.asarray(order),u=np.array([snapshots[k] for k in order]))
    return data


def simulate(g,name,key):
    path=WORK/(name+'-'+key+'.npz')
    expected=rig.signature(PROFILES[key],name)
    if path.is_file():
        with np.load(path,allow_pickle=False) as z:assert z['inputs'].item()==expected
        print('inputs match',path.stem,flush=True)
        return
    staging=WORK/'raw'
    staging.mkdir(parents=True,exist_ok=True)
    frames={}
    with registered(key,frames):rig.simulate(g,name,key,staging/path.name)
    with np.load(staging/path.name,allow_pickle=False) as z:
        data=merge(dict(z),frames)
    assert data['inputs'].item()==expected
    tmp=path.with_suffix('.partial.npz')
    np.savez_compressed(tmp,**data)
    tmp.replace(path)


def run(cases,duty):
    device=rig.ForceDevice()
    try:
        with device.setup():
            assert rig.actuator_check(device)==rig.load(rig.WORK/'check.json')
            g=rig.Paced(device,duty)
            for key,name,extend in cases:
                if extend:simulate(g,name,key)
                else:print('already held to end',name,SOURCE[key],flush=True)
    finally:
        device.close()


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--run',action='store_true')
    cli.add_argument('--duty',type=float,default=.44)
    a=cli.parse_args()
    if not 0<a.duty<=1:raise ValueError('duty')
    cases=list(selection())
    print('direct drive',len(cases),'slots,',sum(int(i[2]) for i in cases),'extensions')
    if a.run:run(cases,a.duty)
