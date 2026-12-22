"""Driven assembly, instrumentation and chunked integration."""
from dataclasses import dataclass,asdict
from time import perf_counter
from pathlib import Path
import json
import math

import numpy as np

from mesh import Assembly
from bench import entry
from .model import (PARTS, I, F, Solid, parts, pack, nodal_mass, interfaces,
                    adjacency, device, sliding_geometry)


@dataclass(frozen=True)
class Config:
    name: str='doubao'
    grid: int=1
    offset: int=0
    case: str='base'
    speed: float=2.0
    ramp: float=12.
    visc: float=.05
    cfl: float=.60
    local: float=.05
    kn: float=100000.
    kt: float=200000.
    drive: float=10000.
    sliding: int=1


class Press:
    def __init__(self,g,cfg):
        self.cfg=cfg
        self.g=g
        m=self.mesh=Assembly(entry(cfg.name),cfg.grid)
        self.part,mat=parts(m)
        links=interfaces(m,cfg.kn,cfg.kt)
        axis=None
        if cfg.sliding:
            links,axis,nr=sliding_geometry(m,links)
        self.links=links
        self.axis=axis
        n=len(m.xyz)
        active=0 if axis is None else len(axis)
        b=self.b=Solid(g,m.xyz,m.cells,mat,cfg.case,len(links),2*active)
        assert np.allclose(b.vol,m.vol)
        self.mass=nodal_mass(m,mat)
        star,edges=adjacency(n,m.cells,links,axis)
        span=g.array(star)
        row=g.array(edges)
        l=g.array(pack(*[links[:,i].astype(I) for i in range(4)],*links[:,4:].T))
        fix=np.zeros(n,I)
        fix[np.array(m.bounds['left']+m.bounds['right'])-1]=1
        fix[np.array(m.bounds['fork'])-1]=2
        self.bound=fix
        w=np.zeros(n,F)
        for i,a in m.weights(cfg.offset).items():
            w[i-1]=a
        self.patch=np.where(w>0)[0]
        self.w=w
        assert len(self.patch)<=256 and abs(w.sum()-1)<1e-6
        patch=g.array(pack(self.patch,w[self.patch]))
        mass=g.array(self.mass.astype(F))
        self.watch=g.array(np.zeros((len(links),4),F))
        self.account=g.array(np.zeros((n,2),np.float64))
        self.dt=dt=float(F(cfg.cfl*b.hmin/6040.))
        self.chunk=64
        self.batches=min(128,max(1,int(.48/(dt*cfg.speed*self.chunk))))
        self.steps=self.chunk*self.batches
        self.record=g.array(np.zeros((self.steps,6),F))
        self.patchface=np.asarray([np.asarray(face)-1 for face in m.face
                                   if np.all(w[np.asarray(face)-1]>0)],I)
        self.scalar=[]
        self.work=0.
        self.elapsed=0
        self.count=0
        self.onset=self.cut=0
        self.stop=None
        self.time=perf_counter()
        kernels=[b.kernel(dt,cfg.local)]
        self.bad=g.array(np.zeros(1,I))
        if active:
            pick=g.array(np.zeros((active,2),I))
            pair=g.array(np.zeros((active,2,3),F))
            self.axial=g.array(np.zeros(active,F))
            kernels.extend([
                g.kernel('slide',active,[active,nr,b.ne*8,len(links),l,g.array(axis),
                                         b.ref,b.u,span,row,b.event,b.force,self.watch,
                                         pick,pair,self.axial,self.bad,b.it]),
                g.kernel('regroup',active,[active,nr,b.ne*8,pick,pair,b.force])])
        kernels+=[
            g.kernel('contact',len(links)-active,[len(links),b.ne*8,l,b.ref,b.u,span,row,b.event,
                                                  b.force,self.watch,active]),
            g.kernel('actuator',256,[b.it,len(self.patch),patch,b.u,
                                     dt,float(cfg.speed),float(cfg.ramp),float(cfg.drive),
                                     self.record,self.steps],threads=256),
            g.kernel('advance',n,[n,b.it,span,row,b.force,mass,g.array(fix),g.array(w),
                                  b.u,b.v,g.array(np.zeros((n,3),F)),dt,float(cfg.visc),
                                  self.record,self.steps,g.array(np.zeros((n,3),F)),self.account])]
        self.kernels=kernels
        self.batch=g.batch(kernels,self.chunk)
        self.rows=[]
        self.last=0.

    def advance(self):
        for _ in range(self.batches):
            self.batch()
        self.g.sync()
        buf=self.record.read().astype(float)
        event=self.b.event.read()
        if self.bad.read()[0]:
            self.stop='contact_search'
            return False
        if event[:,3].any() or not np.isfinite(buf).all():
            self.stop='numerical_limit'
            bad=np.where(event[:,3]!=0)[0]
            if len(bad):
                i=bad[np.argmin(event[bad,3])]
                self.problem=(int(i),int(event[i,3]),PARTS[self.part[i]])
            return False
        if not np.array_equal(buf[:,0],np.arange(self.count,self.count+self.steps)):
            raise RuntimeError('device step counter mismatch')
        u=self.b.u.read()
        v=self.b.v.read().astype(float)
        energy=self.account.read()
        ke=.5*(self.mass[:,None]*v*v).sum()
        iw,loss=energy.sum(axis=0)
        if not np.isfinite(iw+ke+loss+u.sum()):
            self.stop='numerical_limit'
            return False
        self.count+=self.steps
        self.disp=float(np.dot(u[:,2],self.w))
        self.last=float(buf[-1,3])
        self.work+=np.sum(buf[:,2]*buf[:,3])*self.dt
        stored=.5*buf[-1,2]**2/self.cfg.drive
        ratio=self.b.ratio.read()
        watch=self.watch.read()
        self.latest=(u,event)
        if (watch[:,2]<0).any() or not np.isfinite(watch).all():
            self.stop='contact_search'
        self.time_ms=self.dt*self.count
        init,dead=event[:,0]>0,event[:,1]>0
        self.onset=int(init.sum())
        self.cut=int(dead.sum())
        detached=0
        if self.cut:
            live=np.bincount(self.mesh.cells[~dead].ravel(),minlength=len(u))>0
            detached=int((~live[self.patch]).sum())
        self.elapsed=perf_counter()-self.time
        surface=(self.mesh.xyz+u)[self.patchface]
        normal=np.cross(surface[:,2]-surface[:,0],surface[:,3]-surface[:,1])
        cos_min=float((normal[:,2]/np.linalg.norm(normal,axis=1)).min())
        tilt=float(np.max(abs(self.axial.read()))) if self.axis is not None else 0.
        motion=self.w@u
        self.rows.append((self.count,self.disp,ke,iw,loss,self.work,self.onset,self.cut,
                          float(ratio.min()),float(ratio.max()),float(watch[:,0].max()),
                          float(watch[:,1].max()),int((watch[:,2]<.5).sum()),detached,stored,
                          cos_min,tilt,float(motion[0]),float(motion[1])))
        if cos_min<=0:
            self.stop='face_turned'
        block=buf.reshape(-1,self.chunk,6).mean(axis=1)
        self.scalar.append(block)
        if detached:
            self.stop='patch_lost'
        return True

    def status(self):
        sn,d,ke,iw,loss,work,ini,cut,j0,j1,g,a,lost,det,stored,*_=self.rows[-1]
        mean=self.scalar[-1].mean(axis=0)
        field=self.b.state.read()
        k=int(np.argmax(field[:,:,9])//8 if ini else np.argmax(field[:,:,8])//8)
        return (f't={self.time_ms:6.2f} d={d:7.3f} F={mean[2]:8.1f} '
                f'R={mean[4]:8.0f}/{mean[5]:8.0f} KE={ke/max(1,work):.3f} '
                f'bal={(ke+iw+loss+stored-work)/max(1,work):.3f} '
                f'J={j0:.3f}/{j1:.3f} gap={g:.3f} slip={a:.2f} '
                f'ep={np.max(field[:,:,7]):.4f} w={np.max(field[:,:,8]):.3f} '
                f'dmg={np.max(field[:,:,11]):.3f} {PARTS[self.part[k]]} '
                f'{ini}/{cut} lost={lost} {self.elapsed:5.1f}s')

    def save(self,path):
        u,event=self.latest
        dest=Path(path)
        dest.parent.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(dest,config=json.dumps(asdict(self.cfg)),dt=self.dt,
                            stop=self.stop,event=event,u=u,diagnostics=np.array(self.rows),
                            trace=np.vstack(self.scalar),state=self.b.state.read(),
                            watch=self.watch.read())

    def run(self,limit,echo=4):
        j=0
        while self.advance():
            if j%echo==0 or self.stop or self.disp>=limit:
                print(self.status(),flush=True)
            if self.stop:break
            if self.disp>=limit:
                self.stop='travel_limit'
                break
            j+=1
        print('stopped',self.stop,getattr(self,'problem',None),self.count,'steps',round(self.elapsed,2),'s')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    for key,value in asdict(Config()).items():
        parser.add_argument('--'+key,default=value,type=type(value))
    parser.add_argument('--limit',type=float,default=15.)
    parser.add_argument('--out',default='work/pilot')
    parser.add_argument('--echo',type=int,default=4)
    p=vars(parser.parse_args())
    limit,out,echo=p.pop('limit'),p.pop('out'),p.pop('echo')
    gpu=device()
    sim=Press(gpu,Config(**p))
    print(sim.cfg,'dt',sim.dt,sim.steps,'steps per diagnostic')
    sim.run(limit,echo)
    if sim.count:
        sim.save(out)
    gpu.close()
