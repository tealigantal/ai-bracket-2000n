"""Twin plates, mm / N / MPa. All material curves are fictional."""
from dataclasses import dataclass
from collections import defaultdict
import math
import json

MATS = {'S':(210000,.30,7.85,320,480), 'A':(70000,.33,2.70,210,300),
        'T':(110000,.34,4.50,650,850)}
BASE = dict(material='S',t=10,heights=[50]*5,title='等高对照')
X = [0,12,30,60,90,120,140,180]
R = 8.2


def unique(items):
    if len(items)!=len(dict(items)):
        raise ValueError('duplicate key')
    return dict(items)


def parse(raw):
    decoder = json.JSONDecoder(object_pairs_hook=unique)
    designs = []
    i=0
    while (i:=raw.find('{',i))!=-1:
        try:
            obj, i = decoder.raw_decode(raw,i)
        except json.JSONDecodeError:
            i+=1
            continue
        if isinstance(obj,dict) and {'material','t','heights'}<=obj.keys():
            designs.append(obj)
    if len(designs)!=1:
        raise ValueError('expected exactly one design')
    d=designs[0]
    if not isinstance(d['material'],str) or d['material'] not in MATS:
        raise ValueError('material')
    if type(d['t'])!=int or type(d['heights'])!=list or len(d['heights'])!=5:
        raise ValueError('shape')
    if any(type(h)!=int for h in d['heights']):
        raise ValueError('height')
    return {k:d[k] for k in ('material','t','heights')} | {
        k:d[k] for k in ('title','note') if isinstance(d.get(k),str)}


def fit(d):
    # Axial socket insertion up to x=10, then slide the coaxial pin along y.
    # A polygonal bore's minimum radius is measured to its chord.
    t=d['t']
    gaps=dict(socket_depth=12-10,slot_inner=12-11.5,slot_outer=24.5-(12+t),
              slot_height=25.5-25,arm_side=12-8,pin_end=28-12-t,
              pin_radial=R*math.cos(math.pi/32)-8,
              eye_wall=min(20,d['heights'][-1]/2)-R,
              side_envelope=34-max(50,*d['heights'])/2)
    return dict(clearance_mm=gaps,interference=[k for k,v in gaps.items() if v<=0],
                in_range=4<=t<=12 and all(24<=h<=64 for h in d['heights']))


def check(d):
    report=fit(d)
    if report['interference'] or not report['in_range']:
        raise ValueError(report)


def heights(d):
    return [50,50,*d['heights'],d['heights'][-1]]


def properties(d):
    vals=heights(d)
    area=sum((b-a)*(h+k)/2 for a,b,h,k in zip(X,X[1:],vals,vals[1:]))-math.pi*R**2
    stress,x=max((6*3000*(160-x)/(d['t']*(h+(k-h)*(x-a)/(b-a))**2),x)
        for a,b,h,k in zip(X[:-2],X[1:],vals,vals[1:])
        for x in (i/10 for i in range(a*10,b*10+1)))
    m=MATS[d['material']]
    return dict(mass_g=area*2*d['t']*m[2]/1000,nominal_MPa=stress,
                nominal_ratio=stress/m[3],nominal_x=x)


@dataclass
class Mesh:
    xy:list
    quads:list
    fixed:list
    weights:dict
    t:int
    r:int
    force:float

    def xyz(self):
        return [(x,12+self.t*(.5-j/self.r),z) for j in range(self.r+1) for x,z in self.xy]

    def bricks(self):
        n=len(self.xy)
        return [tuple(i+j*n+1 for j in (l,l+1) for i in q)
                for l in range(self.r) for q in self.quads]

    def layers(self):
        return [(j,(.5 if j in (0,self.r) else 1.)/self.r) for j in range(self.r+1)]

    def triangles(self):
        return [tri for a,b,c,d in self.quads for tri in ((a,b,c),(a,c,d))]


