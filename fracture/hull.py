"""Supplement the unchanged ring law with a short-range solid volume guard."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

import numpy as np

from .gpu import Device
from . import press
from .model import F,I,parts,sliding_geometry
from .ring import RingDevice,HERE,revision as ring_digest

WORK=Path('work/hull')
RELEASE=Path('results/fracture/hull')
CLEARANCE=.04    # mm, activates below the unloaded 0.1 mm layer
PRESSURE=100000. # N/mm^3 per live pair, before multiplication by an area
MARGIN=.30       # mm allowed box expansion across one 64-step graph
MAX_PAIRS=65536


def revision():
    h=sha256(ring_digest().encode())
    for p in ['hull.py','hull.cu']:
        h.update((HERE/p).read_bytes().replace(b'\r\n',b'\n'))
    return h.hexdigest()


class Guard:
    def __init__(self,g,cells,vol,metal,shaft,conn,x,u,ev,it,bad,f,
                 inspect=False,h=CLEARANCE,pressure=PRESSURE,capacity=MAX_PAIRS,output_start=0):
        n=len(cells)
        nv=x.shape[0]
        metal=np.asarray(metal,I)
        shaft=np.asarray(shaft,I)
        assert len(np.unique(np.r_[metal,shaft]))==len(metal)+len(shaft)
        ids,slots=np.unique(cells.ravel(),return_index=True)
        assert np.array_equal(ids,np.arange(nv))
        self.g=g
        buffers=[g.array(np.zeros((n,6),F)) for _ in range(2)]
        self.count=g.array(np.zeros(1,I))
        self.pairs=g.array(np.zeros((capacity,2),I))
        axes=g.array(np.zeros((capacity,3),F))
        d,never=round(h*1.e6),2147483647
        self.summary=g.array(np.array([0,0,d,0,0,never,0,d,d,never,never,0,0,0,0],I))
        self.detail=g.array(np.zeros((capacity if inspect else 1,4),np.float64))
        self.impulses=g.array(np.zeros((nv,3),np.uint64))
        common=[n,conn,x,u,ev,*buffers,self.count]
        area=g.array(np.power(vol,2./3.).astype(F))
        self.bounds=[Device.kernel(g,'guard_bounds',n,common+[k,MARGIN,bad,it,self.summary]) for k in (0,1)]
        self.pair=Device.kernel(g,'guard_pairs',len(metal)*128,[
            len(metal),len(shaft),g.array(metal),g.array(shaft),ev,buffers[0],
            float(h+2.*MARGIN+.001),capacity,self.count,self.pairs,axes,bad,it,self.summary])
        self.nearest=Device.kernel(g,'guard_nearest',min(capacity,8192),[
            self.count,capacity,self.pairs,axes,conn,x,u,ev,buffers[0],area,float(h),float(pressure),
            self.impulses,bad,it,self.summary,self.detail,int(inspect),int(output_start)],64)
        self.accumulate=Device.kernel(g,'guard_add',nv,[nv,self.impulses,g.array(slots.astype(I)),f])
        self.first=True

    def launch(self,first):
        self.bounds[int(first)]()
        if first:self.pair()
        self.nearest()
        self.accumulate()

    def readout(self):
        d=list(map(int,self.summary.read()))
        flag,count,gap,peak,cycles,first,last=d[:7]
        separate={name:dict(first_active_step=d[9+i] if d[11+i] else None,
                            last_active_step=d[11+i] or None,largest_single_pair_N_ceiling=d[13+i],
                            projected_minimum_or_threshold_mm=d[7+i]/1.e6)
                  for i,name in enumerate(('pivot','output'))}
        return dict(failure_mask=flag,max_candidate_count=count,
                    projected_minimum_or_threshold_mm=gap/1.e6,
                    largest_single_pair_N_ceiling=peak,largest_contact_iterations=cycles,
                    first_active_step=first if last else None,last_active_step=last or None,pins=separate)


class HullDevice(RingDevice):
    def __init__(self):
        self.guard=None
        self.previous=None
        Device.__init__(self,'\n'.join((HERE/p).read_text(encoding='utf8')
                                       for p in ['solid.cu','ring.cu','hull.cu']))

    @contextmanager
    def setup(self):
        if press.sliding_geometry is not sliding_geometry:raise RuntimeError('nested geometry')
        def configure(m,links):
            self.mesh=m
            return sliding_geometry(m,links)
        press.sliding_geometry=configure
        try:yield
        finally:press.sliding_geometry=sliding_geometry

    def kernel(self,name,n,args,threads=128):
        fn=super().kernel(name,n,args,threads)
        if name=='solid':self.conn=args[3]
        if name=='slide':
            m=self.mesh
            p,_=parts(m)
            x,u,ev,f,bad,it=args[6],args[7],args[10],args[11],args[-2],args[-1]
            start=np.flatnonzero(p==5)[0]
            assert np.all(np.flatnonzero(p==4)<start)
            self.guard=Guard(self,m.cells,m.vol,np.flatnonzero(p<=1),np.flatnonzero(p>=4),
                             self.conn,x,u,ev,it,bad,f,output_start=start)
        if name=='regroup':
            def inject():
                fn()
                self.guard.launch(self.guard.first)
                self.guard.first=False
            return inject
        return fn

    def batch(self,kernels,steps):
        # GPU graph construction calls the wrapper 64 times. Only the first
        # captured kernel sequence changes the candidate list on each replay.
        assert steps==64 and self.guard.first
        self.call('cuCtxSynchronize')
        replay=super().batch(kernels,steps)
        assert not self.guard.first
        return replay

    def reset(self):
        self.sync()
        if self.guard is not None:
            self.previous=self.guard.readout()
            self.guard=None
        super().reset()

def validate(record,status,steps):
    assert record['revision']==revision()
    a=record['statistics']
    assert 0<=a['failure_mask']<32 and a['max_candidate_count']<=MAX_PAIRS
    assert .000499<=a['projected_minimum_or_threshold_mm']<=CLEARANCE
    assert set(a['pins'])=={'pivot','output'}
    for key,how in [('first_active_step',min),('last_active_step',max),
                    ('largest_single_pair_N_ceiling',max),('projected_minimum_or_threshold_mm',min)]:
        values=[q[key] for q in a['pins'].values() if q[key] is not None]
        assert a[key]==(how(values) if values else None)
    if a['failure_mask']:assert status=='contact_search'
    if a['first_active_step'] is None:
        assert a['last_active_step'] is None and a['largest_contact_iterations']==0
        assert a['largest_single_pair_N_ceiling']==0 and a['projected_minimum_or_threshold_mm']==CLEARANCE
    else:
        assert 0<a['first_active_step']<=a['last_active_step']
        if status not in ('contact_search','numerical_limit'):
            assert a['last_active_step']<=steps
        assert 1<a['largest_contact_iterations']<=32 and a['largest_single_pair_N_ceiling']>=0


def store(device,path):
    from .evidence import dump
    folder=path.parent/'guard'
    folder.mkdir(exist_ok=True)
    with np.load(path,allow_pickle=False) as raw:
        status=raw['stop'].item()
        item=dict(revision=revision(),inputs=raw['digest'].item(),statistics=device.previous)
        validate(item,status,raw['diagnostics'][-1,0])
    dump(folder/(path.stem+'.json'),item)
    print('convex guard',path.stem,item['statistics'],flush=True)
