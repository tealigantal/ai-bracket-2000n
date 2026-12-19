"""Finer force plateaus. All four assemblies use the same specified schedule."""
import argparse
from contextlib import contextmanager
from dataclasses import replace
from . import force_ramp as rig
from . import unload

BASE=dict(rig.PROFILES)
HOLDS={p.cap:k for k,p in BASE.items() if k.startswith('hold')}
EXTRA={f'hold{n}N':replace(BASE['hold14'],cap=n)
       for n in range(12000,16001,250) if n not in HOLDS}
HOLDS.update({p.cap:k for k,p in EXTRA.items()})
CROSS={'hold15G1':'coarse','hold15G3':'fine'}
SCALES={key:replace(BASE['hold15'],grid=BASE[source].grid) for key,source in CROSS.items()}
PROFILES={**BASE,**EXTRA,unload.KEY:unload.LAW,**SCALES}
ORDER=sorted(HOLDS)
assert all(PROFILES[HOLDS[n]]==replace(BASE['hold15'],cap=n) for n in ORDER)


@contextmanager
def registered(forces,scales=()):
    """Use the original signed integrator. Never replace a published program."""
    assert rig.PROFILES==BASE
    names=[HOLDS[n] for n in forces]+list(scales)
    if not all(k in SCALES for k in scales):raise ValueError('Unknown scale')
    if len(names)!=len(set(names)):raise ValueError('Duplicate plateau')
    additions={k:PROFILES[k] for k in names if k not in BASE}
    assert additions.keys().isdisjoint(BASE)
    try:
        rig.PROFILES.update(additions)
        yield names
    finally:
        for k in additions:del rig.PROFILES[k]
        assert rig.PROFILES==BASE


def check():
    unload.check()
    old={(k,n):rig.signature(p,n) for k,p in BASE.items() for n in rig.OFFICIAL}
    with registered(ORDER) as keys:
        for key,n in zip(keys,ORDER,strict=True):
            p=rig.PROFILES[key]
            start=n/p.rate+rig.RAMP/2
            assert p.end()==start+60 and float(p.target(start))==n
            assert abs(float(p.target(start-1))-(n-p.rate))<.000001
            assert float(p.target(start+60))==n
        for k,p in BASE.items():
            for name in rig.OFFICIAL:assert old[k,name]==rig.signature(p,name)
    with registered([],CROSS) as keys:
        for key in keys:
            p=rig.PROFILES[key]
            assert replace(p,grid=2)==BASE['hold15']
            assert replace(p,cap=20000,hold=12)==BASE[CROSS[key]]
            assert p.grid in (1,3) and p.end()==141 and float(p.target(81))==15000
            for name in rig.OFFICIAL:
                assert p.config(name)==BASE[CROSS[key]].config(name)
                assert rig.signature(p,name) not in old.values()
    print('Verified all plateau schedules and preserved base programs')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--newtons',nargs='+',type=int,choices=ORDER)
    parser.add_argument('--cross',nargs='+',choices=tuple(CROSS),help='15 kN study, grid only')
    parser.add_argument('--duty',type=float,default=.44)
    a=parser.parse_args()
    if not 0<a.duty<=1:raise ValueError('duty')
    check()
    if a.newtons or a.cross:
        with registered(a.newtons or [],a.cross or []) as keys:
            rig.run(keys,list(rig.OFFICIAL),a.duty)
