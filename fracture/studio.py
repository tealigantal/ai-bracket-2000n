"""Original gallery and lighting for the educational specimen view in Blender 4.5.

Dimensions of the set and camera path are in specimen millimetres. None of
the background props is a mechanical part or an input to the solver.
"""
import math
import random
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector, Euler

from tracking import NAMES, PITCH

S=.01
M={}
PI=math.pi


def mesh(name,vertices,faces):
    item=bpy.data.meshes.new(name)
    item.from_pydata(vertices,[],faces)
    item.update()
    return item


def place(data,label):
    obj=bpy.data.objects.new(label,data)
    bpy.context.collection.objects.link(obj)
    return obj


def bevel(obj,d,steps=2,angle=36.):
    mod=obj.modifiers.new('Optical edge highlight','BEVEL')
    mod.width=d*S
    mod.segments=steps
    mod.limit_method='ANGLE'
    mod.angle_limit=math.radians(angle)
    mod.harden_normals=True
    mod.use_clamp_overlap=True
    return mod


def surface(key,col,metal=0.,rough=.35,glow=0.,grain=0.,stretch=(1,1,1)):
    m=bpy.data.materials.new(key)
    M[key]=m
    m.diffuse_color=(*col,1.)
    m.use_nodes=True
    n=m.node_tree.nodes
    wire=m.node_tree.links.new
    b=n.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*col,1)
    b.inputs['Metallic'].default_value=metal
    b.inputs['Roughness'].default_value=rough
    if glow:
        b.inputs['Emission Color'].default_value=(*col,1)
        b.inputs['Emission Strength'].default_value=glow
        # A self-lit indicator is not a lighting rig.
        if hasattr(m,'cycles'):m.cycles.emission_sampling='NONE'
    if grain:
        specimen=key in ('Arm satin steel','Fracture surface','Pedal','Patch','Cheeks','Hinge','Output')
        source=n.new('ShaderNodeAttribute' if specimen else 'ShaderNodeTexCoord')
        if specimen:source.attribute_name='reference'
        mul=n.new('ShaderNodeVectorMath')
        mul.operation='MULTIPLY'
        mul.inputs[1].default_value=stretch
        wire(source.outputs['Vector' if specimen else 'Object'],mul.inputs[0])
        noise=n.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=grain
        noise.inputs['Detail'].default_value=2.
        noise.inputs['Roughness'].default_value=.62
        wire(mul.outputs[0],noise.inputs['Vector'])
        r=n.new('ShaderNodeMapRange')
        r.inputs['To Min'].default_value=max(.01,rough-.12)
        r.inputs['To Max'].default_value=min(.94,rough+.14)
        wire(noise.outputs['Fac'],r.inputs[0])
        wire(r.outputs[0],b.inputs['Roughness'])
        bump=n.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.074 if specimen else .107
        bump.inputs['Distance'].default_value=.00052
        wire(noise.outputs['Fac'],bump.inputs['Height'])
        wire(bump.outputs[0],b.inputs['Normal'])
    return m


def materials():
    surface('Arm satin steel',(.34,.415,.48),.79,.30,grain=135,stretch=(2.6,2.6,.38))
    surface('Fracture surface',(.59,.46,.31),.64,.53,grain=36)
    surface('Pedal',(.225,.305,.39),.75,.31,grain=140,stretch=(.16,1.7,1.7))
    surface('Patch',(.97,.36,.062),.38,.31,.16,grain=97)
    surface('Cheeks',(.158,.23,.29),.73,.28,grain=80)
    surface('Hinge',(.48,.57,.62),.91,.18,grain=125)
    surface('Output',(.92,.345,.057),.72,.24,.075,grain=100,stretch=(.25,2,2))
    surface('Output end',(.96,.329,.034),.78,.25,.095)
    surface('Obsidian',(.011,.018,.024),.5,.295)
    surface('Gasket',(.007,.010,.011),.12,.61)
    surface('Shell',(.094,.145,.19),.73,.30,grain=52)
    surface('Cobalt',(.021,.044,.066),.55,.35,grain=58)
    surface('Rail',(.255,.34,.395),.83,.26)
    surface('Zinc',(.41,.455,.455),.9,.21)
    surface('Milk',(.64,.618,.53),.38,.28,grain=55)
    surface('Ceramic',(.315,.345,.36),.48,.31)
    surface('Caution',(.89,.298,.026),.38,.34)
    surface('Wire',(.54,.078,.01),.24,.38)
    surface('Ice',(.48,.855,1.),.1,.2,5.)
    surface('White',(.84,.93,1.),.1,.24,4.)
    surface('Text',(.74,.91,1),.26,.28,1.55)
    surface('Gold', (1.,.276,.022),.16,.28,3.5)
    surface('Cyan',(.06,.94,.69),.2,.15,3.5)
    surface('Amber',(.96,.401,.05),.12,.3,.5)
    surface('Pavement',(.034,.047,.061),.4,.43,grain=7)


