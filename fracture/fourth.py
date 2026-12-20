"""Additional mesh check after G2/G3 disagreed. Reuse the exact direct-force kernels."""
import argparse
from contextlib import contextmanager
from dataclasses import replace

from . import force_ramp as rig
from .contact_refresh import PROFILES as EXISTING,CROSS as PLATEAUS
from .force_levels import BASE

NEW={'g4':replace(BASE['rise'],grid=4),'hold15G4':replace(BASE['hold15'],grid=4)}
PROFILES={**EXISTING,**NEW}
CROSS={**PLATEAUS,'hold15G4':'g4'}


@contextmanager
def registered():
    assert rig.PROFILES==BASE and EXISTING.keys().isdisjoint(NEW)
    try:
        rig.PROFILES.update(NEW)
        yield
    finally:
        for key in NEW:del rig.PROFILES[key]
        assert rig.PROFILES==BASE


def check():
    for key,old in (('g4','rise'),('hold15G4','hold15')):
        p=NEW[key]
        assert p.grid==4 and replace(p,grid=2)==BASE[old]
        assert p.target(81)==15000 and p.end()==BASE[old].end()
        for name in rig.OFFICIAL:
            assert replace(p.config(name),grid=2)==BASE[old].config(name)
            assert rig.signature(p,name)!=rig.signature(BASE[old],name)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--profiles',nargs='+',choices=tuple(NEW))
    cli.add_argument('--duty',type=float,default=.45)
    args=cli.parse_args()
    if not 0<args.duty<=1:raise ValueError('duty')
    check()
    if args.profiles:
        if len(set(args.profiles))!=len(args.profiles):raise ValueError('duplicate')
        if 'hold15G4' in args.profiles and args.profiles[0]!='g4':
            assert all((rig.WORK/(name+'-g4.npz')).exists() for name in rig.OFFICIAL)
        with registered():
            rig.run(args.profiles,list(rig.OFFICIAL),args.duty)
