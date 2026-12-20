"""One offline file for the new, independent camera clock. No remote requests."""
import argparse
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import shutil

import numpy as np

from fracture.clearance import panels,bounds
from fracture.cinema import array
from fracture.transfer import payload
from fracture.evidence import load
from fracture.film import stream
from fracture.payload import pack
from fracture.topology import geometry
from .readings import (COUNT,FPS,EVENTS,TABLE,read,OUT,FOLDER,INFO,NAMES,NICK,
                       TITLE,SMALL,COUNTER)
from .notes import bay,check_cues

HERE=Path(__file__).parent
PAGE='pedal-passage.html'
TRIAL='passage-preview.html'


def station(name,rows):
    m,parts,_=geometry(name,2)
    q=payload(name)
    faces=panels(m,parts)
    assert np.all(m.xyz[faces[:,2:],1]==0)
    ids,ix=np.unique(faces[:,2:],return_inverse=True)
    fac=np.column_stack([faces[:,:2],ix.reshape(-1,4)]).astype('<u2')
    assert np.array_equal(ids[fac[:,2:]],faces[:,2:])
    steps=np.array([f[0] for f in q['frames']],int)
    h=np.array([f[1] for f in q['frames']],float)
    diff=array(q['delta'],'<i2').reshape(len(steps)-1,len(m.xyz),2).astype(np.int32)
    dead=array(q['dead'],'<i4')
    probes=[]
    xyz=m.xyz[:,[0,2]].copy()
    for j,f in enumerate(q['frames']):
        k=f[0]
        if j:xyz+=diff[j-1]*.01
        if f[5]:
            good=(dead==0)|(dead>k)
            a=xyz[m.cells[good&(parts<=1)].ravel()]
            b=xyz[m.cells[good&(parts==5)].ravel()]
            cert=f[5]
            left,right=bounds(a,b,cert['unit_xz'])
            assert left+.0071<cert['plane_mm']<right-.0071
            assert right-left-.0142>=cert['lower_mm']>0
            assert round(cert['lower_mm'],2)==cert['lower_mm']
            probes.append(dict(i=j,step=int(k),h=f[1],n=cert['unit_xz'],plane=cert['plane_mm'],
                               lower=cert['lower_mm']))
    k=name+'_'
    readout=[]
    active=0
    for r in rows:
        step=float(r[k+'sample_step'])
        state=COUNTER[r[k+'state']]
        removed=int(r[k+'removed'])
        assert np.count_nonzero((dead>0)&(dead<=step))==removed
        updated=int(r[k+'certificate_step'] or 0)
        while active<len(probes) and probes[active]['step']<=step:active+=1
        assert updated==(probes[active-1]['step'] if active else 0)
        assert (state==4)==(active>0)
        readout.append([round(1000*float(r[k+'foot_N'])),round(1000*float(r[k+'fork_N'])),
                        removed,state,step,active-1])
    assert sorted(set(r[3] for r in readout))==list(range(len(EVENTS)))
    jumps=[next(i for i,r in enumerate(readout) if r[3]==s) for s in range(1,5)]
    return dict(key=name,face=pack(fac),initial=pack(m.xyz[ids][:,[0,2]].astype('<f4')),
        motion=pack(diff[:,ids].astype('<i2')),death=pack(dead.astype('<i4')),
        nodes=len(ids),nfaces=len(fac),steps=steps.tolist(),height=h.round(9).tolist(),
        probes=probes,series=readout,jumps=jumps,
        crossing=next(i for i,r in enumerate(rows) if r['crossing']==name))


def bundle(pilot=False):
    rows=read()
    check_cues(rows)
    films=[]
    if pilot:
        f=OUT/'pilot.mp4'
        films=[dict(file=f.name,bytes=f.stat().st_size,sha256=stream(f),width=960,height=540)]
    elif INFO.is_file():
        films=[item for item in load(INFO)['assets'] if item['file'] in (TITLE,SMALL)]
        assert [item['file'] for item in films]==[TITLE,SMALL]
    data=dict(fps=FPS,n=COUNT,titles=NICK,files=films,states=EVENTS,
              rail=[bay(i/FPS) for i in range(COUNT)],
              head=[float(r['head_mm']) for r in rows],
              source=sha256(TABLE.read_text(encoding='utf8').encode()).hexdigest(),
              cases=[station(n,rows) for n in NAMES])
    assert [d['crossing'] for d in data['cases']]==[2736,2980,3180,3366]
    return data


def content(pilot=False):
    s=(HERE/'player.html').read_text(encoding='utf8')
    code=(HERE/'player.js').read_text(encoding='utf8')
    serial=json.dumps(bundle(pilot),separators=(',',':'),ensure_ascii=False,allow_nan=False)
    assert '</script' not in serial and '</script' not in code
    return s.replace('@@BUNDLE@@',serial).replace('@@SCRIPT@@',code)


def verify(write=False,pilot=False):
    text=content(pilot)
    p=OUT/TRIAL if pilot else FOLDER/PAGE
    if write or pilot:
        OUT.mkdir(parents=True,exist_ok=True)
        p.write_text(text,encoding='utf8',newline='\n')
        if not pilot:shutil.copyfile(p,OUT/PAGE)
    assert p.read_text(encoding='utf8')==text
    print(p,len(text.encode('utf8')),'bytes, four sections and',COUNT,'frames')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot',action='store_true')
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    verify(args.write,args.pilot)