class Set:
    def __init__(self):
        self.pool=defaultdict(lambda:([],[]))
        self.curves={}
        self.font=None
        self.objects=[]
        for path in ['C:/Windows/Fonts/bahnschrift.ttf','C:/Windows/Fonts/arialbd.ttf']:
            if Path(path).is_file():
                self.font=bpy.data.fonts.load(path)
                break

    def add(self,key,b,verts,faces):
        v,f=self.pool[key,b]
        start=len(v)
        v.extend(tuple(float(a)*S for a in p) for p in verts)
        f.extend(tuple(i+start for i in face) for face in faces)

    def box(self,key,pos,size,b=0,rot=None):
        x,y,z=[d/2 for d in size]
        v=((-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z))
        p=Vector(pos)
        if rot:
            a=Euler(rot).to_matrix()
            verts=[p+a@Vector(i) for i in v]
        else:verts=[p+Vector(i) for i in v]
        self.add(key,b,verts,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])

    def beam(self,key,a,b,w,h=None):
        v=Vector(b)-Vector(a)
        self.box(key,(Vector(a)+Vector(b))/2,(w,h or w,v.length),0,v.to_track_quat('Z','Y').to_euler())

    def shaft(self,key,p,r,length,axis='Z',n=20,b=0):
        k={'X':0,'Y':1,'Z':2}[axis]
        v=[]
        for side in (-1,1):
            for i in range(n):
                a=math.tau*i/n
                q=list(p)
                q[k]+=side*length/2
                q[(k+1)%3]+=r*math.cos(a)
                q[(k+2)%3]+=r*math.sin(a)
                v.append(q)
        faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
        faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
        self.add(key,b,v,faces)

    def screw(self,p,size=4,axis='Y'):
        self.shaft('Zinc',p,size,size*.5,axis,12)
        q=list(p)
        q['XYZ'.index(axis)]+=(-1 if axis=='Y' else 1)*size*.25
        self.shaft('Obsidian',q,size*.46,size*.06,axis,6)

    def loom(self,key,points,r):
        if (key,r) not in self.curves:
            c=bpy.data.curves.new('Loom','CURVE')
            c.dimensions='3D'
            c.resolution_u=6
            c.bevel_depth=r*S
            c.bevel_resolution=2
            c.materials.append(M[key])
            place(c,key+' loom')
            self.curves[key,r]=c
        curve=self.curves[key,r]
        path=curve.splines.new('BEZIER')
        path.bezier_points.add(len(points)-1)
        for p,co in zip(path.bezier_points,points):
            p.co=Vector(co)*S
            p.handle_left_type='AUTO'
            p.handle_right_type='AUTO'

    def text(self,value,pos,size,key='Text',floor=False,align='CENTER'):
        c=bpy.data.curves.new(value,'FONT')
        if self.font:c.font=self.font
        c.body=value
        c.align_x=align
        c.align_y='CENTER'
        c.size=S*size
        c.extrude=S*.045
        c.resolution_u=5
        c.materials.append(M[key])
        o=place(c,value)
        o.rotation_euler[0]=0 if floor else PI/2
        o.location=Vector(pos)*S

    def finish(self):
        for (key,r),(verts,faces) in self.pool.items():
            block=mesh(key,verts,faces)
            block.materials.append(M[key])
            ob=place(block,key+' set')
            self.objects.append(ob)
            if r:bevel(ob,r)
        self.pool.clear()


