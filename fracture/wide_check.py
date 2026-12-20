"""Independent double-precision station geometry and analytic compression checks."""
import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np

from . import fourth
from .evidence import dump,load
from .force_ramp import ROOT
from .gpu import Device
from .model import F,I,pack
from .wide_ring import WideDevice,station_kernel,digest

FILE=ROOT/'wide.json'
ROTATION=(0.,.29,-.71)
DENSITY=(16,24,32,40)
STIFFNESS=1200.


def fixture(nr):
    """Three 7 mm pins. Rotate about x and y, translate, compress each bore nonuniformly."""
    t=np.arange(nr)*2*np.pi/nr
    unit=np.column_stack((np.cos(t),0*t,np.sin(t)))
    m=len(ROTATION)
    size=nr*m
    pin=np.empty((size,3))
    bore=pin.copy()
    motion=pin.copy()
    holes=pin.copy()
    shift=np.array([[-.17,.04,2.29],[3.2,.61,-1.7],[-4.3,-2.2,1.83]])
    centre=np.zeros((m,3))
    centre[:,1]=[-2.,0.,3.]
    goals=[]
    radial=[]
    for k,a in enumerate(ROTATION):
        b=a*.49
        rx=np.array([[1,0,0],[0,np.cos(a),-np.sin(a)],[0,np.sin(a),np.cos(a)]])
        ry=np.array([[np.cos(b),0,np.sin(b)],[0,1,0],[-np.sin(b),0,np.cos(b)]])
        q=(rx@ry).T
        sl=slice(k*nr,k*nr+nr)
        pin[sl]=centre[k]+unit*7
        bore[sl]=centre[k]+unit*7.1
        delta=(.056+.016*np.cos(3*t+.43*k)+.007*np.sin(t+.19*k))[:,None]
        motion[sl]=shift[k]+7*(unit@q-unit)
        holes[sl]=shift[k]+(7.1-delta)*(unit@q)-7.1*unit
        goals.extend(STIFFNESS*delta*(unit@q))
        radial.extend(delta[:,0])
    x=np.vstack([bore,pin,centre]).astype(F)
    u=np.vstack([holes,motion,shift]).astype(F)
    ids=np.arange(size,dtype=I)
    fields=pack(ids,ids+size,ids//nr+2*size,ids*0,np.full(size,STIFFNESS),np.full(size,7.1/7))
    return x,u,fields,np.asarray(goals),np.array(radial)


def analytical(nr,x,u):
    """Compute centre, cosine/sine vectors and normal without lane-wise accumulation."""
    count=nr*len(ROTATION)
    pin=x[count:count*2].astype(float).reshape(-1,nr,3)
    c=x[count*2:].astype(float)
    pt=u[count:count*2].astype(float).reshape(-1,nr,3)
    d=pin-c[:,None,:]
    unit=d/np.linalg.norm(d,axis=2)[:,:,None]
    v=d+pt-pt[:,0:1,:]
    modes=2*(unit.transpose(0,2,1)@v)/nr
    b,e=modes[:,0],modes[:,2]
    n=np.cross(b,e)
    inv=1/np.linalg.norm(n,axis=1)[:,None]
    return np.column_stack((pt.mean(axis=1),b,e,n*inv,inv))


def check_station(g,nr):
    x,u,fields,goal,overlap=fixture(nr)
    m=len(ROTATION)
    count=nr*m
    links=g.array(fields)
    X=g.array(x)
    U=g.array(u)
    frame=g.array(np.zeros((m,13),F))
    args=[links,X,U,frame]
    sample=station_kernel(g,nr,count,args)
    same=None
    if nr<=32:
        old=Device.kernel(g,'frames',m*32,[nr,*args],32)
        old()
        g.sync()
        previous=frame.read()
    sample()
    g.sync()
    new=frame.read()
    if nr<=32:
        same=bool(np.array_equal(previous,new))
        assert same
    relative=x.astype(float)+u
    loads=g.array(np.zeros((count,2,3),F))
    f=g.array(np.zeros((8+5*count,3),F))
    watch=g.array(np.zeros((count,4),F))
    pick=g.array(np.zeros((count,2),I))
    pair=g.array(np.zeros((count,2,3),F))
    error=g.array(np.zeros(1,I))
    star=g.array(np.tile(np.array([0,1],I),(len(x),1)))
    kernel=Device.kernel(g,'ring_contact',count,[count,nr,8,count,links,g.array(np.zeros((count,2),I)),
        X,U,star,g.array(np.zeros(1,I)),g.array(np.zeros((1,4),I)),f,watch,pick,pair,
        g.array(np.zeros(count,F)),error,g.array(np.ones(1,I)),frame,loads])
    gather=Device.kernel(g,'ring_gather',count,[count,nr,8,pick,pair,f,links,X,frame,loads])
    kernel()
    gather()
    g.sync()
    assert not error.read()[0]
    output=f.read().astype(float)
    a=output[8:8+3*count:3]
    b=output[9:8+3*count:3]
    gap=watch.read()[:,0]
    assert not output[10:8+3*count:3].any() and not output[8+3*count:].any()
    vec=lambda v:v.reshape(m,nr,3).sum(axis=1)
    resultant=vec(a+b)
    moment=vec(np.cross(relative[:count],a)+np.cross(relative[count:count*2],b))
    maxabs=lambda z:float(np.max(np.abs(z)))
    values=dict(points=nr,previous_equal=same,frame_error=maxabs(new-analytical(nr,x,u)),
                gap_error_mm=maxabs(overlap-gap),force_error_N=maxabs(a-goal),
                resultant_N=maxabs(resultant),moment_Nmm=maxabs(moment),
                last_sector_error_N=maxabs((a-goal).reshape(m,nr,3)[:,-1]))
    g.reset()
    return values


def check(rows):
    assert len(rows)==len(DENSITY)
    for nr,item in zip(DENSITY,rows,strict=True):
        assert item['points']==nr and item['previous_equal'] is (True if nr<=32 else None)
        for name,limit in [('frame_error',5.e-6),('gap_error_mm',8.e-6),('force_error_N',.01),
                           ('last_sector_error_N',.01),('resultant_N',.005),('moment_Nmm',.03)]:
            assert 0<=item[name]<limit,(nr,name,item[name],limit)


def verify():
    data=load(FILE)
    assert data['source']==digest() and data['validator']==script()
    check(data['stations'])
    assert list(data['patches'])==list(fourth.rig.OFFICIAL)
    for row in data['patches'].values():
        assert row['cells']==47280 and row['points']==40 and row['batches']==1 and row['sections']==18
        assert row['graph_steps']==64 and row['contact_candidates']>0 and row['failure_mask']==0
        assert row['face_cos']>.999 and row['command_error_N']<.0011 and 0<row['patch_nodes']<=256
        assert row['increments']>0 and row['increments']%row['graph_steps']==0
    print('Verified G4 stations, all 40 forces per ring and four initialized assemblies')


def script():
    return sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def run(write=False):
    fourth.check()
    with fourth.registered():
        assert fourth.rig.ForceDevice is WideDevice
        g=fourth.rig.ForceDevice()
    try:
        rows=[check_station(g,nr) for nr in DENSITY]
        print(rows,flush=True)
        check(rows)
        rig=fourth.rig
        patches={}
        with g.setup():
            assert rig.actuator_check(g)==load(rig.WORK/'check.json')
            g.schedule=fourth.NEW['g4']
            for name in rig.OFFICIAL:
                cfg=g.schedule.config(name)
                station=rig.Press(g,cfg)
                assert station.advance() and not station.stop
                assert station.count==station.steps and station.chunk==64
                obs=station.record.read().astype(float)
                err=abs(obs[:,2]-g.schedule.target(obs[:,0]*station.dt)).max()
                guard=g.guard.readout()
                assert not guard['failure_mask']
                sections=g.ring_extra[2].shape[0]
                assert sections>0 and len(station.axis)==sections*40
                assert g.ring_extra[3].shape==(len(station.axis),2,3)
                result=dict(cells=station.b.ne,points=len(station.axis)//sections,sections=sections,
                    patch_nodes=len(station.patch),batches=station.count//station.steps,
                    graph_steps=station.chunk,increments=station.steps,
                    contact_candidates=guard['max_candidate_count'],failure_mask=guard['failure_mask'],
                    face_cos=float(station.rows[-1][15]),command_error_N=float(err))
                patches[name]=result
                print(name,result,flush=True)
                g.reset()
        obj=dict(source=digest(),validator=script(),stations=rows,patches=patches)
        if write:
            dump(FILE,obj)
            verify()
    finally:g.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gpu',action='store_true')
    parser.add_argument('--write',action='store_true')
    arg=parser.parse_args()
    if arg.write and not arg.gpu:parser.error('--write requires --gpu')
    if arg.gpu:run(arg.write)
    else:verify()
