"""Additional mesh check after G2/G3 disagreed. Reuse the exact direct-force kernels."""
import argparse
from contextlib import contextmanager
from dataclasses import replace,asdict

from . import force_ramp as rig
from .contact_refresh import PROFILES as EXISTING,CROSS as PLATEAUS
from .force_levels import BASE
from .wide_ring import WideDevice,WideProgram

NEW={key:WideProgram(**asdict(replace(BASE[old],grid=4)))
     for key,old in [('g4','rise'),('hold15G4','hold15')]}
PROFILES={**EXISTING,**NEW}
CROSS={**PLATEAUS,'hold15G4':'g4'}


@contextmanager
def registered():
    assert rig.PROFILES==BASE and EXISTING.keys().isdisjoint(NEW)
    original=rig.ForceDevice
    assert WideDevice.__bases__[0] is original
    try:
        rig.ForceDevice=WideDevice
        rig.PROFILES.update(NEW)
        yield
    finally:
        rig.ForceDevice=original
        for key in NEW:del rig.PROFILES[key]
        assert rig.PROFILES==BASE


def check():
    for key,old in (('g4','rise'),('hold15G4','hold15')):
        p=NEW[key]
        assert p.grid==4 and all(getattr(p,k)==v for k,v in asdict(replace(BASE[old],grid=4)).items())
        assert p.target(81)==15000 and p.end()==BASE[old].end()
        for name in rig.OFFICIAL:
            assert replace(p.config(name),grid=2)==BASE[old].config(name)
            assert rig.signature(p,name)!=rig.signature(BASE[old],name)


@contextmanager
def claim(folder,name):
    """Keep a station exclusive across local processes. OS releases locks on exit."""
    import errno
    import os
    if name not in rig.OFFICIAL:raise ValueError(name)
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/(name+'.lock')).open('a+b') as lock:
        lock.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as err:
            if err.errno not in (errno.EAGAIN,errno.EACCES,errno.EDEADLK):raise
            yield False
            return
        yield True


def shared_run(labels,duty,reverse=False):
    """Each held case needs a completed rise for the same entry, independently of others."""
    names=list(rig.OFFICIAL)
    if reverse:names.reverse()
    if len(set(labels))!=len(labels) or any(p not in NEW for p in labels):
        raise ValueError(labels)
    if 'hold15G4' in labels and labels[0]!='g4':
        assert all((rig.WORK/(n+'-g4.npz')).exists() for n in names)
    with registered():
        for label in labels:
            for name in names:
                with claim(rig.WORK/'g4-locks',name) as ours:
                    if not ours:
                        print('in another worker',name,label,flush=True)
                        continue
                    if label=='hold15G4':
                        assert (rig.WORK/(name+'-g4.npz')).is_file()
                    rig.run([label],[name],duty)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--profiles',nargs='+',choices=tuple(NEW))
    cli.add_argument('--duty',type=float,default=.45)
    cli.add_argument('--reverse',action='store_true',help='inspect stations in reverse order')
    args=cli.parse_args()
    if not 0<args.duty<=1:raise ValueError('duty')
    check()
    if args.profiles:
        shared_run(args.profiles,args.duty,args.reverse)
