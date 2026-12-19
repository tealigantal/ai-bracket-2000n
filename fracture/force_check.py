"""Mass-only analytical and numerical controls for the prescribed force machine."""
import argparse
import numpy as np

from .force_ramp import ForceDevice, PROFILES, RAMP, WORK, ROOT, work
from .gpu import Device
from .model import F,I,pack
from .evidence import load,dump

WEIGHTS=np.array([.125,.25,.625],float)
MASS=np.array([1000.,2000.,3000.])
END=16.


def exact(t=END):
    # Integrals of F(s) and (t-s)*F(s) from rest. No damping or spring.
    prg=PROFILES['rise']
    r=RAMP
    assert r<=t and prg.target(t)<prg.cap
    s=t-r
    impulse=prg.rate*(r*r*(.25-1/np.pi**2)+.5*(s*s+r*s))
    position=prg.rate*(.5*(.5*t*r*r-r**3/3-(2*t-r)*(r/np.pi)**2)+r*s*s/4+s**3/6)
    return position*WEIGHTS/MASS,impulse*WEIGHTS/MASS


def execute(g,n):
    dt=END/n
    def zeros(*a,t=F):
        return g.array(np.zeros(a,t))
    it=g.array(np.ones(1,I))
    patch=g.array(pack(np.arange(3,dtype=I),WEIGHTS))
    x,v=zeros(3,3),zeros(3,3)
    rec=zeros(n,6)
    g.schedule=PROFILES['rise']
    # Deliberately supply dummy servo settings, which should have no effect.
    loadcell=g.kernel('actuator',256,[it,3,patch,x,dt,99.,RAMP,111.,rec,n],256)
    push=g.kernel('advance',3,[3,it,zeros(3,2,t=I),zeros(1,t=I),zeros(1,3),
                           g.array(MASS.astype(F)),zeros(3,t=I),g.array(WEIGHTS.astype(F)),
                           x,v,zeros(3,3),dt,0.,rec,n,zeros(3,3),zeros(3,2,t=np.float64)])
    batch=Device.batch(g,[loadcell,push],64)
    assert n%64==0
    for _ in range(n//64):batch()
    g.sync()
    data=rec.read().astype(float)
    assert not data[:,3:].any()
    assert np.array_equal(data[:,0],np.arange(n))
    f=np.r_[data[:,2],g.schedule.target(END)]
    dx,dv=x.read().astype(float),v.read().astype(float)
    assert not dx[:,:2].any() and not dv[:,:2].any()
    z=dx[:,2]
    velocity=dv[:,2]+.5*dt*f[-1]*WEIGHTS/MASS
    distance=np.r_[data[:,1],WEIGHTS@z]
    error=float(np.max(abs(PROFILES['rise'].target(np.arange(n+1)*dt)-f)))
    g.reset()
    return dict(increments=n,dt_ms=dt,force_error_N=error,position_mm=z.tolist(),
                centred_speed_mm_ms=velocity.tolist(),external_work_mJ=work(distance,f))


def verify(base=ROOT):
    proof=load(base/'check.json')
    assert proof['steps']==512 and proof['position_mm']==7. and proof['dt_ms']==.25
    assert proof['max_error_N']<.001
    a=np.array(proof['records'])
    assert (a[:,1]==7).all() and a[-1,2]==15000
    np.testing.assert_allclose(a[:,2],PROFILES['hold15'].target(a[:,0]*.25),atol=.001,rtol=0.)
    records=load(base/'masses.json')
    assert [d['increments'] for d in records]==[64,128,256]
    target,velocity=exact()
    errs=[]
    for d in records:
        n=d['increments']
        dt=END/n
        assert d['dt_ms']==dt and d['force_error_N']<.001
        x=np.array(d['position_mm'])
        v=np.array(d['centred_speed_mm_ms'])
        # Independent serial reference and an energy comparison.
        f=PROFILES['rise'].target(np.arange(n+1)*dt)
        u=np.cumsum(np.cumsum(f[:-1]))*dt**2
        np.testing.assert_allclose(x,u[-1]*WEIGHTS/MASS,rtol=1.e-6)
        np.testing.assert_allclose(v,dt*(np.sum(f[:-1])+.5*f[-1])*WEIGHTS/MASS,rtol=1.e-6)
        e=d['external_work_mJ']/(.5*np.sum(MASS*v*v))-1.
        assert abs(e)<.001
        errs.append(np.max(np.abs(np.r_[x/target-1,v/velocity-1])))
    assert np.all((np.array(errs[:-1])/errs[1:]>3.5)&(np.array(errs[:-1])/errs[1:]<4.5))
    assert errs[-1]<.00005
    # A variable ramp through unloading must preserve signed F du.
    assert work(np.array([0.,1.,3.,1.]),np.array([1.,2.,4.,6.]))==-2.5
    for schedule in PROFILES.values():
        t=np.linspace(0,schedule.end(),1001)
        f=schedule.target(t)
        assert not f[0] and f[-1]==schedule.cap and np.all(np.diff(f)>=0)
        assert np.isclose(work(f/120,f),.5*schedule.cap**2/120)
    print('Analytic mass test relative errors',np.around(errs,9))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--run',action='store_true')
    opt=ap.parse_args()
    if opt.run:
        device=ForceDevice()
        try:
            records=[execute(device,n) for n in (64,128,256)]
        finally:device.close()
        dump(WORK/'masses.json',records)
        verify(WORK)
    else:verify()
