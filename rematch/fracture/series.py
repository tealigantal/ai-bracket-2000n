"""Run non-ranking virtual overload cases in a fresh scratch directory."""
import argparse
from dataclasses import asdict,replace
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter, sleep

import numpy as np

from bench import OFFICIAL, entry
from .model import device
from .press import Config, Press

LIMIT=160.0  # imposed crosshead travel after the fixture was locked
FOLDER=Path('work/fracture')
PROFILE={
    'main':{},
    'coarse':{'grid':1},'fine':{'grid':3},
    'half_speed':{'speed':1.},'quarter_speed':{'speed':.5},
    'small_step':{'cfl':.4},
    'tighter':{'drive':20000.},
    'fixed_pair':{'sliding':0},
    'volume':{'local':.15},
    **{k:{'case':k} for k in ['short','long','soft','hard']},
}


def cases(profiles=('main',),offsets=(0,),names=OFFICIAL):
    for profile in profiles:
        for offset in offsets:
            for name in names:
                loc={0:'centre',35:'right',-35:'left'}[offset]
                yield f'{name}-{loc}-{profile}',replace(Config(name,2,offset),**PROFILE[profile])


def source_digest(cfg):
    h=sha256(json.dumps([asdict(cfg),entry(cfg.name),LIMIT],sort_keys=True).encode())
    for path in ['mesh.py','design.py','elastic.py','fracture/model.py','fracture/solid.cu',
                 'fracture/press.py','fracture/series.py','fracture/gpu.py']:
        h.update(Path(path).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


def travel(t,cfg):
    x=np.minimum(t/cfg.ramp,1.)
    return cfg.speed*(t-.5*cfg.ramp*(x+np.sin(np.pi*x)/np.pi))


def run(g,key,cfg,dest,frames=False,duty=.74):
    start=perf_counter()
    p=Press(g,cfg)
    shots=[]
    reserved=-5
    previous=(0,0)
    def capture():
        u,e=p.latest
        s=p.b.state.read()
        # Phase 0..1 is damage initiation, 1..2 is progress to material removal.
        progress=np.max(s[:,:,8]+s[:,:,11],axis=1)
        shots.append((p.count,u,np.rint(10000*progress).astype(np.uint16)))
    print('start',key,p.b.ne,'elements',flush=True)
    while True:
        tic=perf_counter()
        if not p.advance():break
        # Yield the shared display GPU between small, synchronized chunks.
        if duty<1:
            sleep((perf_counter()-tic)*(1/duty-1))
        x=float(travel(p.time_ms,cfg))
        changed=(p.onset>0 and previous[0]==0) or (previous[1]!=p.cut)
        if frames and (x-reserved>=4 or changed):
            capture()
            reserved=x
        if p.cut and not previous[1]:
            print('first erosion',p.status(),flush=True)
        previous=p.onset,p.cut
        if p.stop:break
        if x>=LIMIT:
            p.stop='travel_limit'
            break
    if p.count==0:
        raise ValueError((key,p.stop,getattr(p,'problem',None)))
    if frames and (not shots or shots[-1][0]!=p.count) and p.stop not in ('contact_search','numerical_limit'):
        capture()
    print(key,p.stop,getattr(p,'problem',None),p.status(),flush=True)
    u,event=p.latest
    digest=source_digest(cfg)
    dest.mkdir(exist_ok=True,parents=True)
    if shots:
        np.savez_compressed(dest/(key+'-frames.npz'),steps=[s[0] for s in shots],
                            u=np.stack([s[1] for s in shots]),
                            progress=np.stack([s[2] for s in shots]),digest=digest)
    # State of an eroded cell is frozen forever. Save its failing Gauss point.
    cut=np.flatnonzero(event[:,1])
    state=p.b.state.read()[cut,event[cut,2]]
    tmp=dest/(key+'.tmp.npz')
    np.savez_compressed(tmp,config=json.dumps(asdict(cfg)),dt=p.dt,stop=p.stop,
                        issue=json.dumps(getattr(p,'problem',None)),digest=digest,
                        event=event,diagnostics=np.array(p.rows),trace=np.vstack(p.scalar),
                        cut_state=state)
    tmp.replace(dest/(key+'.npz'))
    print(key,round(perf_counter()-start,1),'s',flush=True)
    g.reset()


def batch(profiles,offsets,names,dest=FOLDER,duty=.74):
    if not 0<duty<=1: raise ValueError('duty')
    g=device()
    try:
        for key,cfg in cases(profiles,offsets,names):
            frames=key.endswith('-main') and cfg.offset>=0
            file=dest/(key+'.npz')
            if file.exists():
                with np.load(file) as data:
                    if data['digest'].item()!=source_digest(cfg):
                        raise ValueError('Different solver inputs in '+str(file)+'; choose a new destination')
                if frames and not (dest/(key+'-frames.npz')).is_file():
                    raise ValueError('incomplete frames for '+key)
                print('verified inputs, skipping',key,flush=True)
                continue
            run(g,key,cfg,dest,frames,duty)
    finally:
        g.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profiles',nargs='+',choices=list(PROFILE),default=['main'])
    parser.add_argument('--offsets',nargs='+',type=int,choices=[0,35,-35],default=[0])
    parser.add_argument('--names',nargs='+',choices=list(OFFICIAL),default=list(OFFICIAL))
    parser.add_argument('--dest',type=Path,default=FOLDER)
    parser.add_argument('--duty',type=float,default=.74)
    args=parser.parse_args()
    batch(args.profiles,args.offsets,args.names,args.dest,args.duty)
