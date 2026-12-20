"""Verify time stamps and align each delivered video frame with all 3600 raw renders."""
import argparse
import csv
from fractions import Fraction
import io
import json
import subprocess

import numpy as np

from .cadence import W,H,frames,COUNT,ROOT
from .readings import SMALL,TITLE,FPS,INFO,FOLDER
from fracture.evidence import load
from fracture.film import stream

SUMMARY=FOLDER/'passage-order.csv'
FIELDS=('adjacent_margin','change_vs_last','nearest','nearest_other','rms_here','rms_other')


def clock(meta,count=COUNT):
    step=Fraction(meta['streams'][0]['time_base'])*FPS
    packets=sorted((int(p['pts']),int(p['duration'])) for p in meta['packets'])
    if len(packets)!=count or any(pts*step!=i or duration*step!=1 for i,(pts,duration) in enumerate(packets)):
        raise ValueError('Presentation times must be consecutive at exactly 24 fps')


def timing(path):
    cmd=['ffprobe','-v','error','-select_streams','v:0','-show_entries',
         'packet=pts,duration:stream=time_base','-of','json',str(path)]
    clock(json.loads(subprocess.check_output(cmd)))


def blocks(img):
    # 6×6 block sums are integers. Squared norms and their products remain exact
    # in float64 even for a completely white frame.
    return img.reshape(-1,H//6,6,W//6,6).sum(axis=(2,4),dtype=np.float64).reshape(-1,W*H//36)


def search(src,out):
    """Compare every frame to all originals using an 80×18 luma fingerprint."""
    if src.shape!=out.shape or len(src)<2:raise ValueError('sequence length')
    sq=np.sum(src*src,axis=1)
    n=len(src)
    for k in range(0,n,128):
        a=out[k:k+128]
        d=np.sum(a*a,axis=1)[:,None]+sq[None,:]-2*(a@src.T)
        assert np.isfinite(d).all() and (d>=0).all()
        i=np.arange(len(a))
        match=np.argmin(d,axis=1)
        current=d[i,i+k].copy()
        d[i,i+k]=np.inf
        other=np.argmin(d,axis=1)
        for j in i:
            yield int(match[j]),int(other[j]),float(np.sqrt(current[j]/src.shape[1])/36),float(np.sqrt(d[j,other[j]]/src.shape[1])/36)


def capture(path):
    data=np.empty((COUNT,W*H),dtype=np.uint8)
    for i,img in enumerate(frames(path)):
        data[i]=img
        if (i+1)%1200==0:print(path.name,i+1,flush=True)
    return data


def compare(raw,src,movie):
    timing(movie)
    decoded=capture(movie)
    records=[]
    for j,found in enumerate(search(src,blocks(decoded))):
        now=decoded[j].astype(np.float32)
        mae=lambda ref:float(np.mean(np.abs(now-ref),dtype=np.float64))
        margin=min(mae(raw[k]) for k in (j-1,j+1) if 0<=k<COUNT)-mae(raw[j])
        change=mae(decoded[j-1]) if j else None
        records.append((margin,change,*found))
    audit(records,movie.name)
    return records


def audit(records,name,count=COUNT):
    if len(records)!=count:raise ValueError(name+' length')
    for i,(margin,diff,nearest,other,here,runner) in enumerate(records):
        ok=(np.isfinite([margin,here,runner]).all() and margin>0 and nearest==i
            and other!=i and 0<=other<count and 0<=here<runner
            and (diff is None if not i else diff is not None and np.isfinite(diff) and diff>0))
        if not ok:raise ValueError((name,i,records[i]))
    print(name,count,'order matches; minimum margins, adjacent MAE and global block RMS',
          round(min(r[0] for r in records),5),round(min(r[5]-r[4] for r in records),5),flush=True)


def header():
    return ['frame']+[key+'_'+k for key in ('uhd','hd') for k in FIELDS]


def render(pilot=False,clean=False):
    if pilot and clean:raise ValueError('pilot has no clean output')
    names=['pilot.mp4'] if pilot else [TITLE,SMALL]
    if not pilot:
        info=load(INFO)
        for name,d in zip(names,info['assets'][:2],strict=True):
            assert name==d['file'] and stream(ROOT/name)==d['sha256']
        assert (ROOT/'master'/'signature.txt').read_text().strip()==info['geometry_and_camera_sha256']
    if clean:names.append('pedal-passage-clean-4k.mp4')
    raw=capture(ROOT/('draft' if pilot else 'master'))
    b=blocks(raw)
    rows=[compare(raw,b,ROOT/name) for name in names]
    if pilot:return
    s=io.StringIO()
    w=csv.writer(s,lineterminator='\n')
    w.writerow(header())
    for i in range(COUNT):
        fields=(*rows[0][i],*rows[1][i])
        w.writerow([i,*['' if v is None else f'{v:.7f}' if isinstance(v,float) else v for v in fields]])
    return s.getvalue()


def verify():
    with SUMMARY.open(encoding='ascii',newline='') as f:
        table=csv.reader(f)
        if next(table)!=header():raise ValueError('sequence columns')
        rows=list(table)
    assert len(rows)==COUNT
    for i,row in enumerate(rows):
        assert len(row)==len(header()) and int(row[0])==i
    for j,name in enumerate((TITLE,SMALL)):
        pos=1+j*len(FIELDS)
        values=[r[pos:pos+len(FIELDS)] for r in rows]
        audit([(float(m),float(d) if d else None,int(a),int(b),float(h),float(n))
               for m,d,a,b,h,n in values],name)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--write',action='store_true',help='include decoded and source files')
    action.add_argument('--pilot',action='store_true')
    parser.add_argument('--clean',action='store_true',help='also check local silent master')
    flags=parser.parse_args()
    if flags.pilot:render(True,flags.clean)
    else:
        if flags.write:SUMMARY.write_text(render(False,flags.clean),encoding='ascii',newline='\n')
        elif flags.clean:parser.error('use --clean with --write')
        verify()