def station(d,i):
    x=PITCH*i
    name=NAMES[i].upper()
    q=d.box
    # Raised instrument bed and recessed tracks.
    q('Gasket',(x,103,-478),(548,786,68),6)
    q('Shell',(x,104,-437),(540,776,46),5)
    q('Obsidian',(x,86,-411),(515,705,11),2)
    q('Cobalt',(x,73,-405),(354,662,10),2)
    q('Obsidian',(x,73,-399),(244,580,3),1)
    q('Zinc',(x,-281,-426),(544,6,9),1)
    q('Caution',(x,-285,-442),(521,2,3))
    q('Gasket',(x,-286,-463),(256,5,31),1)
    d.text('F  /  0'+str(i+1)+'    +    PRESS', (x,-290,-463),17)
    for k in range(-7,8):
        q('Cobalt',(x+14*k,55,-396),(11,517,4),.6)
    d.text('0'+str(i+1),(x,-237,-396),53,'Ceramic',True)
    for a in (-1,1):
        for w in (194,239):
            q('Rail',(x+w*a,79,-399),(16,640,21),1.3)
            q('Zinc',(x+w*a,79,-387),(6,640,4))
            for z in range(-221,391,61):
                d.screw((x+w*a,z,-384),3.3,'Z')
        q('Ice',(x+145*a,48,-398),(2,422,2))
        q('Gasket',(x+168*a,32,-398),(19,590,4))
        for j in range(36):
            q('Ceramic',(x+168*a,-240+j*15,-395),(13 if j%4==0 else 6,.8,1))
        # Tubular columns and collars are part of the display enclosure.
        q('Cobalt',(x+241*a,395,-86),(49,85,685),3)
        q('Rail',(x+242*a,346,-83),(25,17,658),2)
        d.shaft('Zinc',(x+210*a,284,-87),10,591,'Z',28)
        for z in (-366,-320,93,168):
            d.shaft('Obsidian',(x+210*a,284,z),20,31,'Z',24,1)
            d.shaft('Caution' if z==93 else 'Rail',(x+210*a,284,z+10),21,6,'Z',24)
            q('Shell',(x+225*a,319,z),(65,75,22),2)
        q('Gasket',(x+a*240,335,-90),(15,7,365),2)
        for k in range(7):
            q('Ice' if k!=6 else 'Gold',(x+a*240,330,34-41*k),(3,2,31))
        q('Rail',(x+a*205,149,180),(52,446,48),3)
        q('Obsidian',(x+a*205,0,171),(57,102,56),2)
        q('Milk',(x+a*205,-55,176),(51,12,48),2)
        for v in (-17,17):d.screw((x+a*205+v,-62,176),3.5)
        d.beam('Shell',(x+a*231,368,18),(x+a*207,155,164),24,35)
        for off in (-12,0,12):
            pts=[(x+a*(184+off),330,230),(x+a*(178+off),164,267+off*.25),
                 (x+a*(97+off),79,250),(x+a*(83+off),39,189)]
            d.loom('Wire' if off==-12 else 'Gasket',pts,4.5)
        q('Shell',(x+66*a,0,129),(39,97,57),2)
        q('Rail',(x+30*a,0,118),(36,82,36),2)
        q('Caution',(x+16*a,0,111),(13,76,18),1.2)
        d.screw((x+a*62,-50,122),5.)
        q('Cobalt',(x+127*a,409,-93),(112,32,475),4)
        q('Shell',(x+127*a,392,-91),(100,8,460),2)
        for z in (-260,-113,33):
            q('Obsidian',(x+127*a,387,z),(90,4,124),1)
            for j in range(9):
                q('Cobalt',(x+127*a,382,z-48+j*12),(82,8,8))
        q('Rail',(x+a*144,209,87),(21,295,12),1)
        q('White',(x+a*144,209,80),(10,257,2))
        for j in range(3):
            d.loom('Gasket',[(x+a*(202+8*j),378,-360),(x+a*(205+7*j),390,-139),
                             (x+a*(148+8*j),370,-70),(x+a*137,365,54+j*7)],3)
    # Rear panel deliberately leaves the whole 300 mm path clear.
    q('Obsidian',(x,443,-81),(456,30,654),3)
    q('Cobalt',(x,421,-105),(127,17,540),2)
    for a in (-1,1):
        q('Rail',(x+a*44,409,-111),(7,7,505),1)
        q('Ice',(x+a*44,404,-138),(1.2,1,360))
    for j in range(45):
        q('Rail',(x,408,-341+10*j),(22 if j%5==0 else 10,2,1))
    # Instrument header and machine identification.
    q('Obsidian',(x,0,174),(430,120,66),4)
    q('Milk',(x,-58,173),(343,24,71),4)
    q('Cobalt',(x,-71,173),(326,4,55),2)
    d.text('0'+str(i+1)+'    /    '+name,(x-8,-74,174),42)
    q('Cyan',(x+144,-74,173),(4,2,29))
    for a in (-1,1):
        for z in (149,197):d.screw((x+165*a,-70,z),2.9)
    q('Rail',(x,0,146),(296,106,19),1)
    q('White',(x,-39,134),(162,8,2))
    for j in range(15):q('Rail',(x-105+15*j,-2,213),(8,87,16),1)
    for a in (-1,1):
        for k in range(7):
            q('Caution',(x+a*(105+k*14),-278,-462),(6,20,15),0,(0,-.40,0))


