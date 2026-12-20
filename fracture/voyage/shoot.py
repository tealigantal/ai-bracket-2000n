"""Render every frame of one camera track. No cuts, 2D replacement frames or still holds."""
import argparse
import time
import cv2
import numpy as np

if __package__:
    from .scope import Raster,OUT
    from .optics import lens
    from .gallery import stage
    from .readings import signature
    from .flight import COUNT,FPS,pose,drive
    from .optical_clearance import check
else:
    from scope import Raster,OUT
    from optics import lens
    from gallery import stage
    from readings import signature
    from flight import COUNT,FPS,pose,drive
    from optical_clearance import check

JITTER={1:[(0,0)],2:[(-.25,-.25),(.25,.25)],4:[(-.375,.125),(.125,.375),(.375,-.125),(-.125,-.375)]}


def frame(rt,i,samples):
    t=i/FPS
    v,defocus=pose(t)
    h=drive(t)
    verts,faces=stage(h)
    total=None
    for dx,dy in JITTER[samples]:
        rgb,z,d,n=rt(v,verts,faces,(dx,dy))
        if samples>1:
            if total is None:total=rgb.astype(np.uint16)
            else:total+=rgb
    if samples>1:
        rgb=cv2.convertScaleAbs(total,alpha=1./samples)
    assert np.all(z>.23) and np.max(z)<21000 and n>0
    dt=.156/FPS
    smear=rt.shutter(rgb,z,[v,pose(t-dt)[0],pose(t+dt)[0]])
    return lens(smear,z,d,defocus),float(z.min())


def render(width,samples,workers,indices,target,resume):
    rt=Raster(width,workers)
    folder=OUT/target
    folder.mkdir(exist_ok=True,parents=True)
    stamp=folder/'signature.txt'
    tag=signature(width,samples)
    if stamp.is_file():
        if stamp.read_text().strip()!=tag:raise ValueError('Incompatible sequence. Use a new folder.')
    else:stamp.write_text(tag+'\n',encoding='ascii')
    check(verbose=True)
    start=time.perf_counter()
    j=0
    for i in indices:
        assert 0<=i<COUNT
        p=folder/f'{i:04d}.png'
        if resume and p.exists():
            known=cv2.imread(str(p),cv2.IMREAD_UNCHANGED)
            if known is not None and known.shape==(width*9//16,width,3) and known.dtype=='u1':continue
        shot,near=frame(rt,i,samples)
        success,compressed=cv2.imencode('.png',cv2.cvtColor(shot,cv2.COLOR_RGB2BGR),
                                        [cv2.IMWRITE_PNG_COMPRESSION,1])
        assert success
        tmp=p.with_suffix('.partial')
        tmp.write_bytes(compressed.tobytes())
        tmp.replace(p)
        j+=1
        if j<4 or not i%12 or i==indices[-1]:
            print('frame',i,round(drive(i/FPS),3),'mm','near',round(near,2),'cost',
                  round((time.perf_counter()-start)/j,3),flush=True)
    print('finished',j,tag,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target',choices=['draft','plates','master','test'],default='draft')
    parser.add_argument('--width',type=int,default=960)
    parser.add_argument('--samples',type=int,choices=JITTER,default=1)
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--frames',type=int,nargs='+')
    parser.add_argument('--step',type=int,default=1)
    args=parser.parse_args()
    if args.target=='master':
        assert args.width==3840 and args.samples==4 and not args.frames and args.step==1
    render(args.width,args.samples,args.workers,args.frames or range(0,COUNT,args.step),args.target,True)
