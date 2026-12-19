"""End-of-trace geometric evidence for all extended strokes, including non-separations."""
import base64
import gzip
import math
from pathlib import Path

import numpy as np

from .clearance import TARGET, plane, bounds
from .evidence import load, dump
from .payload import pack
from .series import Config, travel
from .topology import geometry

FILE=TARGET/'terminal.json'
SOURCE=Path('work/extended')
CENSORED=('contact_search','numerical_limit')


def snapshot(key,d,folder=SOURCE):
    with np.load(folder/(key+'-frames.npz'),allow_pickle=False) as src:
        assert src['digest'].item()==d['inputs']
        step=int(src['steps'][-1])
        u=src['u'][-1].astype(float)[:,[0,2]]
        delta=np.rint(u*100.)
        assert np.max(abs(delta))<2**31
        return dict(case=key,step=step,delta_xz_centi_mm_i32le_gzip=pack(delta.astype('<i4')))


def inspect(record,d):
    """Validate the last saved frame, which may precede a numerical stop."""
    cfg=Config(**d['config'])
    assert cfg.offset==0 and cfg.sliding in (2,3,4,5,6) and d['upper_mm']==300
    m,parts,_=geometry(cfg.name,cfg.grid)
    step=record['step']
    diag={int(row[0]):row for row in d['diagnostics']}
    assert step in diag
    censored=d['status'] in CENSORED
    if not censored:assert step==max(diag)
    gone=np.zeros(len(m.cells),bool)
    for eid,k,*_ in d['deleted']:
        if k<=step:gone[eid-1]=True
    assert gone.sum()==diag[step][7]
    payload=gzip.decompress(base64.b64decode(record['delta_xz_centi_mm_i32le_gzip'],validate=True))
    disp=np.frombuffer(payload,'<i4').reshape((len(m.xyz),2))*.01
    patch=m.weights(0)
    y=np.array(list(patch.values()))@disp[np.array(list(patch))-1]
    np.testing.assert_allclose(y,[diag[step][17],diag[step][1]],rtol=0,atol=.00501)
    assert not disp[np.r_[m.bounds['left'],m.bounds['right']]-1].any()
    assert not disp[np.array(m.bounds['fork'])-1,1].any()
    xz=m.xyz[:,[0,2]]+disp
    a=xz[np.unique(m.cells[~gone&(parts<=1)])]
    b=xz[np.unique(m.cells[~gone&(parts==5)])]
    cert=plane(a,b) if len(a)>2 and len(b)>2 else None
    if cert:
        left,right=bounds(a,b,cert['unit_xz'])
        uncertainty=math.sqrt(2)*.005
        assert left+uncertainty<cert['plane_mm']<right-uncertainty
        assert 0<cert['lower_mm']<=right-left-2*uncertainty
    return dict(grid=cfg.grid,speed_mm_ms=cfg.speed,status=d['status'],
                valid_to_target=bool(not censored and d['status']=='travel_limit'),
                snapshot_mm=round(float(travel(step*d['dt_ms'],cfg)),3),
                eroded=int(gone.sum()),certificate=cert)


def collect(root=TARGET,folder=SOURCE):
    out=[]
    for r in load(root/'summary.json'):
        key=r['case']
        d=load(root/'cases'/(key+'.json'))
        item=snapshot(key,d,folder)
        item.update(inspect(item,d))
        out.append(item)
    dump(root/'terminal.json',out)


def verify(root=TARGET):
    rows=load(root/'terminal.json')
    main={r['case']:r for r in load(root/'clearance.json')} if root==TARGET else {}
    assert [r['case'] for r in rows]==[r['case'] for r in load(root/'summary.json')]
    for item in rows:
        key=item['case']
        d=load(root/'cases'/(key+'.json'))
        expected=inspect(item,d)
        assert all(item[k]==v for k,v in expected.items())
        if key in main:
            c=main[key]['certificates'][-1]
            assert dict(step=item['step'],head_mm=item['snapshot_mm'],**item['certificate'])==c
    print('Verified',len(rows),'last available extension snapshots')


if __name__=='__main__':
    collect()
    verify()
