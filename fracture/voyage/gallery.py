"""Four unscaled pedal assemblies on an exhibit rail. Scene props transmit no load."""
from functools import lru_cache
import math

import numpy as np

from fracture.tracking import NAMES

PITCH=640.
# In this gallery the model's x axis is down, y goes along the four bays.
TRANSFORM=np.array([[0,0,-1],[0,1,0],[1,0,0]],'f4')


class Shop:
    def __init__(self):
        self.points=[]
        self.quads=[]

    def add(self,mat,verts,quads):
        i=len(self.points)
        self.points.extend(verts)
        self.quads.extend([(i+a,i+b,i+c,i+d,mat) for a,b,c,d in quads])

    def box(self,mat,c,s):
        x,y,z=c
        a,b,d=(l*.5 for l in s)
        self.add(mat,[(x+u*a,y+v*b,z+w*d) for w in (-1,1) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]],
                 [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])

    def cylinder(self,mat,c,r,h,axis=2,num=16,inner=0):
        def p(x,y,t):
            q=(x,y,t) if axis==2 else (x,t,y) if axis==1 else (t,x,y)
            return tuple(v+w for v,w in zip(c,q))
        v=[]
        for radius,t in [(r,-h/2),(r,h/2),(inner,h/2),(inner,-h/2)]:
            v.extend(p(radius*math.cos(i*math.tau/num),radius*math.sin(i*math.tau/num),t) for i in range(num))
        faces=[]
        for i in range(num):
            j=(i+1)%num
            for k in range(4):
                if k==2 and not inner:continue
                u,b=k*num,(k+1)%4*num
                faces.append((u+i,u+j,b+j,b+i))
        self.add(mat,v,faces)

    def digit(self,x,y,z,key,scale,m):
        shape={'0':'agbcde','1':'ce','2':'acfdb','3':'acfed','4':'gfce',
               '5':'agfed','6':'agbfed','7':'ace','8':'abcdefg','9':'agfced'}
        seg={'a':(0,2,1.9,.32),'f':(0,0,1.9,.32),'d':(0,-2,1.9,.32),
             'g':(-1,1,.32,1.85),'b':(-1,-1,.32,1.85),'c':(1,1,.32,1.85),'e':(1,-1,.32,1.85)}
        for idx,v in enumerate(key):
            for segid in shape[v]:
                u,w,a,b=seg[segid]
                self.box(m,(x+(idx*3.1+u)*scale,y,z+w*scale),(a*scale,.19,b*scale))

    def frame(self,i):
        y=i*PITCH
        b=self.box
        c=self.cylinder
        b(11,(0,y,164),(130,102,128))
        b(8,(0,y,104),(114,94,8))
        b(7,(0,y,128),(122,112,34))
        for t in (-1,1):
            b(8,(t*43,y,146),(8,110,65))
            b(7,(t*83,y,195),(26,122,60))
            b(14,(t*83,y,188),(27,124,8))
            b(15,(t*85,y,337),(64,82,228))
            for u in (-1,1):
                b(8,(t*85+u*29,y,336),(7,87,226))
            c(8,(t*72,y,168),9,115,1,12)
        for s in (-1,1):
            b(7,(0,y+s*65,137),(273,18,62))
            b(11,(0,y+s*75,137),(254,3.1,51))
            for t in (-1,1):
                for z in [119,155]:
                    x=t*119
                    c(8,(x,y+s*77,z),3.7,2,1,12)
                    c(11,(x,y+s*78,z),2.4,2.1,1,6)
                for j in range(i+1):
                    b(10 if i==3 else 12,(t*(94-8*j),y+s*77.2,137),(4.,.6,19.))
                for x in (36,46,56):
                    b(7,(x*t,y+s*77.2,137),(.95,.6,30.))
            if s==-1:self.digit(-11,y+s*77.5,137,'0'+str(i+1),7.2,19)
            if s==1:
                b(12,(0,y+s*77.3,137),(64,.5,1.5))
            b(9,(0,y+s*63,105),(188,4,1.7))
        # An index at the floor of each bay. It never touches the simulated parts.
        for dx in (-175,210,345):
            b(7,(dx,y,-515),(68,118,48))
            b(8,(dx,y,-487),(60,113,6))
            b(11,(dx,y,-481),(56,80,6))
            for t in (-1,1):
                b(10 if dx==345 else 9,(dx,y+31*t,-477),(33,2,2.1))
        for dx in (-151,-161):
            c(8,(dx,y,267),4,160,2,16)
            for q in (194,213,328,345):c(11,(dx,y,q),6,7,2,16)

    def hall(self):
        b=self.box
        c=self.cylinder
        b(13,(-608,960,100),(17,5800,1370))
        b(13,(2588,960,100),(24,5800,1370))
        b(15,(990,960,-563),(3290,5800,22))
        b(17,(990,960,767),(3290,5800,44))
        for y in (-1920,3840):
            b(15,(990,y,0),(3290,36,1600))
            inner=y+(-1 if y>0 else 1)*46
            for d in range(-4,16):
                b(7,(d*160,inner,65),(19,62,1320))
                b(9 if d%2 or d<0 else 10,(d*160+41,inner,120),(5,12,894))
            for z in (-378,-406,440,460,682):
                b(7,(990,inner,z),(3100,95,18))
        for k in range(-5,12):
            y=k*320
            for x,sgn in [(-590,1),(2572,-1)]:
                b(7,(x,y,80),(58,76,1380))
                b(8,(x+30*sgn,y,80),(10,71,1380))
                b(11,(x+37*sgn,y,80),(7,52,1380))
                for z in (-310,90,490):
                    b(9 if k%4 else 10,(x+41*sgn,y,z),(7,10,304))
                    for v in (-178,178):b(7,(x+46*sgn,y,z+v),(28,68,14))
                b(17,(x+14*sgn,y+161,-118),(11,211,550))
                for a in (40,49,63,254,271):
                    c(7 if a<50 else 8,(x+46*sgn,y+a,74),4,1310,2,8)
            b(7,(998,y,699),(3150,56,107))
            b(11,(998,y,648),(3150,32,6))
            b(9,(998,y,644),(2350,12,5))
            for x in (-430,610,1240,1780):
                b(7,(x,y,-546),(58,278,18))
                b(9 if x!=610 else 10,(x,y,-533),(8,244,8))
        for t in (-1,1):
            for x in (-248,356):
                x+=t*70
                for z,r in ((427,19),(466,28),(511,8),(532,10)):
                    c(8 if r>20 else 7,(x,960,z),r,5550,1,20)
                b(7,(x,960,-549),(98,5490,47))
                b(11,(x,960,-520),(74,5490,16))
                b(8,(x,960,-507),(41,5490,10))
                b(12,(x,960,-501),(3,5490,4))
            for k in range(4):
                c(14 if k==1 else 7,(-455,960,t*(287+21*k)),8.2,5560,1,12)
        b(7,(0,960,483),(244,5470,75))
        for x in (-107,107):
            b(8,(x,960,439),(26,5470,16))
            b(9,(x,960,428),(7,5470,5))
        for i in range(4):self.frame(i)
        xyz=np.asarray(self.points,'f4')
        return np.hstack([xyz,xyz]),np.asarray(self.quads,'i4')


