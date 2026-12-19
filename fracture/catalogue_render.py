"""Orthographic stills of the four intact virtual assemblies, sourced from guarded G2."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import math
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE.parent/'work/cinema/study'
NAMES=('doubao','qwen','deepseek','kimi')
FACING=(633.,-761.,-264.)
TARGET=(0.,0.,-114.)
SPAN=483.


def signature():
    h=sha256()
    for file in ('catalogue_render.py','studio.py','render.py','markings.py'):
        h.update((HERE/file).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


def main():
    sys.path[:0]=[str(HERE)]
    import bpy
    from mathutils import Vector,Quaternion
    import render
    from studio import S,place,lamp,surface,materials
    parser=argparse.ArgumentParser()
    parser.add_argument('--size',type=int,default=1920)
    parser.add_argument('--samples',type=int,default=26)
    parser.add_argument('--trial',action='store_true')
    flags=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not flags.trial:assert flags.size==1920 and flags.samples==26
    dest=OUT/('proof' if flags.trial else 'stills')
    dest.mkdir(parents=True,exist_ok=True)
    render.CACHE=HERE.parent/'work/cinema/guarded'
    assert tuple(render.NAMES)==NAMES
    render.fixture=lambda:place(None,'No test stand')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=flags.samples
    sc.cycles.use_denoising=True
    sc.cycles.denoiser='OPENIMAGEDENOISE'
    sc.cycles.denoising_use_gpu=False
    sc.cycles.use_adaptive_sampling=False
    sc.cycles.seed=830
    sc.cycles.max_bounces=4
    sc.cycles.caustics_refractive=False
    sc.cycles.caustics_reflective=False
    sc.cycles.sample_clamp_indirect=3.
    sc.render.resolution_percentage=100
    sc.render.resolution_x=flags.size
    sc.render.resolution_y=flags.size
    sc.render.film_transparent=True
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGBA'
    sc.render.image_settings.color_depth='8'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-1.49
    cam=render.attach(sc)
    cam.data.type='ORTHO'
    cam.data.ortho_scale=SPAN*S
    cam.data.dof.use_dof=False
    cam.location=Vector(FACING)*S
    d=Vector(TARGET)-Vector(FACING)
    cam.rotation_quaternion=d.to_track_quat('-Z','Y')@Quaternion((0,0,1),math.radians(-17))
    world=sc.world=bpy.data.worlds.new('Bench')
    world.use_nodes=True
    sky=world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value=(.31,.385,.48,1.)
    sky.inputs[1].default_value=.53
    materials()
    render.paint()
    surface('S pin',(.33,.45,.54),.76,.26)
    surface('Q pin',(.04,.52,.50),.68,.26)
    lamp((300,-248,91),(0,0,-74),366,143,1240,(.94,.97,1.))
    lamp((-209,235,32),(0,4,-119),115,427,790,(.47,.76,1.))
    lamp((152,218,-327),(0,3,-88),73,511,550,(.86,.91,.98))
    lamp((-106,-273,-269),(0,3,-232),124,300,338,(1.,.81,.61))
    lamp((-49,57,250),(0,3,22),416,206,490,(.94,.96,1.))
    sha={}
    for j,name in enumerate(NAMES):
        cfg=json.loads((HERE.parent/'results'/name/'design.json').read_text(encoding='utf8'))['design']
        obj=render.Rig(j)
        # No frame after t=0 enters this illustration. Centre each object in the same camera.
        obj.obj.location=(0.,0.,0.)
        obj.palette[4]=cfg['pivot'][0]+' pin'
        obj.palette[5]=obj.palette[7]=cfg['output'][0]+' pin'
        obj.update(0.)
        assert obj.version==0
        p=dest/(name+'.png')
        sc.render.filepath=str(p)
        bpy.ops.render.render(write_still=True)
        sha[name]=sha256(p.read_bytes()).hexdigest()
        obj.obj.hide_render=True
    d=dict(script=signature(),image=sha,renderer=list(bpy.app.version),span_mm=SPAN,
           projection='orthographic',pixels=flags.size,spp=flags.samples,pose='initial')
    (dest/'proof.json').write_text(json.dumps(d,indent=2)+'\n',encoding='utf8',newline='\n')


if __name__=='__main__':main()
