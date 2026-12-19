"""Recover the original net section and the deletion history of every prism.

Requires only published data. Do not infer an opening displacement from a dead cell.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from .evidence import RESULT, load
from .perforated import AREA, BATCH, H, T, W, WINDOW, plate, verify as verify_case
from .report import span

ROOT=RESULT/'perforated'
TARGET=ROOT/'section.html'


def section(record):
    """These six histories only lose elements touching the mid-plane.

    Independently partition the section (x>0, y>0) and count the areas of
    inactive faces in the original mesh. Mirror across y for the right ligament.
    Use the actual endpoint of the first sampling interval containing each loss.
    """
    x,c=plate(record['radius'],record['grid'])
    low=x[c[:,:4]]
    ids=np.flatnonzero(np.all(low[:,:,2]==0,axis=1))
    history=np.asarray(record['history'])
    extension=history[:,0]
    assert np.all(np.diff(extension)>0)
    lost=dict(record['deleted'])
    assert len(lost)==len(record['deleted']) and set(lost)<=set(ids+1)
    rectangles=[]
    for i in ids:
        face=low[i,:,:2]
        x0,y0=face.min(axis=0)
        x1,y1=face.max(axis=0)
        assert {tuple(v) for v in face}=={(a,b) for a in (x0,x1) for b in (y0,y1)}
        assert W/2>=x1>x0>=H/2 and T/2>=y1>y0>=0
        step=lost.get(int(i)+1)
        batch=(step-1)//BATCH if step else None
        rectangles.append([float(x0),float(x1),float(y0),float(y1),batch,int(i)+1])
    # With these structured meshes every sub-rectangle must occur exactly once.
    xs=np.unique([q[:2] for q in rectangles])
    ys=np.unique([q[2:4] for q in rectangles])
    tiled={(a,b,u,v) for a,b in zip(xs,xs[1:]) for u,v in zip(ys,ys[1:])}
    assert len(tiled)==len(ids) and {tuple(v[:4]) for v in rectangles}==tiled
    areas=np.array([(b-a)*(v-u) for a,b,u,v,_,_ in rectangles])
    np.testing.assert_allclose(areas.sum()*4,AREA)
    d=record['result']
    by_batch=np.zeros(len(extension),int)
    for _,_,_,_,k,_ in rectangles:
        if k is not None:by_batch[k]+=1
    np.testing.assert_array_equal(by_batch.cumsum(),history[:,3])
    assert len(lost)==len(ids) and record['stop']=='separated'
    assert min(lost.values())==d['first_step'] and max(lost.values())==d['split_step']
    first_cell=next(i for i,s in record['deleted'] if s==d['first_step'])
    first_x=x[c[first_cell-1],0].mean()
    first_distance=float(first_x-H/2)
    # Recompute the plotted rolling net stress at every published endpoint.
    cumulative=np.cumsum(history[:,2]*np.diff(np.r_[0.,extension]))
    stress=(cumulative-np.interp(extension-WINDOW,np.r_[0.,extension],np.r_[0.,cumulative]))/WINDOW
    valid=np.flatnonzero(extension>=WINDOW)
    j=valid[np.argmax(stress[valid])]
    assert round(float(stress[j]),2)==d['net_peak_MPa'] and extension[j]==d['peak_window_end_mm']
    samples=[[float(dx),round(float(z),4) if dx>=WINDOW else None,int(n)]
             for dx,z,n in zip(extension,stress,history[:,3],strict=True)]
    return dict(radius=record['radius'],grid=record['grid'],speed=record['rate_mm_ms'],
                reference=record['reference_net_UTS_MPa'],rects=rectangles,
                samples=samples,peak=d['net_peak_MPa'],peakAt=d['peak_window_end_mm'],
                first=span(d['first_extension_mm']),split=span(d['split_extension_mm']),
                firstIndex=(d['first_step']-1)//BATCH,splitIndex=(d['split_step']-1)//BATCH,
                firstX=round(first_distance,3),firstId=first_cell)


def payload(check=True):
    out={}
    for r in (2,4):
        for grid,speed in ((1,.6),(2,.6),(1,.3)):
            path=ROOT/f'R{r}-G{grid}-v{speed}.json'
            data=(verify_case if check else load)(path)
            assert (data['radius'],data['grid'],data['rate_mm_ms'])==(r,grid,speed)
            out[path.stem]=section(data)
    return out


def page(check=True):
    raw=json.dumps(payload(check),separators=(',',':'),ensure_ascii=False,allow_nan=False)
    src=Path(__file__).with_suffix('.html').read_text(encoding='utf8')
    assert '<' not in raw and src.count('/*DATA*/')==1
    return src.replace('/*DATA*/',raw)


def verify(checked=False):
    assert TARGET.read_text(encoding='utf8')==page(not checked)
    print('Verified six perforated sections, every lost area and plotted reaction')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true')
    if ap.parse_args().write:TARGET.write_text(page(),encoding='utf8',newline='\n')
    verify()
