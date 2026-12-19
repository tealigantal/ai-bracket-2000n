"""Blender 4.5 background runner. Display only. No material or contact solves."""
import argparse
from hashlib import sha256
import math
from pathlib import Path
import shutil
import subprocess
import sys
import time

import bpy
from mathutils import Vector, Quaternion
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tracking import camera, stroke, NAMES, FPS, PITCH, COUNT
from studio import S, M, mesh, place, bevel, materials, Set, chamber, lighting, fixture

CACHE=HERE.parent/'work'/'cinema'


def point(v):
    return Vector(v)*S


def attach(scene):
    lens=bpy.data.cameras.new('Tracking camera')
    lens.sensor_width=36
    lens.sensor_fit='HORIZONTAL'
    lens.clip_start=.009
    lens.clip_end=280
    lens.dof.use_dof=True
    lens.dof.aperture_blades=9
    cam=place(lens,'Tracking camera')
    cam.rotation_mode='QUATERNION'
    scene.camera=cam
    return cam


def shutter_path(camera_object,scene):
    """Cycles samples continuous camera motion during exposure, never fake debris."""
    scene.frame_start=0
    scene.frame_end=COUNT-1
    scene.render.use_motion_blur=True
    scene.render.motion_blur_shutter=.46
    for k in range(-1,COUNT+1):
        set_camera(camera_object,k/FPS)
        for key in ('location','rotation_quaternion'):
            camera_object.keyframe_insert(data_path=key,frame=k)


def set_camera(cam,t):
    position,aim,lens,bank,fstop=camera(t)
    d=point(aim)-point(position)
    cam.location=point(position)
    cam.rotation_quaternion=d.to_track_quat('-Z','Y') @ Quaternion((0,0,1),math.radians(bank))
    cam.data.lens=lens
    cam.data.dof.focus_distance=d.length
    cam.data.dof.aperture_fstop=fstop


def paint():
    """Bind printed registration marks in the undeformed material coordinates."""
    for names,path in [(('Output end',),'end.png'),(('Pedal','Patch'),'pad.png'),
                       (('Arm satin steel',),'arm.png')]:
        source=bpy.data.images.load(str(CACHE/path))
        source.colorspace_settings.name='Non-Color'
        for key in names:
            m=M[key]
            nodes=m.node_tree.nodes
            join=m.node_tree.links.new
            target=nodes.get('Principled BSDF').inputs['Base Color']
            texture=nodes.new('ShaderNodeTexImage')
            texture.image=source
            texture.extension='EXTEND'
            texture.interpolation='Linear'
            previous=None
            for end,col in [(1.,(.004,.012,.016,1)),(0.,(.98,.96,.82,1))]:
                w=nodes.new('ShaderNodeMapRange')
                w.inputs['From Min'].default_value=128/255
                w.inputs['From Max'].default_value=end
                w.clamp=True
                join(texture.outputs['Color'],w.inputs[0])
                mix=nodes.new('ShaderNodeMixRGB')
                join(w.outputs[0],mix.inputs[0])
                if previous is not None:join(previous,mix.inputs[1])
                else:mix.inputs[1].default_value=target.default_value[:]
                mix.inputs[2].default_value=col
                previous=mix.outputs[0]
            join(previous,target)
            if key=='Output end':
                uv=nodes.new('ShaderNodeTexCoord')
                shift=nodes.new('ShaderNodeVectorMath')
                shift.operation='SUBTRACT'
                shift.inputs[1].default_value=(.5,.5,0)
                join(uv.outputs['UV'],shift.inputs[0])
                radius=nodes.new('ShaderNodeVectorMath')
                radius.operation='LENGTH'
                join(shift.outputs[0],radius.inputs[0])
                phase=nodes.new('ShaderNodeMath')
                phase.operation='MULTIPLY'
                phase.inputs[1].default_value=610.
                join(radius.outputs['Value'],phase.inputs[0])
                w=nodes.new('ShaderNodeMath')
                w.operation='SINE'
                join(phase.outputs[0],w.inputs[0])
                value=nodes.new('ShaderNodeMapRange')
                value.inputs['From Min'].default_value=-1.
                value.inputs['To Min'].default_value=.214
                value.inputs['To Max'].default_value=.293
                join(w.outputs[0],value.inputs[0])
                join(value.outputs[0],nodes.get('Principled BSDF').inputs['Roughness'])


