"""Offline 3-D inspection of the 160 mm central trials in the guarded branch."""
import argparse
import json
from pathlib import Path

import numpy as np

from bench import entry
from .cinema import array
from .guarded import ROOT,data
from .payload import skin,pack
from .topology import geometry
from .tracking import NAMES

HERE=Path(__file__).parent
FILE=ROOT/'inspect.html'


def model(name,q):
    ref=q['reference']
    m,p,_=geometry(name,2)
    de=array(q['dead'],'<i4')
    nodes,faces=skin(m,p,set(np.flatnonzero(de)))
    faces=faces[faces[:,5]>=-1]
    base=m.xyz[nodes]
    # Keep exactly the same signed position increments as the camera.
    pos=np.empty((len(q['frames'])-1,len(nodes),3),'<i2')
    pos[:,:,[0,2]]=array(q['delta'],'<i2').reshape(len(pos),len(m.xyz),2)[:,nodes]
    pos[:,:,1]=array(q['deltaY'],'<i2').reshape(len(pos),len(m.xyz))[:,nodes]
    assert len(de)==len(p)==8424 and ref['status']=='travel_limit'
    assert not any(ref['paths'][k] for k in ('arm_span','shoe_free','output_pin','pivot_pin','positive_z'))
    side=ref['paths']['negative_z']
    peak=ref['peak']
    loss=ref['first_loss']
    assert loss['step']<side['step']
    frames=[[s[0],s[1],s[4]] for s in q['frames']]
    def obstacle(item):
        k=next(i for i,a in enumerate(frames) if a[0]>=item['step'])
        return dict(at=item['trigger_head_mm'],step=item['step'],sample=k,
                    force=item['last_intact_sample']['foot_N'])
    assert np.all(np.diff([f[0] for f in frames])>0)
    assert np.array_equal(np.searchsorted(np.sort(de[de>0]),[f[0] for f in frames],side='right'),
                          [f[2] for f in frames])
    return dict(x=pack(base.astype('<f4')),parts=pack(p.astype('u1')),faces=pack(faces.astype('<i2')),
                dead=pack(de),dx=pack(pos),frames=frames,foot=q['foot'],fork=q['fork'],
                design=entry(name),peak=dict(at=peak['head_mm'],force=peak['foot_N']),
                loss=obstacle(loss),side=obstacle(side),vertices=len(nodes),cells=len(p))


def build():
    q=data()
    return {key:model(key,q[key]) for key in NAMES}


def template():
    html=(HERE/'inspect3d.html').read_text(encoding='utf8')
    return html.replace('/*RENDER*/',(HERE/'project.js').read_text(encoding='utf8')).replace(
        '/*CONTROLS*/',(HERE/'inspect3d.js').read_text(encoding='utf8')).replace(
        '/*PANEL*/',(HERE/'panel.js').read_text(encoding='utf8').strip())


def save():
    text=json.dumps(build(),ensure_ascii=False,allow_nan=False,separators=(',',':'))
    assert '<' not in text
    FILE.write_text(template().replace('/*DATA*/',text),encoding='utf8',newline='\n')


def verify():
    # Check decoded buffers too. Gzip headers may vary across Python platforms.
    text=FILE.read_text(encoding='utf8')
    left,right=template().split('/*DATA*/')
    assert text.startswith(left) and text.endswith(right)
    payload=json.loads(text[len(left):-len(right)])
    expected=build()
    assert tuple(payload)==NAMES
    for name in NAMES:
        got=payload[name]
        want=expected[name]
        for field in ('x','parts','faces','dead','dx'):
            assert np.array_equal(array(got.pop(field),'u1'),array(want.pop(field),'u1'))
        assert got==want
    print('Verified all four interactive meshes, event indices, and loading curves')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    if args.write:save()
    verify()