def mesh(d,r):
    """Side view x,z. Center y=12 for the solver. Export shifts to actual plate centers."""
    xy,ids,quads=[],{},[]
    def node(x,z):
        point=(round(x,10),round(z,10))
        if point not in ids:
            ids[point]=len(xy)
            xy.append(point)
        return ids[point]
    n=8*r
    if d:
        check(d)
        vals=heights(d)
        spans=zip(X,X[1:],vals,vals[1:],[3,4,6,6,6,4])
    else:
        spans=[(0,180,12,12,36)]
    prev=None
    for a,b,h,k,count in spans:
        for j in range(count*r+1):
            if j==0 and prev is not None:
                continue
            u=j/(count*r)
            col=[node(a+u*(b-a),(i/n-.5)*(h+u*(k-h))) for i in range(n+1)]
            if prev is not None:
                quads.extend((prev[i],col[i],col[i+1],prev[i+1]) for i in range(n))
            prev=col
    w=defaultdict(float)
    if d:
        half=vals[-1]/2
        corners=[(20,-half),(20,half),(-20,half),(-20,-half),(20,-half)]
        outer=[(a+(c-a)*j/n,b+(f-b)*j/n) for (a,b),(c,f) in zip(corners,corners[1:]) for j in range(n)]
        inner=[(R*math.cos(math.tau*(i/(4*n)-.125)),R*math.sin(math.tau*(i/(4*n)-.125))) for i in range(4*n)]
        for j in range(4*r+1):
            u=j/(4*r)
            ring=[node(160+x+u*(a-x),z+u*(b-z)) for (x,z),(a,b) in zip(inner,outer)]
            for i in range(4*n):
                if j:
                    quads.append((old[i-1],ring[i-1],ring[i],old[i]))
                elif inner[i-1][1]+inner[i][1]>0:
                    ww=abs(inner[i-1][0]-inner[i][0])/(4*R)
                    w[ring[i-1]]+=ww
                    w[ring[i]]+=ww
            old=ring
    else:
        for i in range(n):
            w[prev[i]]+=.5/n
            w[prev[i+1]]+=.5/n
    if not math.isclose(sum(w.values()),1) or not math.isclose(sum(xy[i][0]*v for i,v in w.items()),160 if d else 180):
        raise ValueError('load distribution')
    fixed=[i for i,(x,_) in enumerate(xy) if x==0]
    return Mesh(xy,quads,fixed,dict(w),d['t'] if d else 12,r,3000 if d else 20)


def deck(m,mat,plastic=False,plate_loads=None):
    E,nu,_,sy,_=MATS[mat]
    n=len(m.xy)
    rows=['*HEADING','Twin support: one plate','*NODE,NSET=ALLN']
    rows.extend(f'{i},{x:.11g},{y:.11g},{z:.11g}' for i,(x,y,z) in enumerate(m.xyz(),1))
    rows.append('*ELEMENT,TYPE=C3D8I,ELSET=SOLID')
    rows.extend(','.join(map(str,[i,*el])) for i,el in enumerate(m.bricks(),1))
    rows.append('*NSET,NSET=ROOT')
    rows.extend(str(i+j*n+1) for j,_ in m.layers() for i in m.fixed)
    rows.extend(['*MATERIAL,NAME=M','*ELASTIC',f'{E},{nu}'])
    if plastic:
        rows.extend(['*PLASTIC',f'{sy},0.',f'{sy+E*.001},0.10'])
    rows.extend(['*SOLID SECTION,ELSET=SOLID,MATERIAL=M','*BOUNDARY','ROOT,1,3'])
    for load in ((0,m.force,0) if plate_loads is None else plate_loads):
        rows.extend(['*STEP,INC=100','*STATIC,SOLVER=SPOOLES'])
        if plastic:
            rows.append('0.25,1.,1.e-5,0.5' if plate_loads is None else '1.,1.,1.e-5,1.')
        rows.append('*CLOAD,OP=NEW')
        rows.extend(f'{i+j*n+1},3,{load*w*q:.12g}' for j,q in m.layers() for i,w in m.weights.items())
        rows.extend(['*NODE PRINT,NSET=ROOT,FREQUENCY=99999','RF',
                     '*NODE PRINT,NSET=ALLN,FREQUENCY=99999','U',
                     '*EL PRINT,ELSET=SOLID,FREQUENCY=99999',
                     ('PEEQ' if plate_loads is None else 'PEEQ\nS') if plastic else 'S',
                     '*END STEP'])
    return '\n'.join(rows)+'\n'
