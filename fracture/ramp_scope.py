"""Make the direct-force viewer from a clean checkout, without a GPU."""
import argparse
import json
from pathlib import Path
import re

import numpy as np

from .cinema import array
from .evidence import load
from .force_ramp import ROOT,PROFILES
from .payload import pack
from .ramp_guide import tear,STOPS
from .ramp_motion import MOTION,basis
from .tracking import NAMES

HERE=Path(__file__).parent
FILE=ROOT/'inspect.html'


def payload(name,record):
    m,p,d,dead,nodes,faces,rows=basis(name)
    motion=load(MOTION/(name+'.json'))
    assert motion['case']==name+'-rise'==record['case']
    assert d['law']['rate']==200 and d['law']['cap']==20000 and d['law']['grid']==2
    steps=rows[:,0]
    assert np.all(steps==np.arange(1,len(steps)+1)*steps[0])
    dt=d['dt_ms']
    end=min(steps[-1]*dt,PROFILES['rise'].end())
    if d['first_160_step']>0:end=min(end,d['first_160_step']*dt)
    cumulative=np.cumsum(array(motion['delta'],'<i2').reshape(3,len(steps),len(nodes)),axis=1)
    assert np.max(np.abs(cumulative))<32767
    def event(x):
        if not x or record['numerically_censored']:return None
        t=(x['step']-1)*dt
        assert t<=end and abs(PROFILES['rise'].target(t)-x['force_N'])<.0017
        return dict(t=t,n=x['force_N'])
    return dict(x=pack(m.xyz[nodes].astype('<f4')),parts=pack(p.astype('u1')),
                faces=pack(faces.astype('<i2')),dead=pack(np.maximum(0,dead-1).astype('<i4')),
                delta=motion['delta'],dt=dt,batch=int(steps[0]),end=float(end),
                z=[0.,*rows[:,1].round(5).tolist()],censored=record['numerically_censored'],
                stop=STOPS[record['status']],damage=event(record['first_damage']),loss=event(record['first_loss']),
                side=event(tear(record)),span=event(record['paths']['arm_span']),
                free=event(record['paths']['shoe_free']))


def build():
    records={r['name']:r for r in load(ROOT/'summary.json') if r['profile']=='rise'}
    rigs={name:payload(name,records[name]) for name in NAMES}
    duration=max(d['end'] for d in rigs.values())
    events=sorted((d['side']['t'],i) for i,d in enumerate(rigs.values()) if d['side'])
    start,selected=events[(len(events)-1)//2] if events else (min(76,duration),0)
    return dict(cases=rigs,duration=duration,start=start,selected=selected)


def template():
    def text(name):return (HERE/name).read_text(encoding='utf8')
    base=re.search(r'<style>(.*?)</style>',text('inspect3d.html'),re.S).group(1)
    return text('ramp_scope.html').replace('/*BASE*/',base).replace('/*RENDER*/',text('project.js')).replace(
        '/*CONTROLS*/',text('ramp_scope.js')).replace('/*PANEL*/',text('panel.js').strip())


def save():
    body=json.dumps(build(),ensure_ascii=False,allow_nan=False,separators=(',',':'))
    assert '<' not in body
    FILE.write_text(template().replace('/*DATA*/',body),encoding='utf8',newline='\n')


def verify():
    left,right=template().split('/*DATA*/')
    text=FILE.read_text(encoding='utf8')
    assert text.startswith(left) and text.endswith(right)
    got=json.loads(text[len(left):-len(right)])
    want=build()
    assert tuple(got['cases'])==NAMES
    for key in NAMES:
        a,b=got['cases'][key],want['cases'][key]
        for field in ('x','parts','faces','dead','delta'):
            assert np.array_equal(array(a.pop(field),'u1'),array(b.pop(field),'u1'))
        assert a==b
    assert got==want
    print('Rebuilt and verified the complete four-way force viewer')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true')
    opts=ap.parse_args()
    if opts.write:save()
    verify()
