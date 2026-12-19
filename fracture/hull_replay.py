"""Check the add-on on published positions, independently of the loading solver."""
import argparse
from pathlib import Path

import numpy as np

from .evidence import RESULT,dump,load
from .inclusion import cases
from .hull import HullDevice, Guard, revision
from .model import I,F

FILE=RESULT/'hull'/'checkpoints.json'
TRIAL=Path('work/hull/checkpoints.json')


def inputs():
    examples=load(RESULT/'inclusion.json')
    for solver,name,m,parts,steps,u,dead,frames in cases():
        if solver!='ring':break
        hit=min((r for r in examples if r['solver']=='ring' and r['name']==name and r['certificate']),
                key=lambda r:r['step'])
        for title,index in [('unloaded',0),('intersecting',steps.index(hit['step'])),('separated',len(steps)-1)]:
            step=steps[index]
            assert frames[index][0]==step
            gone=(dead>0)&(dead<=step)
            assert gone.sum()==frames[index][2]
            info=dict(name=name,state=title,step=step,head_mm=frames[index][1],removed=int(gone.sum()))
            if title=='intersecting':
                info.update(cells=hit['cells'],cube_edge_mm=hit['certificate']['cube_edge_mm'])
                assert hit['certificate']['cube_edge_mm']>0
            if title=='separated':
                evidence=next(q for q in load(RESULT/'extended'/'clearance.json')
                              if q['case']==name+'-centre-main')
                assert evidence['certified_to_end'] and frames[index][5]==0
            yield info,m,parts,np.ascontiguousarray(u[index]*.01,F),gone


def query(g,data):
    info,m,p,u,gone=data
    events=np.zeros((len(m.cells),4),I)
    events[gone,1]=1
    f=g.array(np.zeros((len(m.cells)*8,3),F))
    bad=g.array(np.zeros(1,I))
    # Deliberately isolate the output pin. A still engaged pivot is not a
    # counterexample to the output pin separating from the arm.
    ctl=Guard(g,m.cells,m.vol,np.flatnonzero(p<=1),np.flatnonzero(p==5),
              g.array(m.cells.astype(I)),g.array(m.xyz.astype(F)),g.array(u),g.array(events),
              g.array(np.ones(1,I)),bad,f,inspect=True)
    g.call('cuCtxSynchronize')
    ctl.launch(True)
    g.sync()
    out=ctl.readout()
    assert bool(bad.read()[0])==bool(out['failure_mask'])
    r=dict(**info,failure_mask=out['failure_mask'],candidate_pairs=out['max_candidate_count'],
           active_pairs=int(np.count_nonzero(ctl.detail.read()[:,0])))
    if info['state']!='intersecting':
        assert not f.read().any()
    g.reset()
    return r


def verify(file=FILE):
    data=load(file)
    assert data['revision']==revision() and len(data['snapshots'])==12
    for record,(info,*_) in zip(data['snapshots'],inputs(),strict=True):
        assert info=={k:record[k] for k in info}
        assert 0<=record['active_pairs']<=record['candidate_pairs']
        if info['state']=='intersecting':
            assert record['failure_mask'] in (8,16,24)
        else:
            assert record['failure_mask']==record['active_pairs']==0
            if info['state']=='separated':assert record['candidate_pairs']==0
    print('Verified unloaded, positive overlap and output separation controls on four assemblies')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--run',action='store_true',help='Evaluate the twelve controls on the GPU')
    opt=ap.parse_args()
    if opt.run:
        device=HullDevice()
        try:results=[query(device,x) for x in inputs()]
        finally:device.close()
        TRIAL.parent.mkdir(exist_ok=True,parents=True)
        dump(TRIAL,dict(revision=revision(),snapshots=results))
        verify(TRIAL)
    else:verify()