@lru_cache(maxsize=4)
def trace(index):
    # Reconstruct from public displacement snapshots, including signed Y components.
    from fracture.transfer import payload
    from fracture.cinema import unpack
    name=NAMES[index]
    return unpack(name,payload(name))


def station(index,h):
    d=trace(index)
    axes=d['frames']
    loc=np.interp(h,axes[:,1],np.arange(len(axes)))
    k=min(int(loc),len(axes)-2)
    a=loc-k
    step=(1-a)*axes[k,0]+a*axes[k+1,0]
    dead=d['dead']
    gone=(dead>0)&(dead<=step)
    faces=d['faces']
    kept=~gone[faces[:,4]]&((faces[:,5]<0)|gone[faces[:,5]])
    face=faces[kept]
    mat=np.where(face[:,5]<0,d['part'][face[:,4]],6)
    xyz=((1-a)*d['position'][k]+a*d['position'][k+1])@TRANSFORM
    xyz[:,1]+=PITCH*index
    vertices=np.column_stack([xyz,d['position'][0]])
    return vertices,np.column_stack([face[:,:4],mat]),step,int(gone.sum())


@lru_cache(maxsize=2)
def stage(h):
    vertices,quads=hall()
    v=[vertices]
    q=[quads]
    num=len(vertices)
    for i in range(4):
        points,tri,*_=station(i,h)
        tri[:,:4]+=num
        num+=len(points)
        v.append(points)
        q.append(tri)
    return np.vstack(v),np.vstack(q)


@lru_cache(maxsize=1)
def hall():
    return Shop().hall()
