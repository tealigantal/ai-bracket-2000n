"""Continuation in the time domain with a mirrored unload and a zero-force tail."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import numpy as np

from . import force_ramp as rig

HOME=Path(__file__).parent
KEY='unload14'
REFERENCE='hold14'


def revision():
    h=sha256()
    for f in ['unload.py','unload.cu','force_ramp.cu']:
        h.update((HOME/f).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


@dataclass(frozen=True)
class Release(rig.Program):
    cap: int=14000
    hold: int=60
    rest: int=120
    law_digest: str=revision()

    def __post_init__(self):
        assert (self.rate,self.cap,self.hold,self.grid,self.offset,self.cfl,self.rest)==(200,14000,60,2,0,.60,120)

    def turn(self):
        return self.cap/self.rate+rig.RAMP/2+self.hold

    def zero(self):
        return self.turn()+self.cap/self.rate+rig.RAMP/2

    def end(self):
        return self.zero()+self.rest

    def target(self,t):
        t=np.asarray(t,float)
        mapped=np.where(t<=self.turn(),t,np.maximum(0.,self.zero()-t))
        return super().target(mapped)


LAW=Release()


def check():
    # A time-reversed commanded load does not reverse mechanical evolution.
    p=LAW
    assert p.turn()==136. and p.zero()==212. and p.end()==332.
    t=np.arange(0.,p.end()+.125,.125)
    f=p.target(t)
    b=rig.PROFILES[REFERENCE]
    assert np.array_equal(f[t<=p.turn()],b.target(t[t<=p.turn()]))
    assert np.array_equal(f[t<=76],f[(t>=p.turn())&(t<=p.zero())][::-1])
    assert np.all(f[t>=p.zero()]==0.) and np.max(f)==p.cap
    assert np.all(np.diff(f[t<=p.turn()])>=0.) and np.all(np.diff(f[t>=p.turn()])<=0.)
    # Integral of symmetric half-cosine ramp, plateau and mirrored descent.
    net=.5*np.sum((f[:-1]+f[1:])*np.diff(t))
    reference=2*rig.RAMP*.5*p.rate*(rig.RAMP/2-2*rig.RAMP/np.pi**2)
    reference+=p.rate*((p.cap/p.rate)**2-(rig.RAMP/2)**2)+p.cap*p.hold
    assert abs(net-reference)<1.
    return t,f


class UnloadDevice(rig.ForceDevice):
    def __init__(self):
        self.guard=self.previous=self.schedule=None
        rig.Device.__init__(self,'\n'.join((HOME/f).read_text(encoding='utf8')
                                           for f in ['solid.cu','ring.cu','hull.cu','unload.cu']))


def verify_actuator(proof):
    t,f=check()
    rows=np.asarray(proof['step_position_mm_force_N'])
    assert proof['digest']==revision() and proof['dt_ms']==.125 and rows.shape==(len(t),3)
    np.testing.assert_array_equal(rows[:,0],np.arange(len(t)))
    np.testing.assert_array_equal(rows[:,1],np.full(len(t),7.))
    np.testing.assert_allclose(rows[:,2],f,atol=.001,rtol=0)
    assert np.all(rows[t>=LAW.zero(),2]==0.)
    print('Verified prescribed unloading to zero on',len(t),'command samples')


def actuator(g):
    t,_=check()
    n=len(t)
    w=np.array([.125,.25,.625],rig.F)
    patch=g.array(rig.pack(np.array([2,0,3],rig.I),w))
    pos=g.array(np.array([[0,0,4],[0,0,-100],[0,0,-2],[0,0,10]],rig.F))
    it=g.array(np.ones(1,rig.I))
    out=g.array(np.zeros((n,6),rig.F))
    g.schedule=LAW
    fn=g.kernel('actuator',256,[it,len(w),patch,pos,.125,2.,rig.RAMP,1.e4,out,n],256)
    for _ in range(n):fn()
    g.sync()
    q=out.read().astype(float)
    assert not q[:,3:].any()
    proof=dict(digest=revision(),dt_ms=.125,step_position_mm_force_N=q[:,:3].tolist())
    verify_actuator(proof)
    g.reset()
    return proof


def execute(duty):
    if not 0<duty<=1:raise ValueError('duty')
    for name in rig.OFFICIAL:
        ref=rig.WORK/(name+'-'+REFERENCE+'.npz')
        with np.load(ref,allow_pickle=False) as z:
            assert z['inputs'].item()==rig.signature(rig.PROFILES[REFERENCE],name)
            assert z['stop'].item()=='time' and not z['event'][:,1].any()
    assert KEY not in rig.PROFILES
    device=UnloadDevice()
    try:
        rig.PROFILES[KEY]=LAW
        with device.setup():
            proof=actuator(device)
            path=rig.WORK/'unload-check.json'
            if path.exists():assert rig.load(path)==proof
            else:rig.dump(path,proof)
            g=rig.Paced(device,duty)
            for name in rig.OFFICIAL:
                dest=rig.WORK/(name+'-'+KEY+'.npz')
                if dest.exists():
                    with np.load(dest,allow_pickle=False) as z:
                        assert z['inputs'].item()==rig.signature(LAW,name)
                    continue
                rig.simulate(g,name,KEY,dest)
    finally:
        del rig.PROFILES[KEY]
        device.close()


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--run',action='store_true')
    cli.add_argument('--duty',type=float,default=.45)
    args=cli.parse_args()
    check()
    print('Verified analytical 14 kN rise, 60 ms plateau, mirrored unloading and 120 ms zero hold')
    if args.run:execute(args.duty)