def chamber(d):
    q=d.box
    random.seed(127)
    q('Pavement',(870,12,-562),(8500,9000,72),5)
    q('Obsidian',(-772,20,13),(60,5400,1780))
    for j in range(19):
        q('Shell',(-722,-1420+j*120,13),(51,95,1260),3)
        if j%4==0:q('Ice',(-694,-1420+j*120,-86),(3,9,362))
    q('Cobalt',(870,274,-514),(2760,1580,40),3)
    for i in range(4):station(d,i)
    for x in range(-1330,3200,375):
        q('Cobalt',(x,851,-130),(358,32,1720),5)
        q('Rail',(x-183,800,-130),(19,75,1500))
        for z in range(-410,560,240):
            q('Obsidian',(x,831,z),(328,30,203),3)
            q('Shell',(x,805,z),(298,28,171),4)
            q('Rail',(x,790,z+37),(215,9,2))
            for k in range(6):
                q('Cobalt',(x-80+32*k,784,z-16),(19,5,81))
        q('White',(x-151,795,232),(6,12,484))
    for x in (-525,-290,290,870,1450,2030,2265):
        q('Cobalt',(x,570,35),(49,54,1130),3)
        q('Shell',(x,500,2),(16,27,1034))
        for a in (-1,1):q('Rail',(x+20*a,530,-10),(9,11,910))
        for z in (-386,240,387):q('Zinc',(x,509,z),(72,64,26))
    for j in range(7):
        z=290+32*j
        d.shaft('Wire' if j==2 else 'Rail',(870,382,z),10,4000,'X',12)
        for x in range(-417,2350,245):d.shaft('Gasket',(x,382,z),14,14,'X',12)
    for y in (-450,-140,118,440,738):
        q('Obsidian',(870,y,520),(4380,60,85),4)
        q('Zinc',(870,y-20,473),(3940,12,12))
        for x in range(-550,2400,610):q('White',(x,y,468),(514,26,3))
    for x in (-566,2306):
        q('Cobalt',(x,185,84),(92,928,1180),6)
        for j in range(11):
            q('Shell',(x,-213+69*j,37),(102,47,818),3)
        for z in (-341,6,174,407):
            q('Ice',(x,-196,z),(104,94,5))
    # Partial protective rails at the near end of the tracking shot.
    for x in (1910,2060,2220):
        q('Cobalt',(x,-490,15),(24,33,1190),1.5)
        q('Zinc',(x-12,-498,15),(3,7,960))
        for z in (-386,68,318):q('Caution',(x,-492,z),(29,38,24),1)
    for z in (-432,332):
        q('Rail',(2090,-499,z),(490,43,26),2)
        q('Ice',(2090,-520,z),(476,3,4))
    for y in (-421,-458,-605):
        q('Obsidian',(870,y,-528),(3255,12,5))
        q('Rail',(870,y,-525),(3235,4,3))
    d.finish()


