"""Machined indicators for the imposed forces in the display bay, in mm."""
import math

from mathutils import Vector

from studio import Set,S


def mark(n):
    """Gauge graduations and the pointer share one linear 270-degree scale."""
    return math.radians(135+270*min(1.,max(0.,n/20000.)))


def centre(index):
    return (580*index-136.,-86.,47.)


def dial(index):
    x,y,z=centre(index)
    d=Set()
    def abspos(a,b,c):
        return (x+a,y+b,z+c)
    def face(key,radius,depth,cy,bevel=0.,n=128):
        d.shaft(key,abspos(0,cy,0),radius,depth,'Y',n,bevel)
    # Bracket, braided conduit and stepped metal bezel on the front of each bay.
    d.box('Shell',abspos(0,50,73),(56,36,54),4)
    d.box('Rail',abspos(0,37,63),(33,36,66),3)
    d.shaft('Zinc',abspos(0,21,68),10,44,'Z',32,.8)
    d.shaft('Gasket',abspos(0,21,77),11.5,11,'Z',24,.3)
    d.loom('Wire',[abspos(-34,14,53),abspos(-50,30,74),
                   abspos(-37,83,91),abspos(-9,129,99)],3.2)
    face('Obsidian',71,34,27,2)
    face('Zinc',73,8,11,.9)
    face('Cobalt',72.6,13,4,1.1)
    face('Rail',71,4,-2,.58)
    face('Gasket',68.5,2,-4,.26)
    face('Zinc',64.7,1.6,-4.5,.24)
    face('Obsidian',63.4,1.4,-4.9,.3)
    face('Cobalt',61,1,-5.3,.09)
    for i in range(8):
        t=i*math.tau/8+math.pi/8
        d.screw(abspos(66.6*math.cos(t),-5.1,66.6*math.sin(t)),1.35,'Y')
    for i in range(101):
        t=mark(200*i)
        c,s=math.cos(t),-math.sin(t)
        length,width=(8.,1.03) if i%10==0 else (6.,.7) if i%5==0 else (3.15,.4)
        radius=60-length/2
        key='White' if i%10==0 else 'Text' if i%5==0 else 'Ceramic'
        d.box(key,abspos(radius*c,-5.91,radius*s),(length,.16,width),.05,(0,t,0))
        if i%10==0:
            d.text(str(i//5),abspos(45.1*c,-6.,45.1*s),8.15,'Text')
    d.text('kN',abspos(0,-6.1,23),11.2,'Text')
    d.text('DRIVE   /   0'+str(index+1),abspos(0,-6.1,13.6),4.5,'Ice')
    d.box('Obsidian',abspos(0,-6.,-25.2),(34,.35,10.5),.11)
    d.text('0   —   20',abspos(0,-6.3,-25.2),6.8,'Text')
    d.text('F O R C E',abspos(0,-6.25,-38.7),4.6,'Ceramic')
    for sign in (-1,1):
        d.box('Zinc',abspos(22*sign,-6.,-37),(6,.25,.36),.1)
        d.screw(abspos(14*sign,-6.,-47),1.55,'Y')
    face('Rail',8,2,-7.25,.45,64)
    face('Gasket',6,2,-8.3,.33,64)
    face('Output',5,3.8,-9.9,.5,64)
    face('Zinc',3.65,1,-11.7,.23,64)
    d.finish()
    ptr=Set()
    # Tapered blade with a luminous centreline, not a flat screen graphic.
    blade=[(-14,-2.8),(-7,-1.8),(10,-1.4),(57.5,-.31),(59,0),(57.5,.31),(10,1.4),(-7,1.8),(-14,2.8)]
    n=len(blade)
    verts=[(a,b,c) for b in [-.48,.48] for a,c in blade]
    faces=[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]
    faces.extend((i,n+i,n+(i+1)%n,(i+1)%n) for i in range(n))
    ptr.add('Caution',.16,verts,faces)
    ptr.box('Gold',(26,-.54,0),(55,.16,.56),.06)
    ptr.shaft('Shell',(-10,0,0),3,1.7,'Y',24,.18)
    ptr.finish()
    for obj in ptr.objects:obj.location=Vector((x,y-9.9,z))*S
    def set_force(newtons):
        for obj in ptr.objects:obj.rotation_euler[1]=mark(newtons)
    set_force(0)
    return set_force
