"""Slow elastic proof at a mean foot reaction of 2000 N, compared with CCX."""
import json
from pathlib import Path

import numpy as np

from bench import OFFICIAL
from .model import device
from .press import Config, Press


def slow(g,name,offset,grid=2):
    # The nonlinear assembly is run from rest. Use the same location on the patch
    # as the released unilateral bearing test, not the mean displacement.
    cfg=Config(name,grid,offset,speed=.15,ramp=8.)
    p=Press(g,cfg)
    centre=p.mesh.corners[1+offset//35]-1
    samples=[]
    while p.advance() and p.time_ms<25:
        samples.append((p.time_ms,p.latest[0][centre,2]))
        if p.scalar[-1][-1,2]>2400:
            break
    if p.stop or p.scalar[-1][-1,2]<=2400:
        raise ValueError((p.stop,'did not reach elastic target'))
    a=np.vstack(p.scalar)
    t=a[:,0]*p.dt
    low=(a[:,2]>=1750)&(a[:,2]<=2250)
    B=np.column_stack((np.ones(low.sum()),(a[low,2]-2000)/250))
    ts,rf1,rf2=np.linalg.lstsq(B,np.column_stack((t[low],a[low,4:6])),rcond=None)[0][0]
    u=np.interp(ts,*np.array(samples).T)
    loc='right' if offset else 'centre'
    src=f'results/{name}/bearing-{loc}-{grid}.json'
    ref=json.loads(Path(src).read_text(encoding='utf8'))['peak']
    baseline=ref['patch_mm'][2]
    target=ref['RF_N']['fork'][2]
    row=dict(name=name,grid=grid,offset=offset,source=src,ccx_mm=baseline,gpu_mm=u,
             relative_displacement=u/baseline-1,body_N=rf1,fork_N=rf2,
             relative_fork=rf2/target-1,balance_N=2000+rf1+rf2,
             max_ep=float(p.b.state.read()[:,:,7].max()))
    g.reset()
    return row


def reference(g,grid=2):
    rows=[]
    for name in OFFICIAL:
        for offset in [0,35]:
            rec=slow(g,name,offset,grid)
            print(name,offset,'%+.2f%%'%(rec['relative_displacement']*100),
                  round(rec['fork_N']),round(rec['balance_N'],1),flush=True)
            rows.append(rec)
    return rows


if __name__=='__main__':
    out=Path('work/slow.json')
    out.parent.mkdir(exist_ok=True)
    gpu=device()
    data=reference(gpu)
    out.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    gpu.close()
