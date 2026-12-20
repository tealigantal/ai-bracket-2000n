"""Conservative clearance for the camera only, independent of pin release."""
import numpy as np

if __package__:
    from .gallery import PITCH,TRANSFORM,hall,trace
    from .flight import COUNT,FPS,RAIL,C,S,drive,pose
else:
    from gallery import PITCH,TRANSFORM,hall,trace
    from flight import COUNT,FPS,RAIL,C,S,drive,pose


def boxes(p0,p1,face,c0,c1):
    # A planar triangle is inside the componentwise box of its vertices.
    # This holds for every interpolated mesh between a pair of stored surfaces.
    mn=np.minimum(p0,p1)[face].min(axis=1)
    mx=np.maximum(p0,p1)[face].max(axis=1)
    a=np.maximum(mn-c1,c0-mx).max(1)
    return float(a.min())


def habitat(c0,c1):
    # Props are all outside the audience corridor. Test every static quad.
    v,q=hall()
    corners=v[q[:,:4],:3]
    a=corners.min(1)
    b=corners.max(1)
    lower=np.full(len(c0),np.inf)
    for k in range(0,len(a),128):
        g=np.maximum(a[None,k:k+128]-c1[:,None],c0[:,None]-b[None,k:k+128])
        lower=np.minimum(lower,g.max(2).min(1))
    return lower


def piece(i,c0,c1,h0,h1):
    d=trace(i)
    v=d['position']@TRANSFORM
    v[:,:,1]+=PITCH*i
    times=d['frames'][:,1]
    steps=d['frames'][:,0]
    f=d['faces']
    o,n=f[:,4:].T
    death=d['dead']
    broad=np.maximum(v.min((0,1))-c1,c0-v.max((0,1))).max(1)
    lower=broad.copy()
    for j in np.flatnonzero(broad<12.):
        lo,hi=h0[j],h1[j]
        # Head travel is nondecreasing. Subdivide at every crossed solver snapshot.
        start=np.clip(np.searchsorted(times,lo,side='right')-1,0,len(times)-2)
        end=np.clip(np.searchsorted(times,hi,side='left')-1,start,len(times)-2)
        limit=1.e5
        for k in range(start,end+1):
            a,b=times[k:k+2]
            u,w=(max(a,lo)-a)/(b-a),(min(b,hi)-a)/(b-a)
            pp=v[k].astype('f8')
            dv=v[k+1].astype('f8')-pp
            p0,p1=pp+dv*u,pp+dv*w
            # Keep a superset of all visible faces during the interval.
            alive=(death==0)|(death>steps[k]-1.e-5)
            open_=(n<0)|((death[n]>0)&(death[n]<=steps[k+1]+1.e-5))
            keep=f[alive[o]&open_,:4]
            limit=min(limit,boxes(p0,p1,keep,c0[j],c1[j]))
        lower[j]=limit
    return lower


def check(verbose=False):
    # Shape-preserving Hermite interpolation keeps each camera axis between
    # its endpoints on each rail segment. Include keys within each shutter.
    t=np.arange(COUNT+1)/FPS
    c=C(t)[:,:3]
    c0=np.minimum(c[1:],c[:-1])
    c1=np.maximum(c[1:],c[:-1])
    for sec,*key in RAIL:
        j=min(int(sec*FPS),COUNT-1)
        c0[j]=np.minimum(c0[j],key[:3])
        c1[j]=np.maximum(c1[j],key[:3])
    z=S(t)[:,0].clip(0,300)
    assert (np.diff(z)>=-1.e-10).all()
    all_=np.array([habitat(c0,c1)]+[piece(i,c0,c1,z[:-1],z[1:]) for i in range(4)])
    lower=all_.min(0)-.002
    crosses=[]
    for i in range(4):
        y=i*PITCH
        below=(c[:,1]<y).astype(int)
        hits=np.flatnonzero(np.diff(below)<0)
        through=[int(k) for k in hits if t[k]>110]
        assert len(through)==1
        k=through[0]
        assert z[k]==300
        crosses.append(k)
    s=np.arange(COUNT*4+1)/(4*FPS)
    v=C(s)
    f=v[:,3:6]-v[:,:3]
    d=np.linalg.norm(f,axis=1)
    n=f/d[:,None]
    speed=np.degrees(np.arccos(np.clip((n[1:]*n[:-1]).sum(1),-1,1)))*4*FPS
    if verbose:
        print('Minimum corridor mm',all_.min(1),'at frames',all_.argmin(1))
        print('Minimum mm',lower.min(),'nonpositive',np.count_nonzero(lower<=0),'angle',speed.max())
        print('Crossings',crosses,lower[crosses])
    assert np.all(lower>.25)
    assert np.isfinite(speed).all() and speed.max()<85 and abs(n[:,2]).max()<.8
    return lower,crosses


if __name__=='__main__':
    check(True)
