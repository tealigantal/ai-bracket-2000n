"""Auxiliary continuation beyond the declared 160 mm bench stroke.

Re-run from zero, require the same prefix, and stop on complete arm break,
loss of the shoe, back-facing patch, crossing the fork, or numerical invalidity.
Only a mathematical fold-over check, far outside a vehicle pedal workspace.
"""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import argparse

import numpy as np

from bench import OFFICIAL
from .ring import RingDevice, revision, WORK
from .series import Config, source_digest, travel
from .press import Press
from .shared import Paced
from .topology import paths

EXTRA_LIMIT=300.


def extended_digest(cfg):
    h=sha256((source_digest(cfg)+revision()).encode())
    h.update(Path(__file__).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


def run(g,cfg,reference,out):
    key=reference.stem
    out.mkdir(parents=True,exist_ok=True)
    file=out/(key+'.npz')
    if file.exists():
        with np.load(file,allow_pickle=False) as doc:
            if doc['digest'].item()!=extended_digest(cfg):
                raise ValueError('Different extension inputs for '+key)
        return
    with np.load(reference,allow_pickle=False) as z:
        if z['digest'].item()!=source_digest(cfg):
            raise ValueError('Check source case '+key)
        if z['stop'].item()!='travel_limit':
            print('No continuation after',z['stop'].item(),key,flush=True)
            return
        expected=z['trace']
        initial=z['event']
    print('continue',key,flush=True)
    p=Press(g,cfg)
    last=0
    prefix=False
    shots=[]
    reserved=-5.
    def capture():
        state=p.b.state.read()
        level=np.max(state[:,:,8]+state[:,:,11],axis=1)
        shots.append((p.count,p.latest[0],np.rint(10000*level).astype(np.uint16)))
    while p.advance():
        x=float(travel(p.time_ms,cfg))
        if x>=160 and not prefix:
            # Three kinematic columns: step, patch travel and drive force.
            # Exclude reductions of support reactions (atomic addition order).
            actual=np.vstack(p.scalar)
            assert actual.shape==expected.shape
            np.testing.assert_allclose(actual[:,:3],expected[:,:3],rtol=1e-6,atol=1e-4)
            assert np.array_equal(p.latest[1],initial)
            prefix=True
            print('prefix matched',key,flush=True)
        if x>=160 and (x-reserved>=4. or p.cut!=last):
            capture()
            reserved=x
        if p.stop:break
        if p.cut!=last:
            gap=paths(cfg,p.latest[1][:,1])
            if gap['shoe_free'] or gap['arm_span']:
                p.stop='shoe_free' if gap['shoe_free'] else 'arm_span'
                break
            last=p.cut
        if 300+p.rows[-1][17]<=75:
            p.stop='crossed_fork'
            break
        if x>=EXTRA_LIMIT:
            p.stop='travel_limit'
            break
    if not prefix:
        raise ValueError('Primary stroke was not reproduced')
    if p.stop not in ('numerical_limit','contact_search') and shots[-1][0]!=p.count:capture()
    np.savez_compressed(out/(key+'-frames.npz'),steps=[s[0] for s in shots],
                        u=np.stack([s[1] for s in shots]),progress=np.stack([s[2] for s in shots]),
                        digest=extended_digest(cfg))
    _,ev=p.latest
    cut=np.flatnonzero(ev[:,1])
    tmp=out/(key+'.tmp.npz')
    np.savez_compressed(tmp,config=json.dumps(asdict(cfg)),dt=p.dt,stop=p.stop,
                        issue=json.dumps(getattr(p,'problem',None)),digest=extended_digest(cfg),
                        event=ev,diagnostics=np.array(p.rows),trace=np.vstack(p.scalar),
                        cut_state=p.b.state.read()[cut,ev[cut,2]],upper_mm=EXTRA_LIMIT)
    tmp.replace(file)
    print(key,p.stop,round(x,3),paths(cfg,ev[:,1]),p.status(),flush=True)
    g.reset()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--names',nargs='+',choices=list(OFFICIAL),default=list(OFFICIAL))
    parser.add_argument('--duty',type=float,default=.62)
    parser.add_argument('--src',type=Path,default=WORK)
    parser.add_argument('--dest',type=Path,default=Path('work/extended'))
    args=parser.parse_args()
    if not 0<args.duty<=1:raise ValueError('duty')
    if (args.src/'variant.txt').read_text().strip()!=revision():raise ValueError('Ring version')
    device=Paced(RingDevice(),args.duty)
    try:
        for name in args.names:
            run(device,Config(name,2,0,sliding=2),args.src/(name+'-centre-main.npz'),args.dest)
    finally:
        device.close()
