"""Sensitivity cases kept separate from either official scoring or the reference laws."""
import argparse
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import numpy as np

from . import model
from .ring import RingDevice,revision,WORK
from .series import Config,run,source_digest,OFFICIAL
from .shared import Paced

QT={'qt1000':1000.,'qt1100':1100.,'qt1200':1200.}
MORE={
    'volume_fine':dict(grid=3,local=.15),
    'less_volume':dict(local=.02),
    'stiff_drive':dict(drive=30000.),
    'no_damping':dict(visc=0.),
}


def signature():
    return sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def grade(case):
    """Alternative Q with the given *engineering* strength under uniform tension."""
    q=model.BASE[1].copy()
    s=QT[case]
    for _ in range(12):
        s=QT[case]*np.exp(q[4]+s/210000.)
    q[1:4]=q[0]+np.array([.45,.87,1.])*(s-q[0])
    return q


@contextmanager
def material(case):
    # Select a new catalogue scenario only inside this single-case process.
    if case not in QT:
        yield
        return
    if case in model.SCENARIOS:
        raise ValueError('nested grade selection')
    previous=model.BASE[1].copy()
    model.BASE[1]=grade(case)
    model.SCENARIOS[case]=(1.,1.,1.)
    try:
        yield
    finally:
        model.BASE[1]=previous
        del model.SCENARIOS[case]


def simulate(profiles,offsets,names,duty=.62,dest=WORK):
    if not 0<duty<=1:raise ValueError('duty')
    dest.mkdir(parents=True,exist_ok=True)
    for filename,content in [('variant.txt',revision()),('params.txt',signature())]:
        path=dest/filename
        if path.exists() and path.read_text().strip()!=content:
            raise ValueError('Changed model version')
        path.write_text(content+'\n',encoding='ascii',newline='\n')
    g=Paced(RingDevice(),duty)
    try:
        for profile in profiles:
            for offset in offsets:
                for name in names:
                    if profile in QT and name not in ('deepseek','kimi'):continue
                    loc={0:'centre',35:'right'}[offset]
                    key=f'{name}-{loc}-{profile}'
                    args=MORE[profile] if profile in MORE else dict(case=profile)
                    cfg=replace(Config(name,2,offset,sliding=2),**args)
                    path=dest/(key+'.npz')
                    if path.exists():
                        with np.load(path,allow_pickle=False) as data:
                            if data['digest'].item()!=source_digest(cfg):
                                raise ValueError('Existing simulation mismatch')
                        continue
                    with material(cfg.case):
                        run(g,key,cfg,dest,False,1.)
    finally:
        g.close()


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--profiles',nargs='+',choices=[*QT,*MORE],default=list(QT))
    ap.add_argument('--names',nargs='+',choices=list(OFFICIAL),default=list(OFFICIAL))
    ap.add_argument('--offsets',nargs='+',type=int,choices=[0,35],default=[0])
    ap.add_argument('--duty',type=float,default=.62)
    ap.add_argument('--dest',type=Path,default=WORK)
    flags=ap.parse_args()
    simulate(flags.profiles,flags.offsets,flags.names,flags.duty,flags.dest)
