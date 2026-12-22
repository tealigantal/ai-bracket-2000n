"""Postprocess stored frames. Erosion alone cannot establish that a pin is out."""
import numpy as np
from scipy.spatial import ConvexHull
from design import BUSH,CENTRE

UNIT=.001                 # mm, rounded rectangular coordinates
MARGIN=.002               # > 2*sqrt(3)*UNIT/2


def plane(arm,shaft):
    """Strictly separate ALL surviving arm/pad nodes from ALL surviving pin nodes."""
    if min(len(arm),len(shaft))<4:return None
    a,b=arm[:,[0,2]],shaft[:,[0,2]]
    A,B=ConvexHull(a),ConvexHull(b)
    dirs=np.vstack((A.equations[:,:2],-B.equations[:,:2]))
    lower=(b[B.vertices]@dirs.T).min(0)-(a[A.vertices]@dirs.T).max(0)
    i=int(np.argmax(lower))
    n=np.array([dirs[i,0],0,dirs[i,1]])
    for sign in (-1,1):
        y=np.array([0.,sign,0.])
        if (shaft@y).min()-(arm@y).max()>(shaft@n).min()-(arm@n).max():n=y
    n=np.round(n,9)
    n/=np.linalg.norm(n)
    low,high=float((arm@n).max()),float((shaft@n).min())
    margin=np.floor((high-low-MARGIN)*1.e5)/1.e5
    if margin<=0:return None
    return dict(unit_xyz=n.round(10).tolist(),plane_mm=round((low+high)*.5,7),
                minimum_gap_mm=float(margin))


def solid_angle(a,b,c):
    numerator=np.sum(a*np.cross(b,c),axis=2)
    denominator=1.+np.sum(a*b+b*c+c*a,axis=2)
    return 2*np.arctan2(numerator,denominator)


def linked(loop,axis):
    """Closed polygon linking number. Close the pin polyline beyond the y and x spans."""
    if axis[0,1]>=loop[:,1].min()-MARGIN or axis[-1,1]<=loop[:,1].max()+MARGIN:return None
    xmax=max(loop[:,0].max(),axis[:,0].max())+10
    outer=axis[[-1,0]].copy()
    outer[:,0]=xmax
    pin=np.vstack((axis,outer))
    # Prove no edge-edge intersections even after coordinate rounding. Compare
    # enclosing boxes, not point distances. An inconclusive bound yields unknown.
    def boxes(x):
        y=np.roll(x,-1,axis=0)
        return np.minimum(x,y),np.maximum(x,y)
    al,ah=boxes(loop)
    bl,bh=boxes(pin)
    gap=np.maximum(al[:,None,:]-bh,bl-ah[:,None,:]).max(axis=2)
    if gap.min()<=MARGIN:return None
    # Unit directions between endpoints. Sum the signed solid angles of the
    # two triangles spanning each pair of straight edges, normalized by 4*pi.
    d=loop[:,None,:]-pin
    a=d/np.linalg.norm(d,axis=2)[:,:,None]
    b,c,e=np.roll(a,-1,0),np.roll(a,(-1,-1),(0,1)),np.roll(a,-1,1)
    x=(solid_angle(a,b,c)+solid_angle(a,c,e)).sum()/(4*np.pi)
    if abs(x-round(x))>1e-7:return None
    return int(round(x))


def edge_lifetimes(cells,nodes,dead):
    # An edge survives while at least one cell which owns it is still live.
    times=[]
    for a,b in zip(nodes,nodes[1:]):
        owners=(cells==a).any(axis=1)&(cells==b).any(axis=1)
        assert owners.any()
        d=dead[owners]
        if d.min()>0:times.append(int(d.max()))
    return min(times,default=None)


def pin_geometry(m,part,dead,key,label):
    cx=CENTRE[key]
    radius=m.design[key][1]/2+BUSH
    bore=sorted((np.arctan2(z,x-cx),i-1) for (fam,x,y,z),i in m.ids.items()
                if fam=='arm' and y==0 and abs(np.hypot(x-cx,z)-radius)<1e-6)
    axis=sorted((y,i-1) for (fam,x,y,z),i in m.ids.items() if fam==key and x==cx and z==0)
    a=[i for _,i in bore]
    b=[i for _,i in axis]
    assert len(a)==8*(m.level+1) and len(b)>2
    loops=edge_lifetimes(m.cells[part==0],a+a[:1],dead[part==0])
    pins=edge_lifetimes(m.cells[part==label],b,dead[part==label])
    assert abs(linked(m.xyz[a],m.xyz[b]))==1
    assert plane(m.xyz[np.unique(m.cells[part<=1])],m.xyz[np.unique(m.cells[part==label])]) is None
    return a,b,loops,pins


def audit(m,part,dead,steps,disp,dt,end,prg):
    result={}
    for key,label in [('pivot',4),('output',5)]:
        a,b,lost_ring,lost_axis=pin_geometry(m,part,dead,key,label)
        frames=[]
        for k,u in zip(steps,disp,strict=True):
            step=int(k)
            if step*dt>end+1e-9:continue
            x=m.xyz+UNIT*u
            live=(dead==0)|(dead>step)
            arm=x[np.unique(m.cells[live&(part<=1)])]
            shaft=x[np.unique(m.cells[live&(part==label)])]
            proof=plane(arm,shaft)
            hit=None
            if (not lost_ring or step<lost_ring) and (not lost_axis or step<lost_axis):
                hit=linked(x[a],x[b])
                if hit:assert proof is None
            frames.append(dict(step=step,time_ms=round(step*dt,6),
                               force_N=round(float(prg.target(step*dt)),3),
                               pin_deleted=int(np.sum((~live)&(part==label))),
                               bore_link=hit,plane=proof))
        i=len(frames)
        while i and frames[i-1]['plane'] and not frames[i-1]['pin_deleted']:i-=1
        result[key]=dict(frames=frames,
                         sustained_out=frames[i] if i+1<len(frames) else None,
                         complete_ring_link_frames=sum(bool(f['bore_link']) for f in frames))
    return result


def controls():
    t=np.arange(16)*np.pi/8
    a=np.column_stack([np.sin(t),0*t,np.cos(t)])
    b=np.array([[0.,-2,0.],[0.,0.,0.],[0.,2,0.]])
    assert abs(linked(a,b))==1 and linked(a,b)==-linked(a[::-1],b)
    assert linked(a,b+[0,0,2])==0 and linked(a,b+[0,5,0]) is None
    assert linked(a,b+[0,0,1]) is None
    assert plane(a,a*.8) is None
    for v in [[0,0,3],[0,3,0],[5,0,0],[-3,0,0]]:
        proof=plane(a,a+v)
        # The nearest edge normal differs from x/z by pi/16.
        assert proof and proof['minimum_gap_mm']>=np.cos(np.pi/16)-MARGIN-1e-5
        n=proof['unit_xyz']
        assert (a@n).max()+MARGIN/2<proof['plane_mm']<((a+v)@n).min()-MARGIN/2
