"""Two separate instrument movements driven by the measured resistance and pushrod reaction."""
import argparse
from hashlib import sha256
import math
from pathlib import Path
import sys

import numpy as np
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent),str(HERE)]
from fracture import transfer_path as path
from force_dial import dial
from studio import Set,S,surface,lamp
import render


def pushrod(index):
    cx=path.PITCH*index+136.
    cy,z=-86.,47.
    def pt(a,b,c):return cx+a,cy+b,z+c
    case=Set()
    # Fixed hardware sits outside the moving load path. The gauge is a
    # display of the output support reaction. It exerts no force.
    case.box('Shell',pt(0,52,74),(55,36,56),3)
    case.box('Rail',pt(0,37,60),(31,38,64),3)
    case.shaft('Zinc',pt(0,18,68),10,42,'Z',32,.7)
    case.shaft('Gasket',pt(0,18,80),11,6,'Z',32,.3)
    case.loom('Wire',[pt(39,14,54),pt(48,47,82),pt(7,93,91),pt(-11,121,80)],3.5)
    for key,y,r,d in [('Obsidian',26,70,33),('Zinc',11,72,7),('Cobalt',4,72,13),('Rail',-1,71,4),
                      ('Gasket',-4,69,2),('Zinc',-4.4,65,2),('Output enamel',-5.7,63,1.3)]:
        case.shaft(key,pt(0,y,0),r,d,'Y',144,.18)
    for i in range(8):
        a=math.tau*(i+.5)/8
        case.screw(pt(66.8*math.cos(a),-5.8,66.8*math.sin(a)),1.23,'Y')
    for i in range(81):
        force=i-10
        a=path.angle(force*1000.)
        c,s=math.cos(a),-math.sin(a)
        h,w=(8.9,1.04) if i%10==0 else ((6.8,.71) if i%5==0 else (3.2,.51))
        r=59.5-h/2
        tone='Amber' if force<0 else ('Cyan' if i%10==0 else 'Text')
        case.box(tone,pt(r*c,-6.61,r*s),(h,.33,w),.06,(0,a,0))
        if i%10==0:
            case.text(str(force),pt(44*c,-6.9,44*s),9.6,'Text' if force>=0 else 'Amber')
    case.text('OUTPUT',pt(0,-7.15,24),8.6,'Cyan')
    case.text('kN',pt(0,-7.15,14.7),7.8,'Text')
    case.box('Cobalt',pt(0,-6.76,-26),(42,.44,11),.24)
    case.text('R   /   0'+str(index+1),pt(0,-7.13,-26),7.9,'Ice')
    case.text('P U S H R O D',pt(0,-7.15,-39),4.9,'Ceramic')
    case.shaft('Zinc',pt(0,-7,0),7.9,1.1,'Y',48,.22)
    case.shaft('Rail',pt(0,-11,0),6.1,7,'Y',48,.3)
    case.shaft('Cobalt',pt(0,-14.7,0),4.8,1,'Y',48,.24)
    case.shaft('Cyan',pt(0,-15.26,0),1.8,.34,'Y',32,.07)
    case.finish()
    pointer=Set()
    rim=[(-16,-2.3),(-7,-2.8),(8,-1.5),(56,-.5),(60,0),(56,.5),(8,1.5),(-7,2.8),(-16,2.3)]
    n=len(rim)
    v=[(x,y,w) for y in (-.45,.45) for x,w in rim]
    sides=[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]
    sides.extend((i,n+i,n+(i+1)%n,(i+1)%n) for i in range(n))
    pointer.add('Zinc',.1,v,sides)
    pointer.box('Cyan',(24,-.52,0),(62,.15,.8),.05)
    pointer.shaft('Gasket',(-12,0,0),3.1,1.65,'Y',20,.15)
    pointer.finish()
    for item in pointer.objects:item.location=Vector(pt(0,-10.5,0))*S
    def display(force):
        for item in pointer.objects:item.rotation_euler[1]=path.angle(force)
    display(0.)
    return display


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--output',default='master')
    opt,args=cli.parse_known_args(sys.argv[sys.argv.index('--')+1:])
    if not opt.output.isalnum() or any(v.startswith('--folder') for v in args):raise ValueError('Use --output')
    render.CACHE=render.CACHE/'transfer'
    root=render.CACHE/opt.output
    root.mkdir(parents=True,exist_ok=True)
    stamp=root/'path.txt'
    code=sha256()
    for k in ('transfer_render.py','transfer_path.py','force_dial.py'):
        code.update((HERE/k).read_bytes().replace(b'\r\n',b'\n'))
    if stamp.exists() and stamp.read_text().strip()!=code.hexdigest():
        raise ValueError('New camera or dial, use another output directory')
    stamp.write_text(code.hexdigest()+'\n',encoding='ascii')
    path.check()
    base_lights=render.lighting
    def instrument_light():
        base_lights()
        surface('Output enamel',(.004,.015,.022),.08,.57)
        x=path.PITCH*path.BAY
        lamp((x+155,-67,-57),(x,0,-74),41,102,125,(1.,.87,.68))
        lamp((x+68,123,-92),(x,2,-80),24,125,45,(.54,.86,1.))
    render.lighting=instrument_light
    class Instrumented(render.Rig):
        def __init__(self,i):
            super().__init__(i)
            with np.load(render.CACHE/(path.NAMES[i]+'.npz'),allow_pickle=False) as f:
                self.curves=[np.r_[0.,f[k]] for k in ('foot','fork')]
            self.time=np.arange(len(self.curves[0]))/10.
            self.press=dial(i)
            self.rod=pushrod(i)
        def update(self,h):
            super().update(h)
            self.press(float(np.interp(h,self.time,self.curves[0])))
            self.rod(float(np.interp(h,self.time,self.curves[1])))
    render.Rig=Instrumented
    render.COUNT=path.COUNT
    render.camera=path.camera
    render.stroke=path.stroke
    sys.argv=['blender','--','--folder',str(root)]+args
    render.main()


if __name__=='__main__':main()
