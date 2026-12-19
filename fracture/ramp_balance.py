"""Check signed reactions using centroid motion and a kinetic-energy bound.

This calculation is downstream of the simulation. It cannot drive a trial.
"""
import numpy as np

from .model import nodal_mass,parts


def centroid(forces,mass,viscosity,interval):
    """Exact centroid solution if the *mean* net force is constant per batch."""
    assert mass>0 and viscosity>=0 and interval>0
    v=z=0.
    if viscosity:
        c=-np.expm1(-interval*viscosity)/viscosity
        d=(interval-c)/viscosity
    else:
        c,d=interval,.5*interval*interval
    x=[]
    for f in forces:
        a=f/mass
        z+=c*v+d*a
        v+=c*(a-viscosity*v)
        x.append(z)
    return np.asarray(x)


def balance(m,rows,idx,u,dt,viscosity,tstop):
    """Free z mass and signed external impulse; keep post-stop snapshots distinct."""
    mass=nodal_mass(m,parts(m)[1]).astype(np.float32).astype(float)
    blocked=[*m.bounds['left'],*m.bounds['right'],*m.bounds['fork']]
    mass[np.asarray(blocked)-1]=0
    total=float(mass.sum())
    batch=rows[0,0]*dt
    assert np.array_equal(rows[:,0],np.arange(1,len(rows)+1)*rows[0,0])
    assert np.all(rows[:,2]>=0) and 0<=viscosity*dt<2
    # Body and fork entries are support forces on the complete assembly.
    net=rows[:,20]+rows[:,21]+rows[:,22]
    estimate=centroid(net,total,viscosity,batch)[idx]
    measured=u[:,:,2]@mass/total
    impulse=(np.cumsum(net)*batch)[idx]
    # The damped central difference integrator samples velocities at half steps.
    # p_n * (1 - gamma dt / 2) + gamma M z_n = sum(F_z dt), p_0 = 0.
    weight=1-.5*viscosity*dt
    inferred=(impulse-viscosity*total*measured)/weight
    quantization=.00501*total*viscosity/weight
    magnitude=np.sqrt(2*total*rows[idx,2])
    excess=np.maximum(0.,np.abs(inferred)-quantization-magnitude)
    accepted=rows[idx,0]*dt<=tstop+1.e-9
    diff=np.abs(measured-estimate)
    evidence=[]
    for j,k in enumerate(idx):
        evidence.append([int(rows[k,0]),int(accepted[j]),
                         *[round(float(y[j]),6) for y in
                           (measured,estimate,impulse,inferred,magnitude,excess)]])
    return dict(moving_z_mass_g=round(total,6),viscosity_per_ms=viscosity,
                batch_ms=round(float(batch),9),quantization_N_ms=round(quantization,6),
                columns=['step','before_stop','centroid_z_mm','from_mean_forces_mm',
                         'impulse_N_ms','estimated_momentum_N_ms','kinetic_bound_N_ms',
                         'excess_after_rounding_N_ms'],snapshots=evidence,
                examined=int(accepted.sum()),exceedances=int(np.sum(excess[accepted]>0)),
                max_centroid_difference_mm=round(float(diff[accepted].max()),6) if accepted.any() else None)


def validate_centroid():
    """Analytic forcing, coast and reversal, with and without viscous decay."""
    for damping in (0.,.05,.8):
        mass=2345.
        f=7654.
        interval=.043
        times=np.arange(1,301)*interval
        def unit(t):
            t=np.maximum(t,0.)
            if not damping:return .5*t*t
            return (damping*t+np.expm1(-damping*t))/damping**2
        true=(unit(times)-unit(times-100*interval)-unit(times-200*interval))*f/mass
        response=centroid(np.repeat([f,0.,-f],100),mass,damping,interval)
        np.testing.assert_allclose(response,true,atol=2.e-10,rtol=0)