def coordinates(mesh,points,mat,mid):
    uv=mesh.uv_layers.new(name='Specimen ink')
    layer=np.zeros((len(mat),4,2),np.float32)
    use=(mat==0)&(abs(mid[:,1])>5.999)
    layer[use,:,0]=.5+points[use,:,2]/60
    layer[use,:,1]=1.-points[use,:,0]/300
    use=((mat==1)|(mat==6))&(mid[:,2]<-29.99)
    layer[use,:,0]=.5-points[use,:,1]/112
    layer[use,:,1]=.5-(points[use,:,0]-300)/64
    use=mat==7
    layer[use,:,0]=.5+points[use,:,2]/16
    layer[use,:,1]=.5-(points[use,:,0]-75)/16
    uv.data.foreach_set('uv',layer.ravel())


class Rig:
    def __init__(self,i):
        key=NAMES[i]
        with np.load(CACHE/(key+'.npz'),allow_pickle=False) as src:
            assert src['name'].item()==key
            self.f=src['faces']
            self.times=src['frames']
            self.dead=src['dead']
            self.parts=src['part']
            self.orig=src['position'][0]
            self.c=src['position'][:,:,[1,2,0]].copy()
        self.c*=np.array([-S,S,-S],np.float32)
        self.obj=place(bpy.data.meshes.new(key),key)
        self.obj.location=(PITCH*i*S,0.,0.)
        self.follow=fixture()
        self.end=int(np.argmin(np.linalg.norm(self.orig-[75.,15.,0.],axis=1)))
        assert np.allclose(self.orig[self.end],[75,15,0])
        self.last=-1
        self.version=None
        bevel(self.obj,.22,3,39)
        self.palette=['Arm satin steel','Pedal','Cheeks','Cheeks','Hinge','Output',
                      'Patch','Output end','Fracture surface']

    def update(self,h):
        if h==self.last:return
        self.last=h
        loc=np.interp(h,self.times[:,1],np.arange(len(self.times)))
        j=min(int(loc),len(self.times)-2)
        t=loc-j
        coord=np.ascontiguousarray(self.c[j]*(1-t)+self.c[j+1]*t,dtype=np.float32)
        self.follow.location=self.obj.location+Vector(coord[self.end])
        step=self.times[j,0]*(1-t)+self.times[j+1,0]*t
        gone=(self.dead>0)&(self.dead<=step)
        version=int(gone.sum())
        if version==self.version:
            m=self.obj.data
            m.vertices.foreach_set('co',coord.ravel())
            m.update()
            return
        self.version=version
        a,b=self.f[:,4],self.f[:,5]
        exposed=(~gone[a])&((b<0)|gone[b])
        f=self.f[exposed]
        mid=self.orig[f[:,:4]].mean(axis=1)
        material=self.parts[f[:,4]].astype(np.int32)
        # The pressure footprint and pin use identification colours only.
        material[(material==1)&(mid[:,2]<-29.99)&(abs(mid[:,0]-300)<10)&(abs(mid[:,1])<15)]=6
        material[(material==5)&(abs(mid[:,1])>14.99)]=7
        material[f[:,5]>=0]=8
        new=mesh(self.obj.name+' surface',coord.tolist(),f[:,:4].tolist())
        for name in self.palette:new.materials.append(M[name])
        new.polygons.foreach_set('material_index',material)
        coordinates(new,self.orig[f[:,:4]],material,mid)
        base=new.attributes.new(name='reference',type='FLOAT_VECTOR',domain='POINT')
        base.data.foreach_set('vector',np.ascontiguousarray(self.c[0]).ravel())
        old=self.obj.data
        self.obj.data=new
        bpy.data.meshes.remove(old)


