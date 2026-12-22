"""Separate force-controlled experiment. Never reuse a stroke-controlled trace."""
from dataclasses import dataclass,asdict
from hashlib import sha256
import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from bench import OFFICIAL
from . import hull
from .evidence import dump,load
from .gpu import Device
from .model import F,I,pack
from .press import Press,Config
from .series import source_digest
from .shared import Paced
from .topology import paths

HOME=Path(__file__).parent
WORK=Path('work/ramp')
ROOT=Path('results/fracture/ramp')
LIMIT=160.
RAMP=12.


@dataclass(frozen=True)
class Program:
    rate: int=200        # N/ms
    cap: int=20000       # N
    hold: int=12         # ms
    grid: int=2
    offset: int=0
    cfl: float=.60

    def config(self,name):
        return Config(name=name,grid=self.grid,offset=self.offset,sliding=6,cfl=self.cfl,ramp=RAMP)

    def target(self,t):
        t=np.asarray(t,float)
        r=np.minimum(t,RAMP)
        u=t-.5*(r+RAMP/np.pi*np.sin(np.pi*r/RAMP))
        return np.clip(u*self.rate,0.,self.cap)

    def end(self):
        return .5*RAMP+self.cap/self.rate+self.hold


PROFILES={
    'proof1':Program(grid=1,cap=2500,hold=60),
    'proof2':Program(grid=2,cap=2500,hold=60),
    'rise':Program(), 'slow':Program(rate=100),
    'hold14':Program(cap=14000,hold=60), 'hold15':Program(cap=15000,hold=60),
    'coarse':Program(grid=1),'fine':Program(grid=3),
    'right':Program(offset=35),'step':Program(cfl=.4),
    'slower':Program(rate=50),
}


