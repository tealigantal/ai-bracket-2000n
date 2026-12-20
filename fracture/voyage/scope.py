"""Render the actual 3D boundary in millimetres into a camera, entirely on CPU."""
import ctypes as ct
from hashlib import sha256
import os
from pathlib import Path
import platform
import subprocess

import numpy as np

OUT=Path('work/cinema/voyage')
SOURCE=Path(__file__).with_suffix('.cpp')


def build():
    OUT.mkdir(exist_ok=True,parents=True)
    windows=platform.system()=='Windows'
    module=(OUT/('scope-'+sha256(SOURCE.read_bytes()).hexdigest()[:16]+('.dll' if windows else '.so'))).resolve()
    if module.is_file():return module
    if windows:
        vs=Path(os.environ['ProgramFiles(x86)'])/'Microsoft Visual Studio'
        locate=vs/'Installer/vswhere.exe'
        install=subprocess.check_output([locate,'-latest','-products','*','-requires',
            'Microsoft.VisualStudio.Component.VC.Tools.x86.x64','-property','installationPath']).decode().strip()
        setup=Path(install)/'VC/Auxiliary/Build/vcvars64.bat'
        assert install and setup.is_file()
        line=f'call "{setup}" >nul && cl /nologo /EHsc /LD /MD /std:c++17 /O2 /fp:fast /openmp /utf-8 "{SOURCE.resolve()}" /link /OUT:"{module}"'
        subprocess.run(line,shell=True,check=True,cwd=OUT)
    else:
        subprocess.run(['c++','-std=c++17','-shared','-fPIC','-O3','-ffast-math','-fopenmp',
                        str(SOURCE.resolve()),'-o',str(module)],check=True,cwd=OUT)
    return module


def camera(eye,target,lens,roll,width):
    eye=np.asarray(eye,dtype=float)
    v=np.asarray(target)-eye
    focus=np.linalg.norm(v)
    assert focus>.12 and 5<lens<140
    v/=focus
    r=np.cross(v,[0,0,1.])
    assert np.linalg.norm(r)>.08
    r/=np.linalg.norm(r)
    u=np.cross(r,v)
    c,s=np.cos(np.deg2rad(roll)),np.sin(np.deg2rad(roll))
    result=np.r_[eye,c*r+s*u,c*u-s*r,v,lens*width/36.].astype(np.float32)
    return result,float(focus)


class Raster:
    def __init__(self,width=960,threads=4):
        assert width%16==0 and 0<threads<=32
        self.threads=threads
        self.size=width,width*9//16
        self.dll=ct.CDLL(str(build()))
        f=self.dll.scope
        p=ct.c_void_p
        i=ct.c_int
        f.argtypes=[i,i,i,p,p,i,p,i,p,p]
        f.restype=i
        self.paint=f

    def __call__(self,view,verts,faces,jitter=(0.,0.)):
        w,h=self.size
        a,b=np.ascontiguousarray(verts,'f4'),np.ascontiguousarray(faces,'i4')
        assert a.shape==(len(a),6) and b.shape==(len(b),5)
        m,d=camera(*view,w)
        m=np.r_[m,jitter].astype("f4")
        rgb=np.empty((h,w,3),'u1')
        z=np.empty((h,w),'f4')
        n=self.paint(w,h,self.threads,m.ctypes.data,a.ctypes.data,len(a),b.ctypes.data,len(b),
                     rgb.ctypes.data,z.ctypes.data)
        if n<0:raise RuntimeError('invalid camera or scene',n)
        return rgb,z,d,n

    def shutter(self,rgb,z,views):
        w,h=self.size
        p=ct.c_void_p
        f=self.dll.expose
        f.argtypes=[ct.c_int]*3+[p]*6
        f.restype=None
        assert len(views)==3 and z.shape==(h,w) and rgb.shape==(h,w,3)
        assert z.dtype=='f4' and rgb.dtype=='u1' and z.flags.c_contiguous and rgb.flags.c_contiguous
        keys=[np.r_[camera(*view,w)[0],0.,0.].astype('f4') for view in views]
        out=np.empty_like(rgb)
        f(w,h,self.threads,*(r.ctypes.data for r in keys),rgb.ctypes.data,z.ctypes.data,out.ctypes.data)
        return out