def scene_setup(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=a.samples
    sc.cycles.use_adaptive_sampling=False
    sc.cycles.use_denoising=not a.raw
    sc.cycles.denoiser='OPENIMAGEDENOISE'
    sc.cycles.denoising_use_gpu=False
    sc.cycles.denoising_prefilter='FAST'
    sc.cycles.max_bounces=4
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=2
    sc.cycles.transparent_max_bounces=1
    sc.cycles.caustics_reflective=False
    sc.cycles.caustics_refractive=False
    sc.cycles.sample_clamp_indirect=3.5
    sc.cycles.seed=735
    if a.device!='CPU':
        prefs=bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type=a.device
        prefs.refresh_devices()
        found=False
        for dev in prefs.devices:
            dev.use=dev.type==a.device
            if dev.use:
                found=True
                print('Using',dev.name,dev.type,flush=True)
        if not found:raise RuntimeError('Requested GPU unavailable')
        sc.cycles.device='GPU'
        if a.device=='OPTIX':
            sc.cycles.denoiser='OPTIX'
            sc.cycles.denoising_use_gpu=True
    else:sc.cycles.device='CPU'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-1.93
    sc.render.resolution_percentage=100
    sc.render.resolution_x=a.width
    sc.render.resolution_y=a.width*9//16
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.image_settings.color_depth='8'
    sc.render.image_settings.compression=15
    sc.render.use_file_extension=True
    sc.render.use_persistent_data=True
    sc.render.fps=FPS
    materials()
    paint()
    chamber(Set())
    lighting()
    cam=attach(sc)
    shutter_path(cam,sc)
    rigs=[Rig(i) for i in range(4)]
    return sc,cam,rigs


def cool(first=False):
    name=shutil.which('nvidia-smi')
    if not name:return 0.
    while True:
        try:
            result=subprocess.check_output([name,'--query-gpu=temperature.gpu,memory.free','-i','0',
                                             '--format=csv,noheader,nounits'],text=True,timeout=8)
            degrees,free=map(float,result.strip().split(','))
        except (ValueError,subprocess.SubprocessError,OSError):return 0.
        if degrees<82.5 and free>=(3550. if first else 550.):return degrees
        print('Waiting for GPU',degrees,'C,',free,'MiB free',flush=True)
        time.sleep(15.)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--width',type=int,default=768)
    ap.add_argument('--samples',type=int,default=3)
    ap.add_argument('--device',choices=['CPU','OPTIX','CUDA'],default='CPU')
    ap.add_argument('--frames',nargs='+',type=int)
    ap.add_argument('--start',type=int,default=0)
    ap.add_argument('--stop',type=int,default=COUNT)
    ap.add_argument('--duty',type=float,default=.72)
    ap.add_argument('--raw',action='store_true')
    ap.add_argument('--folder',default='preview')
    a=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    assert a.width%16==0 and 0<a.duty<=1 and 0<=a.start<a.stop<=COUNT
    directory=CACHE/a.folder
    directory.mkdir(exist_ok=True,parents=True)
    ident=sha256(str((a.width,a.samples,a.device,a.raw,bpy.app.version)).encode())
    for f in ['tracking.py','studio.py','render.py','cinema.py','markings.py']:
        ident.update((HERE/f).read_bytes().replace(b'\r\n',b'\n'))
    for path in ('pad.png','end.png','arm.png'):
        ident.update((CACHE/path).read_bytes())
    for name in NAMES:
        with np.load(CACHE/(name+'.npz')) as z:
            for key in sorted(z):ident.update(z[key].tobytes())
    tag=directory/'signature.txt'
    if tag.is_file() and tag.read_text().strip()!=ident.hexdigest():
        raise ValueError('Use a fresh output directory for a changed camera, display or data source')
    tag.write_text(ident.hexdigest()+'\n',encoding='ascii')
    sc,cam,rigs=scene_setup(a)
    duty=a.duty
    first=True
    for i in a.frames if a.frames else range(a.start,a.stop):
        assert 0<=i<COUNT
        name=directory/f'{i:04}.png'
        if name.exists():continue
        if a.device!='CPU':
            heat=cool(first)
            first=False
            if heat>=80:duty=max(min(a.duty,.21),duty-.12)
            elif heat and heat<78:duty=min(a.duty,duty+.07)
            elif not heat:duty=min(a.duty,.4)
        start=time.monotonic()
        t=i/FPS
        h=stroke(t)
        sc.frame_set(i)
        set_camera(cam,t)
        for rig in rigs:rig.update(h)
        temp=name.with_suffix('.work.png')
        sc.render.filepath=str(temp)
        bpy.ops.render.render(write_still=True)
        temp.replace(name)
        elapsed=time.monotonic()-start
        print('FRAME',i,round(t,3),'s',round(h,3),'mm',round(elapsed,2),'s/frame',flush=True)
        if a.device!='CPU':
            time.sleep(elapsed*(1/duty-1.))


if __name__=='__main__':main()
