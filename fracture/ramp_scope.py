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
EXTENSION=ROOT.parent/'reach'


def extend(name,base,batch1,nodes,m,p,cumulative):
    """Append only saved states after the original movie. Keep the original prefix."""
    from .reach import coordinates
    from .payload import skin
    src=EXTENSION/'cases'/(name+'-beyondRise.json')
    d=load(src)
    trial=next(t for t in load(EXTENSION/'summary.json') if t['case']==d['case'])
    r=trial['events']
    assert trial['check']['matched_to_last_batch'] and trial['eligible']
    assert not r['numerically_censored'] and r['status']=='stroke'
    assert r['case']==d['case']==src.stem and d['dt_ms']==base['dt']
    assert r['paths']['arm_span'] is None and r['paths']['shoe_free'] is None
    rows=np.loadtxt(src.with_suffix('.csv'),delimiter=',',skiprows=1)
    k=len(batch1)
    np.testing.assert_array_equal(rows[:k,[0,1,19]],batch1[:,[0,1,19]])
    np.testing.assert_array_equal(rows[:,0],np.arange(1,len(rows)+1)*base['batch'])
    dead=np.zeros(len(p),'<i4')
    for eid,t,*_ in d['losses']:dead[eid-1]=t
    indices,faces=skin(m,p,set(np.flatnonzero(dead)))
    assert np.array_equal(indices,nodes)
    faces=faces[faces[:,5]>=-1]
    steps=rows[:,0].astype(int)
    sample=np.array(d['snapshot_steps'])
    saved=coordinates(d)[:,nodes]
    idx=np.searchsorted(steps,sample)
    assert np.array_equal(steps[idx],sample)
    earlier=idx<k
    assert idx[earlier][-1]==k-1
    np.testing.assert_array_equal(cumulative[:,idx[earlier],:].transpose(1,2,0),saved[earlier])
    assert np.array_equal(idx[~earlier],np.arange(k,len(rows)))
    extra=saved[~earlier]
    assert np.max(abs(extra))<2**31
    pose=m.xyz[nodes]+extra*.01
    wt=m.weights(0)
    loc=np.searchsorted(nodes,np.array(list(wt))-1)
    assert np.array_equal(nodes[loc],np.array(list(wt))-1) and np.isfinite(pose).all()
    at=extra[:,loc].transpose(0,2,1)@(np.array(list(wt.values()))*.01)
    np.testing.assert_allclose(at,rows[k:,[17,18,1]],rtol=0,atol=.00502)
    assert not extra[:,np.isin(nodes,np.r_[m.bounds['left'],m.bounds['right']]-1)].any()
    assert not extra[:,np.isin(nodes,np.array(m.bounds['fork'])-1),2].any()
    end=d['first_300_step']*base['dt']
    assert end>base['end'] and abs(end-r['accepted_until_ms'])<1.e-7
    separation=None
    certificate=trial['first_sustained']
    if certificate:
        f=certificate
        t=f['step']*base['dt']
        assert abs(t-f['time_ms'])<.000001 and t<end and f['lost_pin_cells']==0
        assert abs(PROFILES['rise'].target(t)-f['force_N'])<.002
        j=np.searchsorted(steps,f['step'])
        assert steps[j]==f['step'] and j>=k and abs(rows[j,1]-f['shoe_mm'])<.00001
        separation=dict(t=t,n=f['force_N'],lower=f['plane']['lower_mm'],shoe=f['shoe_mm'])
    base.update(z=[0.,*rows[:,1].round(5).tolist()],end=end,original_end=base['end'],
                first_batches=k,tail=pack(extra.astype('<i4')),release=separation,
                faces=pack(faces.astype('<i2')),dead=pack(np.maximum(0,dead-1).astype('<i4')))
    return base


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
    base=dict(x=pack(m.xyz[nodes].astype('<f4')),parts=pack(p.astype('u1')),
                faces=pack(faces.astype('<i2')),dead=pack(np.maximum(0,dead-1).astype('<i4')),
                delta=motion['delta'],dt=dt,batch=int(steps[0]),end=float(end),
                z=[0.,*rows[:,1].round(5).tolist()],censored=record['numerically_censored'],
                stop=STOPS[record['status']],damage=event(record['first_damage']),loss=event(record['first_loss']),
                side=event(tear(record)),span=event(record['paths']['arm_span']),
                free=event(record['paths']['shoe_free']),release=None)
    if (EXTENSION/'summary.json').is_file():return extend(name,base,rows,nodes,m,p,cumulative)
    return base


def build():
    records={r['name']:r for r in load(ROOT/'summary.json') if r['profile']=='rise'}
    rigs={name:payload(name,records[name]) for name in NAMES}
    duration=max(d['end'] for d in rigs.values())
    events=sorted((d['side']['t'],i) for i,d in enumerate(rigs.values()) if d['side'])
    start,selected=events[(len(events)-1)//2] if events else (min(76,duration),0)
    return dict(cases=rigs,duration=duration,start=start,selected=selected,
                extended=all('tail' in d for d in rigs.values()))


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
        for field in ('x','parts','faces','dead','delta','tail'):
            if field=='tail' and not want['extended']:continue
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