def signature(program,name):
    h=sha256((source_digest(program.config(name))+hull.revision()).encode())
    h.update(json.dumps(asdict(program),sort_keys=True).encode())
    for f in ('force_ramp.py','force_ramp.cu'):
        h.update((HOME/f).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


class ForceDevice(hull.HullDevice):
    def __init__(self):
        self.guard=self.previous=None
        self.schedule=None
        Device.__init__(self,'\n'.join((HOME/f).read_text(encoding='utf8') for f in
                                       ('solid.cu','ring.cu','hull.cu','force_ramp.cu')))

    def kernel(self,name,n,args,threads=128):
        if name=='actuator':
            assert n==threads==256 and len(args)==10
            prg=self.schedule
            # The parent config's speed affects only the host diagnostic
            # interval. Its speed and spring constant never enter this kernel.
            params=args[:5]+[float(prg.rate),RAMP,float(prg.cap)]+args[8:]
            return Device.kernel(self,'force_ramp',n,params,threads)
        return super().kernel(name,n,args,threads)


def actuator_check(g):
    """Known patch translation, arbitrary displacement and plateau. No assembly."""
    w=np.array([.125,.25,.625],F)
    patch=g.array(pack(np.array([2,0,3],I),w))
    pos=g.array(np.array([[0,0,4],[0,0,-100],[0,0,-2],[0,0,10]],F))
    count=512
    dt=.25
    it=g.array(np.ones(1,I))
    out=g.array(np.zeros((count,6),F))
    g.schedule=prg=PROFILES['hold15']
    fn=g.kernel('actuator',256,[it,len(w),patch,pos,dt,2.,RAMP,1.e4,out,count],256)
    for _ in range(count):fn()
    g.sync()
    q=out.read().astype(float)
    np.testing.assert_array_equal(q[:,0],np.arange(count))
    assert (q[:,1]==7).all() and not q[:,3:].any()
    err=np.abs(q[:,2]-prg.target(q[:,0]*dt))
    assert np.max(err)<.001 and q[-1,2]==prg.cap and np.min(np.diff(q[:,2]))>=0
    data=dict(steps=count,dt_ms=dt,position_mm=float(q[0,1]),max_error_N=float(np.max(err)),
              records=q[[0,1,24,48,64,323,324,325,511]][:,:3].tolist())
    g.reset()
    return data


def work(x,f):
    """Trapezoidal F du and a separate integration-by-parts check."""
    a=.5*np.sum((f[1:]+f[:-1])*np.diff(x))
    b=x[-1]*f[-1]-x[0]*f[0]-.5*np.sum((x[1:]+x[:-1])*np.diff(f))
    assert np.isclose(a,b,atol=1.e-6,rtol=1.e-10)
    return float(a)


def simulate(g,name,profile,path):
    start=perf_counter()
    prg=PROFILES[profile]
    cfg=prg.config(name)
    g.g.schedule=prg
    p=Press(g,cfg)
    total=0.
    previous=0
    changes=[]
    readback=[]
    shots=[]
    last=0
    maxerr=0.
    first_limit=None
    # Sample 1 is the force at t=0. A deletion on step k happens at
    # (k-1)*dt, before the position is advanced to k*dt.
    def keep():
        if not shots or shots[-1][0]!=p.count:
            shots.append((p.count,p.latest[0].copy()))
    print('start',name,profile,p.b.ne,'cells',p.steps,'increments/batch',flush=True)
    while p.advance():
        a=p.record.read().astype(float)
        assert not a[:,3].any()
        values=prg.target(a[:,0]*p.dt)
        diff=float(np.max(np.abs(a[:,2]-values)))
        maxerr=max(diff,maxerr)
        assert maxerr<.0011
        f=np.r_[a[:,2],prg.target(p.count*p.dt)]
        # Use *observed* patch travel, including snap-through or rebound.
        z=np.r_[a[:,1],float(p.w.astype(float)@p.latest[0][:,2].astype(float))]
        assert abs(z[0]-previous)<.000025
        z[0]=previous
        previous=z[-1]
        total+=work(z,f)
        p.work=total
        r=list(p.rows[-1])
        r[1]=float(z[-1])
        r[5]=float(total)
        r[14]=0.
        p.rows[-1]=tuple(r)
        readback.append([float(f[-1]),*np.mean(a[:,[2,4,5]],axis=0),
                         float(np.min(z)),float(np.max(z))])
        # Retain event frames and scalar histories only in the rematch.
        first=p.count-p.steps
        if f[0]<2000<=f[-1] or (p.onset and (len(p.rows)==1 or not p.rows[-2][6])):
            keep()
        if p.cut!=last:
            event=p.latest[1][:,1]
            for k in sorted(set(event[event>first])):
                changes.append((int(k),float(z[k-1-first]),float(f[k-1-first])))
            keep()
            gap=paths(cfg,event)
            if gap['arm_span'] or gap['shoe_free']:
                p.stop=p.stop or ('arm_span' if gap['arm_span'] else 'shoe_free')
            if not last:print('first loss',name,profile,changes[0],flush=True)
            last=p.cut
        if not p.stop and 300+r[17]<=75:p.stop='crossed_fork'
        if np.max(z)>=LIMIT:
            first_limit=int(first+np.flatnonzero(z>=LIMIT)[0])
            p.stop=p.stop or 'stroke'
        if not p.stop and p.time_ms>=prg.end():p.stop='time'
        if p.stop:break
    if p.count==0:raise RuntimeError((name,profile,p.stop))
    keep()
    _,ev=p.latest
    cut=np.flatnonzero(ev[:,1])
    final_state=p.b.state.read()[cut,ev[cut,2]]
    guard=dict(revision=hull.revision(),inputs=signature(prg,name),statistics=g.guard.readout())
    hull.validate(guard,p.stop,p.count)
    tmp=path.with_suffix('.partial.npz')
    np.savez_compressed(tmp,name=name,profile=profile,inputs=signature(prg,name),dt=p.dt,
        stop=p.stop,issue=json.dumps(getattr(p,'problem',None)),event=ev,cut_state=final_state,
        diagnostics=np.array(p.rows),changes=np.array(changes).reshape(-1,3),
        measured=np.array(readback),max_error=maxerr,guard=json.dumps(guard),
        first_limit=first_limit or -1,
        steps=[i for i,_ in shots],u=np.array([u for _,u in shots]),
        solve_seconds=perf_counter()-start)
    tmp.replace(path)
    print('end',name,profile,p.stop,'ms',round(p.time_ms,3),'z',round(previous,3),
          'N',round(float(readback[-1][0]),2),'lost',p.cut,paths(cfg,ev[:,1]),
          round(perf_counter()-start,1),'seconds',flush=True)
    g.reset()


def run(labels,names,duty):
    WORK.mkdir(parents=True,exist_ok=True)
    device=ForceDevice()
    try:
        with device.setup():
            proof=actuator_check(device)
            print('actuator',proof,flush=True)
            test=WORK/'check.json'
            if test.exists():assert load(test)==proof
            else:dump(test,proof)
            g=Paced(device,duty)
            for label in labels:
                for name in names:
                    path=WORK/(name+'-'+label+'.npz')
                    if path.exists():
                        with np.load(path,allow_pickle=False) as z:
                            assert z['inputs'].item()==signature(PROFILES[label],name)
                        print('inputs match',path.stem,flush=True)
                    else:simulate(g,name,label,path)
    finally:
        device.close()


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--profiles',choices=tuple(PROFILES),nargs='+',default=['rise'])
    cli.add_argument('--names',choices=tuple(OFFICIAL)+('reference','poly_combo','poly_arm','poly_cheeks','poly_pad'),nargs='+',default=list(OFFICIAL))
    cli.add_argument('--duty',type=float,default=.42)
    cli.add_argument('--check',action='store_true')
    a=cli.parse_args()
    if not 0<a.duty<=1:raise ValueError('duty')
    run([] if a.check else a.profiles,a.names,a.duty)
