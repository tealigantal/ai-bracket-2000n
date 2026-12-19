"""Repeat the locked submissions with axial and circumferential face search."""
import argparse
from dataclasses import replace
from time import perf_counter

import numpy as np

from . import reference, overtravel, surface_test
from .evidence import dump, load
from .series import OFFICIAL,cases,run,source_digest
from .shared import Paced
from . import surface, smooth, dense, hull


def folder(path,variant):
    path.mkdir(parents=True,exist_ok=True)
    sig=path/'variant.txt'
    if sig.exists() and sig.read_text().strip()!=variant.revision():
        raise ValueError('Incompatible surface implementation at '+str(path))
    sig.write_text(variant.revision()+'\n',encoding='ascii',newline='\n')


def proofs(g,path,variant):
    from . import smooth_test, dense_test
    test={surface:surface_test,smooth:smooth_test,dense:dense_test}.get(variant)
    dest=path/'proof.json'
    if dest.is_file():
        assert load(dest)['surface_revision']==variant.revision()
        return
    if variant is hull:
        from . import hull_test
        record=hull_test.check(g.g)
        print(record,flush=True)
        low=reference.reference(g)
        dump(dest,dict(surface_revision=variant.revision(),contact=record,low=low))
        return
    levels=(2,3) if variant is dense else (1,2,3)
    tests=[test.check(g,i) for i in levels]
    print(tests,flush=True)
    low=reference.reference(g)
    dump(dest,dict(surface_revision=variant.revision(),contact=tests,low=low))


OPTIONS=('checks','main','coarse','extended','half_speed','small_step','offset','fine',
         'beyond_coarse','beyond_fine','beyond_half_speed',
         'short','long','soft','hard','volume','quarter_speed','tighter')


def batch(g,label,names,variant):
    root=variant.WORK
    folder(root,variant)
    if label=='checks':
        proofs(g,root,variant)
        return
    extra=label.startswith('beyond_') or label=='extended'
    profile='main' if label in ('extended','offset') else label.removeprefix('beyond_')
    lateral=35 if label=='offset' else 0
    for key,setting in cases([profile],[lateral],names):
        cfg=replace(setting,sliding={surface:3,smooth:4,dense:5,hull:6}[variant])
        if variant is dense and cfg.grid==1:
            raise ValueError('G1 incompatible with the dense integration offset, per FRACTURE.md')
        path=root/(key+'.npz')
        if extra:
            folder(root/'extended',variant)
            target=root/'extended'/path.name
            new=not target.exists()
            overtravel.run(g,cfg,path,root/'extended')
            if variant is hull and new and target.exists():hull.store(g,target)
            continue
        capture=profile=='main'
        if path.exists():
            with np.load(path,allow_pickle=False) as src:
                if src['digest'].item()!=source_digest(cfg):raise ValueError('Input mismatch: '+key)
            if capture and not (root/(key+'-frames.npz')).is_file():raise ValueError('Missing frames')
            continue
        run(g,key,cfg,root,frames=capture,duty=1.)
        if variant is hull:hull.store(g,path)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--stages',nargs='+',choices=OPTIONS,default=None)
    ap.add_argument('--names',nargs='+',choices=list(OFFICIAL),default=list(OFFICIAL))
    ap.add_argument('--duty',type=float,default=.45)
    ap.add_argument('--kind',choices=['surface','smooth','dense','hull'],default='surface')
    a=ap.parse_args()
    if not 0<a.duty<=1:raise ValueError('duty')
    kind={'surface':surface,'smooth':smooth,'dense':dense,'hull':hull}[a.kind]
    if a.stages is None:
        a.stages=[l for l in OPTIONS[:8] if kind is not dense or l!='coarse']
    ctor={surface:surface.SurfaceDevice,smooth:smooth.SmoothDevice,dense:dense.DenseDevice,hull:hull.HullDevice}
    device=ctor[kind]()
    try:
        with device.setup():
            gpu=Paced(device,a.duty)
            for label in a.stages:
                start=perf_counter()
                print('stage',label,flush=True)
                batch(gpu,label,a.names,kind)
                print('done',label,round(perf_counter()-start,1),'seconds',flush=True)
    finally:
        device.close()
