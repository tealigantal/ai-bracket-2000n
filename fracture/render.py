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
from studio import S, M, mesh, place, bevel, materials, Set, chamber, lighting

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


def set_camera(cam,t):
    position,aim,lens,bank,fstop=camera(t)
    d=point(aim)-point(position)
    cam.location=point(position)
    cam.rotation_quaternion=d.to_track_quat('-Z','Y') @ Quaternion((0,0,1),math.radians(bank))
    cam.data.lens=lens
    cam.data.dof.focus_distance=d.length
    cam.data.dof.aperture_fstop=fstop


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
    sc.view_settings.exposure=-2.15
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
    chamber(Set())
    lighting()
    cam=attach(sc)
    rigs=[Rig(i) for i in range(4)]
    return sc,cam,rigs


def cool():
    name=shutil.which('nvidia-smi')
    if not name:return 0.
    while True:
        try:
            result=subprocess.check_output([name,'--query-gpu=temperature.gpu','-i','0',
                                             '--format=csv,noheader,nounits'],text=True,timeout=8)
            degrees=float(result.strip())
        except (ValueError,subprocess.SubprocessError,OSError):return 0.
        if degrees<84:return degrees
        print('Cooling',degrees,flush=True)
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
    for f in ['tracking.py','studio.py','render.py','cinema.py']:
        ident.update((HERE/f).read_bytes().replace(b'\r\n',b'\n'))
    for name in NAMES:
        with np.load(CACHE/(name+'.npz')) as z:
            for key in sorted(z):ident.update(z[key].tobytes())
    tag=directory/'signature.txt'
    if tag.is_file() and tag.read_text().strip()!=ident.hexdigest():
        raise ValueError('Use a fresh output directory for a changed camera, display or data source')
    tag.write_text(ident.hexdigest()+'\n',encoding='ascii')
    sc,cam,rigs=scene_setup(a)
    duty=a.duty
    for i in a.frames if a.frames else range(a.start,a.stop):
        assert 0<=i<COUNT
        name=directory/f'{i:04}.png'
        if name.exists():continue
        if a.device!='CPU':
            heat=cool()
            if heat>=81:duty=max(min(a.duty,.21),duty-.12)
            elif heat and heat<78:duty=min(a.duty,duty+.07)
            elif not heat:duty=min(a.duty,.4)
        start=time.monotonic()
        t=i/FPS
        h=stroke(t)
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
