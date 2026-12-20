"""CPU-only lower bounds on the distances between surviving pin and pedal volumes."""
from math import floor
import numpy as np

from geometry import FACES
from .cinema import array
from .evidence import RESULT,load,dump
from .interference import gaps
from .topology import geometry

ROOT=RESULT/'hull'
FILE=ROOT/'spacing.json'
THRESHOLD=.045
UNCERTAINTY=.0175


def simple(a,b):
    """A single axis giving positive separation suffices, optimal or not."""
    def directions(x):
        v=x[:,FACES]
        return np.cross(v[:,:,2]-v[:,:,0],v[:,:,3]-v[:,:,1])
    axes=np.concatenate((directions(a),directions(b)),axis=1)
    norm=np.linalg.norm(axes,axis=2)
    axes/=np.maximum(norm,1.e-14)[:,:,None]
    s=axes@a.transpose(0,2,1)
    t=axes@b.transpose(0,2,1)
    return np.maximum(s.min(2)-t.max(2),t.min(2)-s.max(2)).max(1)


def separation(a,b,rounding=UNCERTAINTY):
    assert 0<rounding<=UNCERTAINTY
    # Cap reported separations to allow early exclusion on x/y/z.
    assert len(a)>0 and len(b)>0
    amin,amax=a.min(1),a.max(1)
    bmin,bmax=b.min(1),b.max(1)
    local=np.flatnonzero(((amin<=bmax.max(0)+THRESHOLD)&(amax>=bmin.min(0)-THRESHOLD)).all(1))
    i,j=np.where(((amin[local,None]<=bmax+THRESHOLD)&(amax[local,None]>=bmin-THRESHOLD)).all(2))
    low=THRESHOLD
    for k in range(0,len(i),96):
        aa=a[local[i[k:k+96]]]
        bb=b[j[k:k+96]]
        bound=simple(aa,bb)
        # Search additional triplet normals and edge-edge directions only
        # for pairs where fast estimates lack a positive margin.
        missing=bound<=UNCERTAINTY+.003
        if missing.any():
            bound[missing]=np.maximum(bound[missing],gaps(aa[missing],bb[missing]))
        low=min(low,float(np.min(bound)))
    return max(0,floor((low-rounding)*1.e5))/1.e5


def controls():
    from .hull_test import BOX
    a=BOX[None]
    for offset in (.006,.017,.032,.04,.06):
        z=separation(a,a+[1+offset,0,0])
        assert abs(z-max(0,min(offset,THRESHOLD)-UNCERTAINTY))<.000011
    c=np.sqrt(.5)
    r=np.array([[c,c,0],[0,0,1],[c,-c,0]])
    assert .01248<separation(a@r,(a+[0,0,1.03])@r)<=.0125
    assert separation(a@r,(a+[0,0,.98])@r)==0.


def prove(packet,document,offset=0):
    cfg=document['config']
    assert cfg['sliding']==6 and cfg['grid']==2 and cfg['offset']==offset and offset in (0,35)
    m,parts,_=geometry(cfg['name'],2)
    assert packet['unit_mm']==.01 and packet['case']==document['case']
    steps=packet['steps']
    u=array(packet['delta_xyz_gzip'],packet['dtype']).reshape(len(steps)-1,len(m.xyz),3).cumsum(0)
    dead=np.zeros(len(m.cells),int)
    for k,step,*_ in document['deleted']:dead[k-1]=step
    records=[]
    for i,step in enumerate(steps):
        active=(dead==0)|(dead>step)
        x=m.xyz if not i else m.xyz+.01*u[i-1]
        assert np.isfinite(x).all()
        a=x[m.cells[active&(parts<=1)]]
        records.append([step,*[separation(a,x[m.cells[active&(parts==t)]]) for t in (4,5)]])
    z=np.array(records)[:,1:]
    return dict(case=document['case'],status=document['status'],extension=packet['extension'],
                snapshots=len(records),positive_both=int(np.sum((z>0).all(1))),
                minimum_pivot_mm=float(z[:,0].min()),minimum_output_mm=float(z[:,1].min()),
                samples=records)


def evidence():
    controls()
    cases=[]
    for file in sorted((ROOT/'snapshots').glob('*.json')):
        packet=load(file)
        dest=ROOT/'extended' if packet['extension'] else ROOT
        item=prove(packet,load(dest/'cases'/file.name))
        cases.append(item)
    assert cases
    return dict(maximum_queried_gap_mm=THRESHOLD,subtracted_rounding_mm=UNCERTAINTY,
                columns=['step','pivot_lower_mm','output_lower_mm'],cases=cases)


def save():
    dump(FILE,evidence())


def verify():
    assert evidence()==load(FILE)
    print('Recomputed the independent projection checks of both shafts')
