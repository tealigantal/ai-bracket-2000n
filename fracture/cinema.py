"""Read public 3-D positions from the extension viewer, write a local render cache."""
from pathlib import Path
import base64
import gzip
import json
import re

import numpy as np

from bench import OFFICIAL
from .clearance import TARGET
from .payload import skin
from .topology import geometry

OUT=Path('work/cinema')


def array(t,code):
    return np.frombuffer(gzip.decompress(base64.b64decode(t,validate=True)),code)


def unpack(key,case):
    m,parts,_=geometry(key,2)
    nr=len(case['frames'])
    assert case['nn']==len(m.xyz)
    frames=np.array([f[:5] for f in case['frames']],float)
    step=frames[:,0].astype(int)
    u=np.zeros((nr,len(m.xyz),3),np.int32)
    u[1:,:,[0,2]]=array(case['delta'],'<i2').reshape(nr-1,len(m.xyz),2)
    u[1:,:,1]=array(case['deltaY'],'<i2').reshape(nr-1,len(m.xyz))
    disp=.01*np.cumsum(u,axis=0)
    dead=array(case['dead'],'<i4')
    nodes,facets=skin(m,parts,set(np.flatnonzero(dead)))
    facets=facets[facets[:,5]>=-1].astype(np.int32)
    init=m.xyz[nodes]
    positions=(init[None]+disp[:,nodes]).astype(np.float32)
    assert np.isfinite(positions).all() and np.all(np.diff(step)>0)
    assert (abs(disp[:,np.r_[m.bounds['left'],m.bounds['right']]-1])<1.e-6).all()
    assert (abs(disp[:,np.array(m.bounds['fork'])-1,2])<1.e-6).all()
    patch=m.weights(0)
    shoe=disp[:,np.array(list(patch))-1].transpose(0,2,1)@np.array(list(patch.values()))
    for k,l in zip(step,frames[:,4],strict=True):
        assert int(l)==int(np.sum((dead>0)&(dead<=k)))
    return dict(name=key,position=positions,faces=facets,part=parts,dead=dead,
                frames=frames,shoe=shoe.astype(np.float32),peak=case['reference']['peak']['foot_N'],
                foot=np.array(case['foot']),fork=np.array(case['fork']))


def export():
    page=(TARGET/'extension.html').read_text(encoding='utf8')
    code=re.search(r'<script id="payload" type="application/json">(.*?)</script>',page).group(1)
    cases=json.loads(code)
    assert set(cases)==set(OFFICIAL)
    OUT.mkdir(parents=True,exist_ok=True)
    from .markings import generate
    generate(OUT)
    for name in OFFICIAL:
        payload=unpack(name,cases[name])
        dest=OUT/(name+'.npz')
        np.savez_compressed(dest,**payload)
        print(name,payload['position'].shape,len(payload['faces']),dest.stat().st_size)


if __name__=='__main__':
    export()
