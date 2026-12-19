"""Repeat the locked submissions with axial and circumferential face search."""
import argparse
from dataclasses import replace
from time import perf_counter

import numpy as np

from . import reference, overtravel, surface_test
from .evidence import dump, load
from .series import OFFICIAL,cases,run,source_digest
from .shared import Paced
from .surface import SurfaceDevice, WORK, revision


def folder(path):
    path.mkdir(parents=True,exist_ok=True)
    sig=path/'variant.txt'
    if sig.exists() and sig.read_text().strip()!=revision():
        raise ValueError('Incompatible surface implementation at '+str(path))
    sig.write_text(revision()+'\n',encoding='ascii',newline='\n')


def proofs(g,path):
    dest=path/'proof.json'
    if dest.is_file():
        assert load(dest)['surface_revision']==revision()
        return
    tests=[surface_test.check(g,i) for i in (1,2,3)]
    print(tests,flush=True)
    low=reference.reference(g)
    dump(dest,dict(surface_revision=revision(),contact=tests,low=low))


OPTIONS=('checks','main','coarse','extended','half_speed','small_step','offset','fine',
         'beyond_coarse','beyond_fine','beyond_half_speed')


def batch(g,label,names,root=WORK):
    folder(root)
    if label=='checks':
        proofs(g,root)
        return
    extra=label.startswith('beyond_') or label=='extended'
    profile='main' if label in ('extended','offset') else label.removeprefix('beyond_')
    lateral=35 if label=='offset' else 0
    for key,setting in cases([profile],[lateral],names):
        cfg=replace(setting,sliding=3)
        path=root/(key+'.npz')
        if extra:
            folder(root/'extended')
            overtravel.run(g,cfg,path,root/'extended')
            continue
        capture=profile=='main'
        if path.exists():
            with np.load(path,allow_pickle=False) as src:
                if src['digest'].item()!=source_digest(cfg):raise ValueError('Input mismatch: '+key)
            if capture and not (root/(key+'-frames.npz')).is_file():raise ValueError('Missing frames')
            continue
        run(g,key,cfg,root,frames=capture,duty=1.)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--stages',nargs='+',choices=OPTIONS,default=OPTIONS[:8])
    ap.add_argument('--names',nargs='+',choices=list(OFFICIAL),default=list(OFFICIAL))
    ap.add_argument('--duty',type=float,default=.45)
    a=ap.parse_args()
    if not 0<a.duty<=1:raise ValueError('duty')
    device=SurfaceDevice()
    try:
        with device.setup():
            gpu=Paced(device,a.duty)
            for label in a.stages:
                start=perf_counter()
                print('stage',label,flush=True)
                batch(gpu,label,a.names)
                print('done',label,round(perf_counter()-start,1),'seconds',flush=True)
    finally:
        device.close()