def lamp(pos,aim,w,h,watts,col):
    l=bpy.data.lights.new('Softbox','AREA')
    l.shape='RECTANGLE'
    l.energy=watts
    l.color=col
    l.size=w*S;l.size_y=h*S
    ob=place(l,'Softbox')
    ob.location=Vector(pos)*S
    ob.rotation_euler=(Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    return ob


def lighting():
    scene=bpy.context.scene
    world=scene.world=bpy.data.worlds.new('Gallery')
    world.use_nodes=True
    sky=world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value=(.17,.248,.35,1)
    sky.inputs[1].default_value=.19
    lamp((870,-390,421),(870,16,-140),2520,275,4100,(.82,.90,1))
    lamp((870,-660,-366),(870,12,-60),2140,88,1030,(.43,.67,1))
    for x in (0,580,1160,1740):
        lamp((x+166,-155,88),(x,0,-95),106,286,380,(1.,.75,.51))
        lamp((x-186,197,-16),(x,0,-120),83,370,520,(.48,.77,1))
        lamp((x-121,-209,-196),(x,-5,-144),45,310,170,(.79,.91,1.))
        lamp((x,177,-372),(x,95,-40),326,62,120,(.66,.79,1))
    lamp((-340,495,189),(660,600,-16),250,109,2100,(.95,.53,.28))
    lamp((2010,205,512),(1100,210,220),217,79,2200,(.9,.91,1))

def fixture():
    """Display the support behind the rear end. The near side is omitted for sight."""
    d=Set()
    d.shaft('Obsidian',(-4.45,0,0),11,8.8,'X',48,.45)
    d.shaft('Rail',(-1.85,0,0),10.95,3.5,'X',48,.18)
    d.shaft('Zinc',(-.6,0,0),9.0,.8,'X',40,.1)
    d.shaft('Caution',(-.3,0,0),7.45,.42,'X',40,.08)
    for a in (45,135,225,315):
        j=math.radians(a)
        d.shaft('Gasket',(0,9.9*math.cos(j),9.9*math.sin(j)),.47,.2,'X',10)
    d.box('Shell',(-5.7,11.7,0),(8.4,18,14.4),1.45)
    d.shaft('Zinc',(-5.7,106,0),4.35,176,'Y',28,.14)
    d.shaft('Shell',(-5.7,24,0),6.55,12,'Y',24,.28)
    d.shaft('Obsidian',(-5.7,28,0),6.7,1.7,'Y',24)
    d.shaft('Caution',(-5.7,31,0),5.2,2.9,'Y',24)
    for j in (66,68,70,72,76,83):
        d.shaft('Gasket',(-5.7,j,0),4.48,.6,'Y',24)
    d.shaft('Rail',(-5.7,273,0),7.25,192,'Y',24,.21)
    d.shaft('Cobalt',(-5.7,183,0),9.1,19,'Y',28,.4)
    d.shaft('Zinc',(-5.7,190,0),9.25,3,'Y',28)
    for j in range(12):
        d.shaft('Gasket',(-5.7,329+j*3.5,0),10.3,2.1,'Y',24,.4)
    d.box('Cobalt',(-5.7,389,0),(33,44,38),2)
    d.shaft('Zinc',(-5.7,367,0),10.5,5,'Y',28)
    d.finish()
    parent=place(None,'Output boundary   /   far half only')
    for obj in d.objects:obj.parent=parent
    return parent
